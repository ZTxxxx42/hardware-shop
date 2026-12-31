"""后台管理路由(role=admin)。

所有持久化与业务校验统一收口在 services/admin.py 与 services/order.py，
路由层仅做参数绑定与响应适配。
"""
from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import anyio
from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_db, require_admin
from app.core.exceptions import BusinessError
from app.core.logging import audit_log
from app.schemas.admin import (
    AdminBatchPriceRequest,
    AdminBatchPriceResponse,
    AdminPriceRowOut,
    CategoryCreate,
    CategoryUpdate,
    CustomerLevelUpdate,
    ProductCreate,
    ProductPriceUpsert,
    ProductUpdate,
)
from app.schemas.catalog import CategoryOut, ProductBrief, ProductPriceItem
from app.schemas.common import PageResult
from app.schemas.member import ProfileOut
from app.schemas.order import OrderBrief, OrderDetail, OrderShipRequest
from app.schemas.payment import PaymentOut
from app.services import admin as admin_service
from app.services import order as order_service

router = APIRouter(prefix="/admin", tags=["管理"], dependencies=[Depends(require_admin)])


# ---------- 分类 ----------

@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)) -> list[CategoryOut]:
    return admin_service.list_categories(db)


@router.post("/categories", response_model=CategoryOut, status_code=201)
def create_category(payload: CategoryCreate, db: Session = Depends(get_db)) -> CategoryOut:
    return admin_service.create_category(db, payload)


@router.patch("/categories/{category_id}", response_model=CategoryOut)
def update_category(
    category_id: int,
    payload: CategoryUpdate,
    db: Session = Depends(get_db),
) -> CategoryOut:
    return admin_service.update_category(db, category_id, payload)


@router.delete("/categories/{category_id}", status_code=204, response_model=None)
def delete_category(category_id: int, db: Session = Depends(get_db)) -> None:
    admin_service.delete_category(db, category_id)


# ---------- 商品 ----------

@router.get("/products", response_model=PageResult[ProductBrief])
def list_products(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PageResult[ProductBrief]:
    return admin_service.list_products(db, page=page, page_size=page_size)


@router.post("/products", response_model=ProductBrief, status_code=201)
def create_product(payload: ProductCreate, db: Session = Depends(get_db)) -> ProductBrief:
    return admin_service.create_product(db, payload)


@router.get("/products/{product_id}", response_model=ProductBrief)
def get_product(product_id: int, db: Session = Depends(get_db)) -> ProductBrief:
    return admin_service.get_product(db, product_id)


@router.patch("/products/{product_id}", response_model=ProductBrief)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
) -> ProductBrief:
    return admin_service.update_product(db, product_id, payload)


@router.put("/products/{product_id}/prices", response_model=list[ProductPriceItem])
def upsert_product_prices(
    product_id: int,
    payload: ProductPriceUpsert,
    db: Session = Depends(get_db),
) -> list[ProductPriceItem]:
    """按等级批量设置单品价格,展开写入 product_price 冗余落库(架构设计.md 3.2)。"""
    return admin_service.upsert_product_prices(db, product_id, payload)


# ---------- 批量分级价格 ----------

@router.get("/prices", response_model=PageResult[AdminPriceRowOut])
def list_admin_prices(
    category_id: int | None = Query(None, gt=0),
    keyword: str | None = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> PageResult[AdminPriceRowOut]:
    """分页返回商品及全部分级价，供后台调价页一次拉取（消除 N+1）。"""
    return admin_service.list_admin_prices(
        db,
        category_id=category_id,
        keyword=keyword,
        page=page,
        page_size=page_size,
    )


@router.put("/prices/batch", response_model=AdminBatchPriceResponse)
def batch_upsert_prices(
    payload: AdminBatchPriceRequest,
    db: Session = Depends(get_db),
) -> AdminBatchPriceResponse:
    """在单事务内批量更新多个商品的分级价格（1..200 项）。"""
    return admin_service.batch_upsert_prices(db, payload)


# ---------- 客户 ----------

@router.get("/customers", response_model=list[ProfileOut])
def list_customers(
    keyword: str | None = Query(None, max_length=100),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[ProfileOut]:
    """列出前台会员;keyword 按账号/手机/姓名模糊过滤,支持 limit/offset 分页。"""
    return admin_service.list_customers(db, keyword, limit=limit, offset=offset)


@router.patch("/customers/{user_id}", response_model=ProfileOut)
def set_customer_level(
    user_id: int,
    payload: CustomerLevelUpdate,
    db: Session = Depends(get_db),
) -> ProfileOut:
    """为客户指定会员等级(零售/批发/VIP)。"""
    return admin_service.set_customer_level(db, user_id, payload.level_code)


# ---------- 订单 ----------

@router.get("/orders", response_model=list[OrderBrief])
def list_orders(
    status: str | None = Query(None, max_length=32),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[OrderBrief]:
    return admin_service.list_orders(db, status=status, limit=limit, offset=offset)


@router.patch("/orders/{order_id}/ship", response_model=OrderDetail)
def ship_order(
    order_id: int,
    payload: OrderShipRequest,
    db: Session = Depends(get_db),
) -> OrderDetail:
    return order_service.ship_order(db, order_id, payload)


# ---------- 支付流水 ----------

@router.get("/payments", response_model=list[PaymentOut])
def list_payments(
    status: str | None = Query(None, max_length=16),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[PaymentOut]:
    return admin_service.list_payments(db, status=status, limit=limit, offset=offset)


# ---------- 图片上传 ----------

_ALLOWED_IMAGE_TYPES: dict[str, str] = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
}

_POLYGLOT_SIGNATURES = (b"<script", b"<svg", b"<!doctype html", b"<html")


def _detect_image_ext(data: bytes) -> str | None:
    """校验 PNG / JPEG / WebP 魔数与基础头结构，拒绝伪造或截断报文。"""
    if len(data) >= 24 and data.startswith(b"\x89PNG\r\n\x1a\n") and data[12:16] == b"IHDR":
        return ".png"
    if len(data) >= 16 and data.startswith(b"\xff\xd8\xff") and data[3] >= 0xC0:
        return ".jpg"
    if (
        len(data) >= 16
        and data[:4] == b"RIFF"
        and data[8:12] == b"WEBP"
        and data[12:15] == b"VP8"
    ):
        return ".webp"
    return None


def _write_upload_file(upload_dir: Path, filename: str, content: bytes) -> None:
    upload_dir.mkdir(parents=True, exist_ok=True)
    (upload_dir / filename).write_bytes(content)


@router.post("/uploads/image", status_code=201)
async def upload_product_image(file: UploadFile = File(...)) -> dict[str, str]:
    """上传商品图片（严格校验 MIME 与魔数一致、基础文件头与体积上限 5MB，磁盘写入下沉工作线程）。"""
    expected_ext = _ALLOWED_IMAGE_TYPES.get(file.content_type or "")
    if expected_ext is None:
        raise BusinessError("仅支持 PNG、JPEG、WebP 格式图片")

    content = await file.read(settings.upload_max_size_bytes + 1)
    if not content:
        raise BusinessError("上传图片不能为空")
    if len(content) > settings.upload_max_size_bytes:
        raise BusinessError("图片体积超过上限（最大 5MB）")

    detected_ext = _detect_image_ext(content)
    if detected_ext is None or detected_ext != expected_ext:
        raise BusinessError("文件内容与声明的图片格式不匹配")

    sample_lower = content[:2048].lower()
    if any(sig in sample_lower for sig in _POLYGLOT_SIGNATURES):
        raise BusinessError("检测到非法文件内容，拒绝上传")

    upload_dir = Path(settings.upload_dir)
    filename = f"{uuid4().hex}{detected_ext}"
    await anyio.to_thread.run_sync(_write_upload_file, upload_dir, filename, content)
    audit_log("admin.image_uploaded", filename=filename, size_bytes=len(content))
    return {"filename": filename, "url": f"/uploads/{filename}"}
