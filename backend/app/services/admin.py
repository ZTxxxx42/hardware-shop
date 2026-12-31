"""管理端用例:分类、商品、批量分级定价、客户、订单与支付流水查询。"""
from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import BusinessError, ConflictError, NotFoundError
from app.core.logging import audit_log
from app.models import (  # 由 database agent 提供
    Category,
    CustomerLevel,
    MemberProfile,
    Order,
    Payment,
    Product,
    ProductPrice,
    User,
)
from app.schemas.admin import (
    AdminBatchPriceRequest,
    AdminBatchPriceResponse,
    AdminPriceRowOut,
    CategoryCreate,
    CategoryUpdate,
    ProductCreate,
    ProductPriceUpsert,
    ProductUpdate,
)
from app.schemas.catalog import CategoryOut, ProductBrief, ProductPriceItem
from app.schemas.common import PageResult
from app.schemas.member import ProfileOut
from app.schemas.order import OrderBrief
from app.schemas.payment import PaymentOut
from app.services.common import batch_price_map


def _admin_brief(p: Product) -> ProductBrief:
    # 管理员以零售身份看价(架构设计.md 第 5 节)
    return ProductBrief(
        id=p.id,
        category_id=p.category_id,
        name=p.name,
        model=p.model,
        main_image=p.main_image,
        retail_price=p.retail_price,
        price=p.retail_price,
        stock=p.stock,
        status=p.status,
    )


def _profile_out(user: User, profile: MemberProfile | None, level: CustomerLevel | None) -> ProfileOut:
    return ProfileOut(
        user_id=user.id,
        username=user.username,
        phone=user.phone,
        level_code=profile.level_code if profile else None,
        level_name=level.name if level else None,
        real_name=profile.real_name if profile else None,
    )


# ---------- 分类 ----------

def _assert_no_category_cycle(db: Session, category_id: int, new_parent_id: int | None) -> None:
    if new_parent_id is None:
        return
    if new_parent_id == category_id:
        raise BusinessError("分类不能将自身设为父分类")
    visited: set[int] = {category_id}
    cursor: int | None = new_parent_id
    while cursor is not None:
        if cursor in visited:
            raise BusinessError("分类层级存在循环引用，无法更新父分类")
        visited.add(cursor)
        parent = db.get(Category, cursor)
        if parent is None:
            raise NotFoundError("父分类不存在")
        cursor = parent.parent_id


def list_categories(db: Session) -> list[CategoryOut]:
    rows = db.scalars(select(Category).order_by(Category.sort, Category.id)).all()
    return [CategoryOut.model_validate(r) for r in rows]


def create_category(db: Session, payload: CategoryCreate) -> CategoryOut:
    if payload.parent_id is not None and db.get(Category, payload.parent_id) is None:
        raise NotFoundError("父分类不存在")
    category = Category(name=payload.name, parent_id=payload.parent_id, sort=payload.sort)
    db.add(category)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise BusinessError("创建分类失败，请检查父分类参数") from exc
    db.refresh(category)
    audit_log("admin.category_created", category_id=category.id, name=category.name)
    return CategoryOut.model_validate(category)


def update_category(db: Session, category_id: int, payload: CategoryUpdate) -> CategoryOut:
    category = db.get(Category, category_id)
    if category is None:
        raise NotFoundError("分类不存在")

    updates = payload.model_dump(exclude_unset=True)
    if "parent_id" in updates:
        _assert_no_category_cycle(db, category_id, updates["parent_id"])
    for field, value in updates.items():
        if field == "name" and value is None:
            raise BusinessError("分类名称不能为空")
        if field == "sort" and value is None:
            raise BusinessError("排序值不能为空")
        setattr(category, field, value)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise BusinessError("更新分类失败，请检查参数") from exc
    db.refresh(category)
    audit_log("admin.category_updated", category_id=category.id, fields=sorted(updates.keys()))
    return CategoryOut.model_validate(category)


def delete_category(db: Session, category_id: int) -> None:
    category = db.get(Category, category_id)
    if category is None:
        raise NotFoundError("分类不存在")
    has_products = db.scalar(
        select(Product.id).where(Product.category_id == category_id).limit(1)
    )
    if has_products is not None:
        raise ConflictError("该分类下仍有商品，请先转移或删除商品后再删除分类")
    db.delete(category)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("该分类存在关联数据，无法删除") from exc
    audit_log("admin.category_deleted", category_id=category_id)


# ---------- 商品 ----------

def list_products(db: Session, page: int = 1, page_size: int = 20) -> PageResult[ProductBrief]:
    stmt = select(Product)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(Product.id).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return PageResult(total=total, items=[_admin_brief(p) for p in rows])


def create_product(db: Session, payload: ProductCreate) -> ProductBrief:
    if db.get(Category, payload.category_id) is None:
        raise NotFoundError("所属分类不存在")
    product = Product(**payload.model_dump())
    db.add(product)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise BusinessError("创建商品失败，请检查分类与商品字段") from exc
    db.refresh(product)
    audit_log("admin.product_created", product_id=product.id, name=product.name)
    return _admin_brief(product)


def get_product(db: Session, product_id: int) -> ProductBrief:
    product = db.get(Product, product_id)
    if product is None:
        raise NotFoundError("商品不存在")
    return _admin_brief(product)


def update_product(db: Session, product_id: int, payload: ProductUpdate) -> ProductBrief:
    product = db.scalars(
        select(Product).where(Product.id == product_id).with_for_update()
    ).first()
    if product is None:
        raise NotFoundError("商品不存在")

    updates = payload.model_dump(exclude_unset=True)
    if "category_id" in updates:
        if updates["category_id"] is None or db.get(Category, updates["category_id"]) is None:
            raise NotFoundError("所属分类不存在")
    for non_null_field in ("name", "retail_price", "stock", "status"):
        if non_null_field in updates and updates[non_null_field] is None:
            raise BusinessError(f"字段 {non_null_field} 不能为空")

    for field, value in updates.items():
        setattr(product, field, value)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise BusinessError("更新商品失败，请检查字段合法性") from exc
    db.refresh(product)
    audit_log("admin.product_updated", product_id=product.id, fields=sorted(updates.keys()))
    return _admin_brief(product)


# ---------- 分级价格 ----------

def upsert_product_prices(
    db: Session,
    product_id: int,
    payload: ProductPriceUpsert,
) -> list[ProductPriceItem]:
    if db.get(Product, product_id) is None:
        raise NotFoundError("商品不存在")

    requested_levels = {item.level_code for item in payload.prices}
    if requested_levels:
        valid_levels = set(
            db.scalars(
                select(CustomerLevel.code).where(CustomerLevel.code.in_(requested_levels))
            ).all()
        )
        missing_levels = requested_levels - valid_levels
        if missing_levels:
            raise NotFoundError(f"客户等级不存在: {', '.join(sorted(missing_levels))}")

    existing = {
        r.level_code: r
        for r in db.scalars(select(ProductPrice).where(ProductPrice.product_id == product_id)).all()
    }
    for item in payload.prices:
        row = existing.get(item.level_code)
        if row is None:
            new_row = ProductPrice(product_id=product_id, level_code=item.level_code, price=item.price)
            db.add(new_row)
            existing[item.level_code] = new_row
        else:
            row.price = item.price

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise BusinessError("保存分级价格失败") from exc
    audit_log("admin.product_prices_updated", product_id=product_id, count=len(payload.prices))
    return [ProductPriceItem(level_code=r.level_code, price=r.price) for r in existing.values()]


def list_admin_prices(
    db: Session,
    category_id: int | None = None,
    keyword: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> PageResult[AdminPriceRowOut]:
    """批量分页查询商品及其分级价格，彻底消除后台调价页 N+1 请求风暴。"""
    stmt = select(Product)
    if category_id is not None:
        stmt = stmt.where(Product.category_id == category_id)
    if keyword and keyword.strip():
        pattern = f"%{keyword.strip()}%"
        stmt = stmt.where(or_(Product.name.ilike(pattern), Product.model.ilike(pattern)))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(Product.id).offset((page - 1) * page_size).limit(page_size)
    ).all()
    price_maps = batch_price_map(db, [p.id for p in rows])

    items = [
        AdminPriceRowOut(
            product_id=p.id,
            sku_code=p.model or "",
            name=p.name,
            category_id=p.category_id,
            retail_price=p.retail_price,
            stock=p.stock,
            status=p.status,
            prices=[
                ProductPriceItem(level_code=level_code, price=price)
                for level_code, price in sorted(price_maps.get(p.id, {}).items())
            ],
        )
        for p in rows
    ]
    return PageResult(total=total, items=items)


def batch_upsert_prices(
    db: Session,
    payload: AdminBatchPriceRequest,
) -> AdminBatchPriceResponse:
    """在单事务内批量更新最多 200 个商品的分级价格。"""
    product_ids = sorted({item.product_id for item in payload.items})
    existing_products = set(
        db.scalars(select(Product.id).where(Product.id.in_(product_ids))).all()
    )
    missing_products = set(product_ids) - existing_products
    if missing_products:
        raise NotFoundError(f"商品不存在: {', '.join(str(i) for i in sorted(missing_products))}")

    level_codes = sorted({p.level_code for item in payload.items for p in item.prices})
    existing_levels = set(
        db.scalars(select(CustomerLevel.code).where(CustomerLevel.code.in_(level_codes))).all()
    )
    missing_levels = set(level_codes) - existing_levels
    if missing_levels:
        raise NotFoundError(f"客户等级不存在: {', '.join(sorted(missing_levels))}")

    existing_rows = {
        (r.product_id, r.level_code): r
        for r in db.scalars(
            select(ProductPrice).where(ProductPrice.product_id.in_(product_ids))
        ).all()
    }

    for item in payload.items:
        for price_item in item.prices:
            key = (item.product_id, price_item.level_code)
            row = existing_rows.get(key)
            if row is None:
                new_row = ProductPrice(
                    product_id=item.product_id,
                    level_code=price_item.level_code,
                    price=price_item.price,
                )
                db.add(new_row)
                existing_rows[key] = new_row
            else:
                row.price = price_item.price

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise BusinessError("批量保存分级价格失败") from exc

    updated_count = len(product_ids)
    audit_log("admin.prices_batch_updated", updated_count=updated_count)
    return AdminBatchPriceResponse(updated_count=updated_count)


# ---------- 客户 ----------

def list_customers(
    db: Session,
    keyword: str | None = None,
    *,
    limit: int = 50,
    offset: int = 0,
) -> list[ProfileOut]:
    """返回 role=member 的用户,关联会员档案与等级字典;支持关键词过滤与分页。"""
    stmt = (
        select(User, MemberProfile, CustomerLevel)
        .outerjoin(MemberProfile, MemberProfile.user_id == User.id)
        .outerjoin(CustomerLevel, CustomerLevel.code == MemberProfile.level_code)
        .where(User.role == "member")
        .order_by(User.id)
    )
    if keyword and keyword.strip():
        pattern = f"%{keyword.strip()}%"
        stmt = stmt.where(
            or_(
                User.username.ilike(pattern),
                User.phone.ilike(pattern),
                MemberProfile.real_name.ilike(pattern),
            )
        )
    stmt = stmt.offset(offset).limit(limit)
    return [_profile_out(user, profile, level) for user, profile, level in db.execute(stmt).all()]


def set_customer_level(db: Session, user_id: int, level_code: str) -> ProfileOut:
    """为客户指定会员等级:已有档案则更新,否则建档;仅允许操作会员账号。"""
    user = db.get(User, user_id)
    if user is None or user.role != "member":
        raise NotFoundError("客户不存在")

    level = db.get(CustomerLevel, level_code)
    if level is None:
        raise NotFoundError("客户等级不存在")

    profile = db.scalars(select(MemberProfile).where(MemberProfile.user_id == user_id)).first()
    if profile is None:
        profile = MemberProfile(user_id=user_id, level_code=level_code)
        db.add(profile)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            profile = db.scalars(
                select(MemberProfile).where(MemberProfile.user_id == user_id)
            ).first()
            if profile is None:
                raise
            profile.level_code = level_code
            db.commit()
    else:
        profile.level_code = level_code
        db.commit()

    audit_log("admin.customer_level_updated", target_user_id=user_id, level_code=level_code)
    return _profile_out(user, profile, level)


# ---------- 订单与支付流水 ----------

def list_orders(
    db: Session,
    status: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[OrderBrief]:
    stmt = select(Order)
    if status:
        stmt = stmt.where(Order.status == status)
    rows = db.scalars(stmt.order_by(Order.id.desc()).offset(offset).limit(limit)).all()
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


def list_payments(
    db: Session,
    status: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[PaymentOut]:
    stmt = select(Payment)
    if status:
        stmt = stmt.where(Payment.status == status)
    rows = db.scalars(stmt.order_by(Payment.id.desc()).offset(offset).limit(limit)).all()
    return [PaymentOut.model_validate(r) for r in rows]
