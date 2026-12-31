"""FastAPI HTTP 端到端集成测试：鉴权撤销、RBAC、WeChat PUT 别名、批量调价、探针与可观测性。"""
from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.domain.order_state import OrderStatus
from app.main import _validate_runtime_security
from app.models import Category, CustomerLevel, Order, Product, User


def _seed_base_data(session_factory: sessionmaker[Session]) -> dict[str, str]:
    with session_factory() as db:
        db.add_all(
            [
                CustomerLevel(code="retail", name="零售客户", sort=1),
                CustomerLevel(code="wholesale", name="批发客户", sort=2),
                CustomerLevel(code="vip", name="VIP客户", sort=3),
            ]
        )
        admin = User(
            username="admin_it",
            password_hash=hash_password("AdminPass!123"),
            role="admin",
        )
        member = User(
            username="member_it",
            password_hash=hash_password("MemberPass!123"),
            role="member",
        )
        other_member = User(
            username="member_other",
            password_hash=hash_password("OtherPass!123"),
            role="member",
        )
        db.add_all([admin, member, other_member])
        db.flush()

        cat = Category(name="紧固件", sort=1)
        db.add(cat)
        db.flush()

        p1 = Product(
            category_id=cat.id,
            name="不锈钢外六角螺栓",
            model="M8-30",
            retail_price=Decimal("10.00"),
            stock=20,
            status="ON_SALE",
        )
        p2 = Product(
            category_id=cat.id,
            name="已下架测试螺母",
            model="M10",
            retail_price=Decimal("5.00"),
            stock=10,
            status="OFF_SALE",
        )
        db.add_all([p1, p2])
        db.commit()

        return {
            "admin_token": create_access_token(admin.id, "admin", None, token_version=admin.token_version),
            "member_token": create_access_token(member.id, "member", None, token_version=member.token_version),
            "other_token": create_access_token(
                other_member.id, "member", None, token_version=other_member.token_version
            ),
            "category_id": str(cat.id),
            "p1_id": str(p1.id),
            "p2_id": str(p2.id),
            "member_id": str(member.id),
        }


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_auth_register_logout_revocation_and_password_bounds(
    api_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api_context

    # 超过 72 字节密码返回 422 而非 500
    over_72 = client.post(
        "/api/auth/register",
        json={"username": "longpwuser", "password": "密" * 25},
    )
    assert over_72.status_code == 422

    # 正常注册并获取 token
    reg = client.post(
        "/api/auth/register",
        json={"username": "buyer_new", "password": "GoodPassword123"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    assert client.get("/api/auth/me", headers=_auth(token)).status_code == 200

    # 超长密码登录安全返回 400 而非 500
    bad_login = client.post(
        "/api/auth/login",
        json={"username": "buyer_new", "password": "x" * 100},
    )
    assert bad_login.status_code == 400

    # 退出登录后旧 JWT 立即失效
    logout_resp = client.post("/api/auth/logout", headers=_auth(token))
    assert logout_resp.status_code == 200
    assert logout_resp.json() == {"detail": "已退出登录"}
    assert client.get("/api/auth/me", headers=_auth(token)).status_code == 401

    # 重新登录后申请注销：立即吊销令牌且阻止再次登录
    relogin = client.post(
        "/api/auth/login",
        json={"username": "buyer_new", "password": "GoodPassword123"},
    )
    assert relogin.status_code == 200
    new_token = relogin.json()["access_token"]

    del_resp = client.post("/api/member/account-deletion", headers=_auth(new_token))
    assert del_resp.status_code == 202
    assert client.get("/api/auth/me", headers=_auth(new_token)).status_code == 401
    blocked_login = client.post(
        "/api/auth/login",
        json={"username": "buyer_new", "password": "GoodPassword123"},
    )
    assert blocked_login.status_code == 403


def test_rbac_cart_put_alias_address_idor_and_order_idempotency(
    api_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api_context
    ctx = _seed_base_data(session_factory)
    member_hdr = _auth(ctx["member_token"])
    other_hdr = _auth(ctx["other_token"])
    admin_hdr = _auth(ctx["admin_token"])

    # RBAC 隔离
    assert client.get("/api/admin/products", headers=member_hdr).status_code == 403
    assert client.get("/api/cart", headers=admin_hdr).status_code == 403
    assert client.get("/api/cart").status_code == 401

    # 下架商品无法加购
    off_sale_add = client.post(
        "/api/cart/items",
        json={"product_id": int(ctx["p2_id"]), "quantity": 1},
        headers=member_hdr,
    )
    assert off_sale_add.status_code == 400

    # 上架商品加购 + WeChat 兼容 PUT 修改数量
    added = client.post(
        "/api/cart/items",
        json={"product_id": int(ctx["p1_id"]), "quantity": 2},
        headers=member_hdr,
    )
    assert added.status_code == 200
    item_id = added.json()["items"][0]["id"]

    put_cart = client.put(
        f"/api/cart/items/{item_id}",
        json={"quantity": 4},
        headers=member_hdr,
    )
    assert put_cart.status_code == 200
    assert put_cart.json()["items"][0]["quantity"] == 4

    # 跨用户修改购物车项返回 404（防 IDOR）
    assert (
        client.put(
            f"/api/cart/items/{item_id}",
            json={"quantity": 1},
            headers=other_hdr,
        ).status_code
        == 404
    )

    # 地址新建 + WeChat 兼容 PUT 修改 + IDOR 防护
    addr = client.post(
        "/api/member/addresses",
        json={
            "receiver": "李四",
            "phone": "13900001111",
            "region": "浙江省杭州市",
            "detail": "文一西路 100 号",
        },
        headers=member_hdr,
    )
    assert addr.status_code == 201
    addr_id = addr.json()["id"]

    put_addr = client.put(
        f"/api/member/addresses/{addr_id}",
        json={
            "receiver": "李四更新",
            "phone": "13900002222",
            "region": "浙江省杭州市",
            "detail": "文一西路 200 号",
        },
        headers=member_hdr,
    )
    assert put_addr.status_code == 200
    assert put_addr.json()["receiver"] == "李四更新"
    assert client.delete(f"/api/member/addresses/{addr_id}", headers=other_hdr).status_code == 404

    # Idempotency-Key 防重下单
    order_headers = {**member_hdr, "Idempotency-Key": "checkout-uuid-001"}
    order_1 = client.post(
        "/api/orders",
        json={"address_id": addr_id, "channel": "wechat", "remark": "加急"},
        headers=order_headers,
    )
    order_2 = client.post(
        "/api/orders",
        json={"address_id": addr_id, "channel": "wechat", "remark": "加急"},
        headers=order_headers,
    )
    assert order_1.status_code == 201
    assert order_2.status_code == 201
    assert order_1.json()["id"] == order_2.json()["id"]
    order_id = order_1.json()["id"]

    # 订单分页参数兼容
    orders_page = client.get("/api/orders?limit=1&offset=0", headers=member_hdr)
    assert orders_page.status_code == 200
    assert len(orders_page.json()) == 1

    # 模拟已支付 -> 管理员发货 -> 会员确认收货
    with session_factory() as db:
        order_row = db.get(Order, order_id)
        assert order_row is not None
        order_row.status = OrderStatus.PAID
        db.commit()

    shipped = client.patch(
        f"/api/admin/orders/{order_id}/ship",
        json={"carrier": "顺丰速运", "tracking_no": "SF1234567890"},
        headers=admin_hdr,
    )
    assert shipped.status_code == 200
    assert shipped.json()["status"] == OrderStatus.SHIPPED

    confirmed = client.post(f"/api/orders/{order_id}/confirm", headers=member_hdr)
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == OrderStatus.COMPLETED


def test_admin_category_cycle_batch_prices_and_validation(
    api_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api_context
    ctx = _seed_base_data(session_factory)
    admin_hdr = _auth(ctx["admin_token"])
    root_cat_id = int(ctx["category_id"])

    # 创建子分类 -> 禁止把父分类设为子分类的子节点（防环）-> 允许重置 parent_id=None
    child = client.post(
        "/api/admin/categories",
        json={"name": "螺栓子类", "parent_id": root_cat_id, "sort": 2},
        headers=admin_hdr,
    )
    assert child.status_code == 201
    child_id = child.json()["id"]

    cycle_resp = client.patch(
        f"/api/admin/categories/{root_cat_id}",
        json={"parent_id": child_id},
        headers=admin_hdr,
    )
    assert cycle_resp.status_code == 400

    detach_resp = client.patch(
        f"/api/admin/categories/{child_id}",
        json={"parent_id": None},
        headers=admin_hdr,
    )
    assert detach_resp.status_code == 200
    assert detach_resp.json()["parent_id"] is None

    # 删除有商品的分类返回 409 而非 500
    del_used = client.delete(f"/api/admin/categories/{root_cat_id}", headers=admin_hdr)
    assert del_used.status_code == 409

    # 恶意 main_image 协议被拒绝
    bad_img = client.post(
        "/api/admin/products",
        json={
            "category_id": root_cat_id,
            "name": "非法图片商品",
            "retail_price": "12.00",
            "main_image": "javascript:alert(1)",
        },
        headers=admin_hdr,
    )
    assert bad_img.status_code == 422

    # 批量调价接口：PUT /api/admin/prices/batch + GET /api/admin/prices
    batch_resp = client.put(
        "/api/admin/prices/batch",
        json={
            "items": [
                {
                    "product_id": int(ctx["p1_id"]),
                    "prices": [
                        {"level_code": "wholesale", "price": "8.50"},
                        {"level_code": "vip", "price": "7.20"},
                    ],
                },
                {
                    "product_id": int(ctx["p2_id"]),
                    "prices": [{"level_code": "wholesale", "price": "4.20"}],
                },
            ]
        },
        headers=admin_hdr,
    )
    assert batch_resp.status_code == 200
    assert batch_resp.json() == {"updated_count": 2}

    prices_resp = client.get(
        f"/api/admin/prices?category_id={root_cat_id}&keyword=螺栓&page=1&page_size=50",
        headers=admin_hdr,
    )
    assert prices_resp.status_code == 200
    body = prices_resp.json()
    assert body["total"] == 1
    row = body["items"][0]
    assert row["product_id"] == int(ctx["p1_id"])
    assert row["sku_code"] == "M8-30"
    assert row["retail_price"] == "10.00"
    assert {p["level_code"]: p["price"] for p in row["prices"]} == {
        "wholesale": "8.50",
        "vip": "7.20",
    }

    # 客户列表分页参数兼容
    cust_resp = client.get("/api/admin/customers?limit=1&offset=0", headers=admin_hdr)
    assert cust_resp.status_code == 200
    assert len(cust_resp.json()) == 1


def test_probes_request_id_upload_headers_500_json_and_secret_guard(
    api_context: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, session_factory = api_context
    ctx = _seed_base_data(session_factory)
    admin_hdr = _auth(ctx["admin_token"])

    # / 友好入口（不污染 OpenAPI schema）及 /livez /readyz /healthz、X-Request-ID 透传
    root = client.get("/")
    assert root.status_code == 200
    assert root.json()["docs"] == "/docs"
    assert root.json()["health"] == "/healthz"

    live = client.get("/livez", headers={"X-Request-ID": "trace-live-01"})
    assert live.status_code == 200
    assert live.json() == {"status": "ok"}
    assert live.headers["X-Request-ID"] == "trace-live-01"

    ready = client.get("/readyz")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ok", "db": "ok"}
    assert ready.headers.get("X-Request-ID")

    health = client.get("/healthz")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "db": "ok"}

    # 上传合法图片后通过 /uploads/ 访问应带 nosniff 与 CSP 安全头
    valid_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + b"\x00" * 24
    up = client.post(
        "/api/admin/uploads/image",
        files={"file": ("demo.png", valid_png, "image/png")},
        headers=admin_hdr,
    )
    assert up.status_code == 201
    url = up.json()["url"]
    static_resp = client.get(url)
    assert static_resp.status_code == 200
    assert static_resp.headers["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'none'" in static_resp.headers["Content-Security-Policy"]

    # 未捕获异常统一返回 JSON 500 与 request_id
    @client.app.get("/api/_test_boom")
    def _boom() -> dict[str, str]:
        raise RuntimeError("boom")

    boom_resp = client.get("/api/_test_boom", headers={"X-Request-ID": "req-boom-99"})
    assert boom_resp.status_code == 500
    assert boom_resp.json()["detail"] == "服务器内部错误"
    assert boom_resp.json()["request_id"] == "req-boom-99"
    assert boom_resp.headers["X-Request-ID"] == "req-boom-99"

    # 生产环境短密钥 (<32B) 启动自检必须拒绝
    monkeypatch.setattr(settings, "debug", False)
    monkeypatch.setattr(settings, "secret_key", "short-16-byte-ky")
    with pytest.raises(RuntimeError, match="32"):
        _validate_runtime_security()
