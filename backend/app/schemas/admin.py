"""后台管理 schema(admin)。"""
from __future__ import annotations

from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, field_validator

from app.schemas.catalog import ProductPriceItem
from app.schemas.common import LevelCode, MoneyDecimal, ProductStatus, validate_image_ref


class CategoryCreate(BaseModel):
    name: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=128),
    ]
    parent_id: int | None = Field(default=None, gt=0)
    sort: int = Field(default=0, ge=-100000, le=100000)


class CategoryUpdate(BaseModel):
    name: (
        Annotated[
            str,
            StringConstraints(strip_whitespace=True, min_length=1, max_length=128),
        ]
        | None
    ) = None
    parent_id: int | None = Field(default=None, gt=0)
    sort: int | None = Field(default=None, ge=-100000, le=100000)


class ProductCreate(BaseModel):
    category_id: int = Field(gt=0)
    name: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=255),
    ]
    model: str | None = Field(default=None, max_length=128)
    description: str | None = Field(default=None, max_length=5000)
    retail_price: MoneyDecimal
    stock: int = Field(default=0, ge=0, le=10_000_000)
    status: ProductStatus = "ON_SALE"
    main_image: str | None = Field(default=None, max_length=512)

    @field_validator("main_image")
    @classmethod
    def check_main_image(cls, value: str | None) -> str | None:
        return validate_image_ref(value)


class ProductUpdate(BaseModel):
    category_id: int | None = Field(default=None, gt=0)
    name: (
        Annotated[
            str,
            StringConstraints(strip_whitespace=True, min_length=1, max_length=255),
        ]
        | None
    ) = None
    model: str | None = Field(default=None, max_length=128)
    description: str | None = Field(default=None, max_length=5000)
    retail_price: MoneyDecimal | None = None
    stock: int | None = Field(default=None, ge=0, le=10_000_000)
    status: ProductStatus | None = None
    main_image: str | None = Field(default=None, max_length=512)

    @field_validator("main_image")
    @classmethod
    def check_main_image(cls, value: str | None) -> str | None:
        return validate_image_ref(value)


class ProductPriceUpsert(BaseModel):
    """按等级批量设置价格,展开写入 product_price 冗余落库(架构设计.md 3.2)。"""

    prices: list[ProductPriceItem] = Field(max_length=10)


class AdminPriceRowOut(BaseModel):
    """后台分级定价列表行（聚合商品基础信息与全部分级价）。"""

    product_id: int
    sku_code: str
    name: str
    category_id: int
    retail_price: Decimal
    stock: int
    status: str
    prices: list[ProductPriceItem]


class AdminBatchPriceItem(BaseModel):
    product_id: int = Field(gt=0)
    prices: list[ProductPriceItem] = Field(min_length=1, max_length=10)


class AdminBatchPriceRequest(BaseModel):
    items: list[AdminBatchPriceItem] = Field(min_length=1, max_length=200)


class AdminBatchPriceResponse(BaseModel):
    updated_count: int


class CustomerLevelUpdate(BaseModel):
    """管理员为客户指定会员等级,level_code 限定为固定三级字典。"""

    level_code: LevelCode
