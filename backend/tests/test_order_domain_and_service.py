"""订单域与服务核心单元测试：分级定价、状态机、下单扣减、幂等、下架拦截、取消回补与批处理排空。"""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

import pytest
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.core.exceptions import BusinessError, InvalidStateTransitionError
from app.core.security import AuthUser
from app.domain.inventory import assert_stock_sufficient, deduct_stock, restore_stock
from app.domain.order_state import OrderStatus, assert_transition, can_transition
from app.domain.payment import PaymentStatus
from app.domain.pricing import resolve_product_price, subtotal
from app.models import (
    Address,
    CartItem,
    Category,
    CustomerLevel,
    Order,
    Product,
    ProductPrice,
    User,
)
from app.schemas.order import OrderCreate
from app.services import cart as cart_service
from app.services import catalog as catalog_service
from app.services import order as order_service
from scripts.expire_orders import drain_expired_orders


def test_resolve_product_price_and_fallback() -> None:
    level_prices = {"wholesale": Decimal("8.50"), "vip": Decimal("7.20")}
    assert resolve_product_price(Decimal("10.00"), None, level_prices) == Decimal("10.00")
    assert resolve_product_price(Decimal("10.00"), "retail", level_prices) == Decimal("10.00")
    assert resolve_product_price(Decimal("10.00"), "wholesale", level_prices) == Decimal("8.50")
    assert resolve_product_price(Decimal("10.00"), "vip", level_prices) == Decimal("7.20")
    assert subtotal(Decimal("8.50"), 3) == Decimal("25.50")


def test_order_state_machine_transitions() -> None:
    assert can_transition(OrderStatus.PENDING_PAYMENT, OrderStatus.PAID)
    assert can_transition(OrderStatus.PENDING_PAYMENT, OrderStatus.CANCELLED)
    assert can_transition(OrderStatus.PAID, OrderStatus.SHIPPED)
    assert can_transition(OrderStatus.SHIPPED, OrderStatus.COMPLETED)
    assert not can_transition(OrderStatus.PENDING_PAYMENT, OrderStatus.SHIPPED)
    assert not can_transition(OrderStatus.CANCELLED, OrderStatus.PAID)
    assert not can_transition(OrderStatus.COMPLETED, OrderStatus.CANCELLED)

    with pytest.raises(InvalidStateTransitionError):
        assert_transition(OrderStatus.PENDING_PAYMENT, OrderStatus.COMPLETED)


def test_inventory_helpers() -> None:
    assert_stock_sufficient(5, 5)
    assert deduct_stock(5, 3) == 2
    assert restore_stock(2, 3) == 5
    with pytest.raises(BusinessError):
        assert_stock_sufficient(2, 3)


def _seed_order_fixture(db: Session) -> tuple[AuthUser, Address, Product]:
    level = CustomerLevel(code="wholesale", name="批发客户")
    user = User(id=1, username="buyer1", password_hash="x", role="member")
    cat = Category(id=1, name="紧固件", sort=1)
    product = Product(
        id=1,
        category_id=1,
        name="304 不锈钢六角螺栓 M8×30",
        retail_price=Decimal("10.00"),
        stock=10,
        status="ON_SALE",
    )
    price = ProductPrice(product_id=1, level_code="wholesale", price=Decimal("8.00"))
    address = Address(
        id=1,
        user_id=1,
        receiver="张三",
        phone="13800000000",
        region="广东省深圳市南山区",
        detail="科技园路 1 号",
    )
    cart_item = CartItem(user_id=1, product_id=1, quantity=3)
    db.add_all([level, user, cat, product, price, address, cart_item])
    db.commit()

    auth_user = AuthUser(id=1, username="buyer1", role="member", level_code="wholesale", phone=None)
    return auth_user, address, product


def test_create_and_cancel_order_locks_price_and_restores_stock(db: Session) -> None:
    user, address, product = _seed_order_fixture(db)

    detail = order_service.create_order(
        db, user, OrderCreate(address_id=address.id, channel="wechat", remark="尽快发货")
    )
    assert detail.status == OrderStatus.PENDING_PAYMENT
    assert detail.product_amount == Decimal("24.00")
    assert detail.total_amount == Decimal("24.00")
    assert detail.remark == "尽快发货"
    assert len(detail.payments) == 1
    assert detail.payments[0].status == PaymentStatus.PENDING
    db.refresh(product)
    assert product.stock == 7

    cancelled = order_service.cancel_order(db, user, detail.id)
    assert cancelled.status == OrderStatus.CANCELLED
    assert cancelled.payments[0].status == PaymentStatus.CLOSED
    db.refresh(product)
    assert product.stock == 10

    with pytest.raises(InvalidStateTransitionError):
        order_service.cancel_order(db, user, detail.id)


def test_create_order_rejects_off_sale_product_and_supports_idempotency_key(db: Session) -> None:
    user, address, product = _seed_order_fixture(db)

    # 商品已下架时无法加购也无法下单
    product.status = "OFF_SALE"
    db.commit()
    with pytest.raises(BusinessError, match="已下架"):
        cart_service.add_item(db, user, product.id, 1)
    with pytest.raises(BusinessError, match="已下架"):
        order_service.create_order(db, user, OrderCreate(address_id=address.id, channel="wechat"))

    # 恢复上架，验证 Idempotency-Key 幂等重放不重复扣减库存
    product.status = "ON_SALE"
    db.commit()
    first = order_service.create_order(
        db,
        user,
        OrderCreate(address_id=address.id, channel="wechat"),
        idempotency_key="idem-key-001",
    )
    second = order_service.create_order(
        db,
        user,
        OrderCreate(address_id=address.id, channel="wechat"),
        idempotency_key="idem-key-001",
    )
    assert second.id == first.id
    assert second.order_no == first.order_no
    db.refresh(product)
    assert product.stock == 7


def test_list_cart_avoids_n_plus_1_queries(db: Session) -> None:
    user, _address, _product = _seed_order_fixture(db)
    for pid in range(2, 12):
        db.add(
            Product(
                id=pid,
                category_id=1,
                name=f"商品-{pid}",
                retail_price=Decimal("20.00"),
                stock=100,
                status="ON_SALE",
            )
        )
        db.add(ProductPrice(product_id=pid, level_code="wholesale", price=Decimal("15.00")))
        db.add(CartItem(user_id=user.id, product_id=pid, quantity=1))
    db.commit()

    query_count = 0

    def _count_queries(*_args: object, **_kwargs: object) -> None:
        nonlocal query_count
        query_count += 1

    event.listen(db.bind, "before_cursor_execute", _count_queries)
    try:
        summary = cart_service.list_cart(db, user)
    finally:
        event.remove(db.bind, "before_cursor_execute", _count_queries)

    assert len(summary.items) == 11
    # 1(CartItem) + 1(selectinload Product) + 1(batch_price_map) = 3 条 SQL，而非 1 + 2*11 = 23 条
    assert query_count <= 4


def test_list_products_batch_pricing_and_count(db: Session) -> None:
    user, _address, _product = _seed_order_fixture(db)
    page_member = catalog_service.list_products(db, user, page=1, page_size=10)
    assert page_member.total == 1
    assert page_member.items[0].price == Decimal("8.00")

    page_guest = catalog_service.list_products(db, None, page=1, page_size=10)
    assert page_guest.total == 1
    assert page_guest.items[0].price == Decimal("10.00")


def test_cancel_expired_orders_and_multi_batch_drain(db: Session) -> None:
    user, address, product = _seed_order_fixture(db)
    product.stock = 50
    db.commit()

    created_ids: list[int] = []
    for idx in range(5):
        if idx > 0:
            db.add(CartItem(user_id=user.id, product_id=product.id, quantity=2))
            db.commit()
        detail = order_service.create_order(
            db, user, OrderCreate(address_id=address.id, channel="wechat")
        )
        created_ids.append(detail.id)

    db.refresh(product)
    # 3 + 2 + 2 + 2 + 2 = 11 件被预占
    assert product.stock == 39

    # 尚未超时的订单不应被取消
    assert order_service.cancel_expired_orders(db, expire_minutes=30) == 0

    # 将全部 5 笔订单回拨至 60 分钟前，验证 batch_size=2 循环排空
    overdue_time = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=60)
    for oid in created_ids:
        order = db.get(Order, oid)
        assert order is not None
        order.created_at = overdue_time
    db.commit()

    total_cancelled = drain_expired_orders(db, expire_minutes=30, batch_size=2)
    assert total_cancelled == 5
    db.refresh(product)
    assert product.stock == 50
    # 再次排空幂等返回 0
    assert drain_expired_orders(db, expire_minutes=30, batch_size=2) == 0


def test_auth_deps_rejects_malformed_sub_with_401(db: Session) -> None:
    from fastapi import HTTPException
    from fastapi.security import HTTPAuthorizationCredentials
    import jwt

    from app.core.config import settings
    from app.core.deps import _auth_user_from_credentials

    bad_token = jwt.encode(
        {"sub": "not-an-int", "role": "member", "tv": 0},
        settings.secret_key,
        algorithm="HS256",
    )
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=bad_token)
    with pytest.raises(HTTPException) as exc_info:
        _auth_user_from_credentials(creds, db)
    assert exc_info.value.status_code == 401
