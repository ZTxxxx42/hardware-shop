"""商品目录用例:分类、商品列表/详情,按登录态动态取价。"""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import NotFoundError
from app.core.security import AuthUser
from app.domain.pricing import resolve_product_price
from app.models import (  # 由 database agent 提供
    Category,
    Product,
    ProductImage,
    ProductPrice,
    ProductSpec,
)
from app.schemas.catalog import (
    CategoryOut,
    ProductBrief,
    ProductDetail,
    ProductImageOut,
    ProductPriceItem,
    ProductSpecOut,
)
from app.schemas.common import PageResult
from app.services.common import batch_price_map

ON_SALE_STATUS = "ON_SALE"


def list_categories(db: Session) -> list[CategoryOut]:
    rows = db.scalars(select(Category).order_by(Category.sort, Category.id)).all()
    return [CategoryOut.model_validate(r) for r in rows]


def _price_map(db: Session, product_id: int) -> dict[str, Decimal]:
    rows = db.scalars(select(ProductPrice).where(ProductPrice.product_id == product_id)).all()
    return {r.level_code: r.price for r in rows}


def _to_brief(
    product: Product,
    level_code: str | None,
    price_map: dict[str, Decimal],
) -> ProductBrief:
    return ProductBrief(
        id=product.id,
        category_id=product.category_id,
        name=product.name,
        model=product.model,
        main_image=product.main_image,
        retail_price=product.retail_price,
        price=resolve_product_price(product.retail_price, level_code, price_map),
        stock=product.stock,
        status=product.status,
    )


def list_products(
    db: Session,
    user: AuthUser | None,
    category_id: int | None = None,
    keyword: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PageResult[ProductBrief]:
    level_code = user.level_code if user else None
    stmt = select(Product).where(Product.status == ON_SALE_STATUS)
    if category_id is not None:
        stmt = stmt.where(Product.category_id == category_id)
    if keyword and keyword.strip():
        pattern = f"%{keyword.strip()}%"
        stmt = stmt.where(or_(Product.name.ilike(pattern), Product.model.ilike(pattern)))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Product.id).offset((page - 1) * page_size).limit(page_size)).all()
    price_maps = batch_price_map(db, [p.id for p in rows]) if level_code else {}
    items = [_to_brief(p, level_code, price_maps.get(p.id, {})) for p in rows]
    return PageResult(total=total, items=items)


def get_product(db: Session, user: AuthUser | None, product_id: int) -> ProductDetail:
    product = db.scalars(
        select(Product)
        .options(
            selectinload(Product.prices),
            selectinload(Product.images),
            selectinload(Product.specs),
        )
        .where(Product.id == product_id, Product.status == ON_SALE_STATUS)
    ).first()
    if product is None:
        raise NotFoundError("商品不存在")

    level_code = user.level_code if user else None
    prices = product.prices
    price_map = {p.level_code: p.price for p in prices}
    brief = _to_brief(product, level_code, price_map)
    images = sorted(product.images, key=lambda i: (i.sort, i.id))
    specs = product.specs

    # 分级价格仅管理员可见,避免游客/会员看到其他等级价
    level_prices = (
        [ProductPriceItem(level_code=p.level_code, price=p.price) for p in prices]
        if user is not None and user.role == "admin"
        else []
    )

    return ProductDetail(
        **brief.model_dump(),
        description=product.description,
        images=[ProductImageOut.model_validate(i) for i in images],
        specs=[ProductSpecOut.model_validate(s) for s in specs],
        level_prices=level_prices,
    )
