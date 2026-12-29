"""服务层公共小工具。"""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ProductPrice

# MVP 简化:统一运费,后续可扩展「满额包邮 / 运费模板」(架构设计.md 7.1)。
FREE_SHIPPING_THRESHOLD: Decimal = Decimal("0")


def calculate_freight(product_amount: Decimal) -> Decimal:
    """MVP 统一运费为 0;满额包邮阈值待运营配置后启用。"""
    if FREE_SHIPPING_THRESHOLD and product_amount >= FREE_SHIPPING_THRESHOLD:
        return Decimal("0")
    return Decimal("0")  # TODO: 引入统一运费后替换


def batch_price_map(db: Session, product_ids: list[int]) -> dict[int, dict[str, Decimal]]:
    """批量查询指定商品的分级价格映射，供目录与下单复用，避免 N+1 查询。"""
    if not product_ids:
        return {}
    rows = db.scalars(select(ProductPrice).where(ProductPrice.product_id.in_(product_ids))).all()
    price_maps: dict[int, dict[str, Decimal]] = {pid: {} for pid in product_ids}
    for row in rows:
        price_maps.setdefault(row.product_id, {})[row.level_code] = row.price
    return price_maps
