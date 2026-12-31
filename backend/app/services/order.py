"""订单用例:下单 = 校验库存 + 按等级锁价 + 创建订单 + 创建支付单。

库存占用策略(详见 docs/api/issues.md):下单预占扣减库存,取消回补;
支付回调仅做幂等状态流转,不二次扣减,避免「已付款无库存」边界。
"""
from __future__ import annotations

import datetime as dt
import secrets
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BusinessError, NotFoundError
from app.core.logging import audit_log
from app.core.security import AuthUser
from app.domain.inventory import assert_stock_sufficient, deduct_stock, restore_stock
from app.domain.order_state import OrderStatus, assert_transition
from app.domain.payment import PaymentStatus
from app.domain.pricing import resolve_product_price, subtotal
from app.models import (  # 由 database agent 提供
    Address,
    CartItem,
    Order,
    OrderItem,
    Payment,
    Product,
)
from app.schemas.order import (
    OrderBrief,
    OrderCreate,
    OrderDetail,
    OrderItemOut,
    OrderShipRequest,
)
from app.schemas.payment import PaymentOut
from app.services.catalog import ON_SALE_STATUS
from app.services.common import batch_price_map, calculate_freight


def _gen_order_no() -> str:
    now = dt.datetime.now(dt.timezone.utc)
    return f"SO{now.strftime('%Y%m%d%H%M%S%f')}{secrets.randbelow(9000) + 1000}"


def _address_snapshot(order: Order) -> dict[str, str]:
    """从订单展开列拼装响应用地址快照(与 database agent 的 order 列对齐)。"""
    return {
        "receiver": order.receiver_name,
        "phone": order.receiver_phone,
        "region": order.receiver_region,
        "detail": order.receiver_detail,
    }


def _order_detail(db: Session, order: Order) -> OrderDetail:
    items = [
        OrderItemOut(
            id=i.id,
            product_id=i.product_id,
            product_name=i.product_name,
            price=i.price,
            quantity=i.quantity,
            subtotal=i.subtotal,
        )
        for i in order.items
    ]
    payments = [PaymentOut.model_validate(p) for p in order.payments]
    return OrderDetail(
        id=order.id,
        order_no=order.order_no,
        status=order.status,
        product_amount=order.product_amount,
        freight_amount=order.freight_amount,
        total_amount=order.total_amount,
        remark=order.remark,
        carrier=order.carrier,
        tracking_no=order.tracking_no,
        shipped_at=order.shipped_at,
        created_at=order.created_at,
        items=items,
        address_snapshot=_address_snapshot(order),
        payments=payments,
    )


def _find_by_idempotency_key(db: Session, user_id: int, key: str) -> Order | None:
    return db.scalars(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.payments))
        .where(Order.user_id == user_id, Order.idempotency_key == key)
    ).first()


def create_order(
    db: Session,
    user: AuthUser,
    payload: OrderCreate,
    *,
    idempotency_key: str | None = None,
) -> OrderDetail:
    normalized_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
    if normalized_key is not None:
        existing_order = _find_by_idempotency_key(db, user.id, normalized_key)
        if existing_order is not None:
            return _order_detail(db, existing_order)

    address = db.get(Address, payload.address_id)
    if address is None or address.user_id != user.id:
        raise BusinessError("收货地址不存在")

    # 按 id 升序锁定购物车行，防止并发重复下单导致重复扣库存或 StaleDataError
    cart_items = db.scalars(
        select(CartItem)
        .where(CartItem.user_id == user.id)
        .order_by(CartItem.id)
        .with_for_update()
    ).all()
    if not cart_items:
        raise BusinessError("购物车为空,无法下单")

    # 按 product_id 升序加行锁，防止并发超卖与多商品下单死锁
    product_ids = sorted({ci.product_id for ci in cart_items})
    locked_products = db.scalars(
        select(Product)
        .where(Product.id.in_(product_ids))
        .order_by(Product.id)
        .with_for_update()
    ).all()
    product_map = {p.id: p for p in locked_products}
    price_maps = batch_price_map(db, product_ids)

    product_amount = Decimal("0")
    qty_by_product: dict[int, int] = {}
    prepared: list[tuple[Product, Decimal, int, Decimal]] = []
    for ci in cart_items:
        product = product_map.get(ci.product_id)
        if product is None or product.status != ON_SALE_STATUS:
            raise BusinessError("购物车中存在已下架商品")
        qty_by_product[product.id] = qty_by_product.get(product.id, 0) + ci.quantity
        assert_stock_sufficient(product.stock, qty_by_product[product.id])
        price = resolve_product_price(
            product.retail_price, user.level_code, price_maps.get(product.id, {})
        )
        sub = subtotal(price, ci.quantity)
        product_amount += sub
        prepared.append((product, price, ci.quantity, sub))

    freight_amount = calculate_freight(product_amount)
    total_amount = product_amount + freight_amount

    order = Order(
        user_id=user.id,
        idempotency_key=normalized_key,
        order_no=_gen_order_no(),
        status=OrderStatus.PENDING_PAYMENT,
        product_amount=product_amount,
        freight_amount=freight_amount,
        total_amount=total_amount,
        receiver_name=address.receiver,
        receiver_phone=address.phone,
        receiver_region=address.region,
        receiver_detail=address.detail,
        remark=payload.remark,
        created_at=dt.datetime.now(dt.timezone.utc),
    )
    db.add(order)
    try:
        db.flush()

        for product, price, quantity, sub in prepared:
            product.stock = deduct_stock(product.stock, quantity)  # 预占扣减
            db.add(
                OrderItem(
                    order_id=order.id,
                    product_id=product.id,
                    product_name=product.name,
                    price=price,
                    quantity=quantity,
                    subtotal=sub,
                )
            )

        db.add(
            Payment(
                order_id=order.id,
                channel=payload.channel,
                amount=total_amount,
                status=PaymentStatus.PENDING,
            )
        )

        for ci in cart_items:
            db.delete(ci)

        db.commit()
    except IntegrityError:
        db.rollback()
        if normalized_key is not None:
            existing_order = _find_by_idempotency_key(db, user.id, normalized_key)
            if existing_order is not None:
                return _order_detail(db, existing_order)
        raise

    loaded = db.scalars(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.payments))
        .where(Order.id == order.id)
    ).first()
    result_order = loaded or order
    audit_log(
        "order.created",
        user_id=user.id,
        order_id=result_order.id,
        order_no=result_order.order_no,
        total_amount=str(result_order.total_amount),
    )
    return _order_detail(db, result_order)


def list_orders(
    db: Session,
    user: AuthUser,
    *,
    limit: int = 50,
    offset: int = 0,
) -> list[OrderBrief]:
    rows = db.scalars(
        select(Order)
        .where(Order.user_id == user.id)
        .order_by(Order.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return [
        OrderBrief(
            id=o.id,
            order_no=o.order_no,
            status=o.status,
            product_amount=o.product_amount,
            freight_amount=o.freight_amount,
            total_amount=o.total_amount,
            remark=o.remark,
            carrier=o.carrier,
            tracking_no=o.tracking_no,
            shipped_at=o.shipped_at,
            created_at=o.created_at,
        )
        for o in rows
    ]


def get_order(db: Session, user: AuthUser, order_id: int) -> OrderDetail:
    order = db.scalars(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.payments))
        .where(Order.id == order_id)
    ).first()
    if order is None or order.user_id != user.id:
        raise NotFoundError("订单不存在")
    return _order_detail(db, order)


def cancel_order(db: Session, user: AuthUser, order_id: int) -> OrderDetail:
    order = db.scalars(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.payments))
        .where(Order.id == order_id)
        .with_for_update()
    ).first()
    if order is None or order.user_id != user.id:
        raise NotFoundError("订单不存在")
    assert_transition(order.status, OrderStatus.CANCELLED)

    # 按 product_id 升序加行锁后回补，防止并发取消重复回补或死锁
    product_ids = sorted({item.product_id for item in order.items if item.product_id is not None})
    if product_ids:
        locked_products = db.scalars(
            select(Product)
            .where(Product.id.in_(product_ids))
            .order_by(Product.id)
            .with_for_update()
        ).all()
        product_map = {p.id: p for p in locked_products}
        for item in order.items:
            if item.product_id is not None and item.product_id in product_map:
                product = product_map[item.product_id]
                product.stock = restore_stock(product.stock, item.quantity)  # 回补占用库存

    order.status = OrderStatus.CANCELLED
    for payment in order.payments:
        if payment.status == PaymentStatus.PENDING:
            payment.status = PaymentStatus.CLOSED
    db.commit()
    audit_log("order.cancelled", user_id=user.id, order_id=order.id, order_no=order.order_no)
    return _order_detail(db, order)


def confirm_receipt(db: Session, user: AuthUser, order_id: int) -> OrderDetail:
    order = db.scalars(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.payments))
        .where(Order.id == order_id)
        .with_for_update()
    ).first()
    if order is None or order.user_id != user.id:
        raise NotFoundError("订单不存在")
    assert_transition(order.status, OrderStatus.COMPLETED)
    order.status = OrderStatus.COMPLETED
    db.commit()
    audit_log("order.completed", user_id=user.id, order_id=order.id, order_no=order.order_no)
    return _order_detail(db, order)


def ship_order(db: Session, order_id: int, payload: OrderShipRequest) -> OrderDetail:
    """后台发货:仅在合法的已支付 → 已发货流转中写入物流信息。"""
    order = db.scalars(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.payments))
        .where(Order.id == order_id)
        .with_for_update()
    ).first()
    if order is None:
        raise NotFoundError("订单不存在")
    assert_transition(order.status, OrderStatus.SHIPPED)
    order.carrier = payload.carrier
    order.tracking_no = payload.tracking_no
    order.shipped_at = dt.datetime.now(dt.timezone.utc)
    order.status = OrderStatus.SHIPPED
    db.commit()
    audit_log(
        "order.shipped",
        order_id=order.id,
        order_no=order.order_no,
        carrier=order.carrier,
        tracking_no=order.tracking_no,
    )
    return _order_detail(db, order)


def cancel_expired_orders(
    db: Session,
    expire_minutes: int = 30,
    batch_size: int = 100,
) -> int:
    """自动取消超时未支付订单，批量预加载并统一加锁回补预占库存（幂等）。"""
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=expire_minutes)
    expired_orders = db.scalars(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.payments))
        .where(
            Order.status == OrderStatus.PENDING_PAYMENT,
            Order.created_at <= cutoff,
        )
        .order_by(Order.id)
        .limit(batch_size)
        .with_for_update(skip_locked=True)
    ).all()
    if not expired_orders:
        return 0

    all_product_ids = sorted({
        item.product_id
        for order in expired_orders
        for item in order.items
        if item.product_id is not None
    })
    product_map: dict[int, Product] = {}
    if all_product_ids:
        locked_products = db.scalars(
            select(Product)
            .where(Product.id.in_(all_product_ids))
            .order_by(Product.id)
            .with_for_update()
        ).all()
        product_map = {p.id: p for p in locked_products}

    cancelled_count = 0
    for order in expired_orders:
        assert_transition(order.status, OrderStatus.CANCELLED)
        for item in order.items:
            if item.product_id is not None and item.product_id in product_map:
                product = product_map[item.product_id]
                product.stock = restore_stock(product.stock, item.quantity)

        order.status = OrderStatus.CANCELLED
        for payment in order.payments:
            if payment.status == PaymentStatus.PENDING:
                payment.status = PaymentStatus.CLOSED
        cancelled_count += 1

    db.commit()
    audit_log("order.expired_batch_cancelled", count=cancelled_count)
    return cancelled_count
