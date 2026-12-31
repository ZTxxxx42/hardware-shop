"""购物车用例:增删改查与实时计价(价格不落库,批量预加载消除 N+1)。"""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BusinessError, NotFoundError
from app.core.security import AuthUser
from app.domain.pricing import resolve_product_price, subtotal
from app.models import CartItem, Product  # 由 database agent 提供
from app.schemas.cart import CartItemOut, CartSummary
from app.services.catalog import ON_SALE_STATUS
from app.services.common import batch_price_map, calculate_freight

MAX_CART_ITEM_QUANTITY = 9999


def list_cart(db: Session, user: AuthUser) -> CartSummary:
    rows = db.scalars(
        select(CartItem)
        .options(selectinload(CartItem.product))
        .where(CartItem.user_id == user.id)
        .order_by(CartItem.id)
    ).all()
    valid_rows = [ci for ci in rows if ci.product is not None]
    price_maps = (
        batch_price_map(db, [ci.product_id for ci in valid_rows])
        if user.level_code and valid_rows
        else {}
    )

    items: list[CartItemOut] = []
    for ci in valid_rows:
        product = ci.product
        price = resolve_product_price(
            product.retail_price, user.level_code, price_maps.get(product.id, {})
        )
        items.append(
            CartItemOut(
                id=ci.id,
                product_id=product.id,
                name=product.name,
                model=product.model,
                main_image=product.main_image,
                quantity=ci.quantity,
                retail_price=product.retail_price,
                price=price,
                subtotal=subtotal(price, ci.quantity),
            )
        )

    product_amount = sum((i.subtotal for i in items), Decimal("0"))
    freight_amount = calculate_freight(product_amount)
    return CartSummary(
        items=items,
        product_amount=product_amount,
        freight_amount=freight_amount,
        total_amount=product_amount + freight_amount,
    )


def add_item(db: Session, user: AuthUser, product_id: int, quantity: int) -> CartSummary:
    product = db.get(Product, product_id)
    if product is None:
        raise NotFoundError("商品不存在")
    if product.status != ON_SALE_STATUS:
        raise BusinessError("商品已下架，无法加入购物车")

    existing = db.scalars(
        select(CartItem)
        .where(CartItem.user_id == user.id, CartItem.product_id == product_id)
        .with_for_update()
    ).first()
    if existing is not None:
        new_qty = existing.quantity + quantity
        if new_qty > MAX_CART_ITEM_QUANTITY:
            raise BusinessError(f"单品购物车数量不能超过 {MAX_CART_ITEM_QUANTITY}")
        existing.quantity = new_qty
        db.commit()
        return list_cart(db, user)

    db.add(CartItem(user_id=user.id, product_id=product_id, quantity=quantity))
    try:
        db.commit()
    except IntegrityError:
        # 并发重复加购命中 uq_cart_user_product：回滚后锁定已建行累加数量
        db.rollback()
        existing = db.scalars(
            select(CartItem)
            .where(CartItem.user_id == user.id, CartItem.product_id == product_id)
            .with_for_update()
        ).first()
        if existing is None:
            raise
        new_qty = existing.quantity + quantity
        if new_qty > MAX_CART_ITEM_QUANTITY:
            raise BusinessError(f"单品购物车数量不能超过 {MAX_CART_ITEM_QUANTITY}")
        existing.quantity = new_qty
        db.commit()
    return list_cart(db, user)


def update_item(db: Session, user: AuthUser, item_id: int, quantity: int) -> CartSummary:
    item = db.get(CartItem, item_id)
    if item is None or item.user_id != user.id:
        raise NotFoundError("购物车项不存在")
    product = db.get(Product, item.product_id)
    if product is None or product.status != ON_SALE_STATUS:
        raise BusinessError("商品已下架，无法修改数量")
    item.quantity = quantity
    db.commit()
    return list_cart(db, user)


def remove_item(db: Session, user: AuthUser, item_id: int) -> CartSummary:
    item = db.get(CartItem, item_id)
    if item is None or item.user_id != user.id:
        raise NotFoundError("购物车项不存在")
    db.delete(item)
    db.commit()
    return list_cart(db, user)
