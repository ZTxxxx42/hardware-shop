"""通用 schema、金额类型与图片地址校验。"""
from __future__ import annotations

import re
from decimal import Decimal
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")

LevelCode = Literal["retail", "wholesale", "vip"]
ProductStatus = Literal["ON_SALE", "OFF_SALE"]

MoneyDecimal = Annotated[
    Decimal,
    Field(
        ge=0,
        le=Decimal("99999999.99"),
        max_digits=10,
        decimal_places=2,
        allow_inf_nan=False,
    ),
]

_SAFE_SLUG_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
_SAFE_HTTP_URL_RE = re.compile(r"^https?://[^\s/$.?#].[^\s]*$", re.IGNORECASE)
_SAFE_UPLOAD_PATH_RE = re.compile(r"^/uploads/[a-zA-Z0-9._/-]{1,400}$")


def validate_image_ref(value: str | None) -> str | None:
    """校验商品主图地址：仅允许 http(s) URL、/uploads/ 相对路径或内置素材 slug。"""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > 512:
        raise ValueError("图片地址长度不能超过 512 字符")
    if cleaned.startswith("//") or ".." in cleaned or "\\" in cleaned:
        raise ValueError("图片地址格式非法")
    if (
        _SAFE_SLUG_RE.match(cleaned)
        or _SAFE_UPLOAD_PATH_RE.match(cleaned)
        or _SAFE_HTTP_URL_RE.match(cleaned)
    ):
        return cleaned
    raise ValueError("图片地址仅支持 http(s) URL、/uploads/ 路径或合法素材标识")


class ORMModel(BaseModel):
    """支持从 SQLAlchemy ORM 对象直接构造的响应模型基类。"""

    model_config = ConfigDict(from_attributes=True)


class PageResult(BaseModel, Generic[T]):
    total: int
    items: list[T]
