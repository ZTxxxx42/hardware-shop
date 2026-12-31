"""认证相关 schema。"""
from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, field_validator

from app.core.security import MAX_BCRYPT_PASSWORD_BYTES
from app.schemas.common import ORMModel


class RegisterRequest(BaseModel):
    username: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=3, max_length=50),
    ]
    password: str = Field(min_length=6, max_length=128)
    phone: str | None = Field(default=None, max_length=20)

    @field_validator("password")
    @classmethod
    def validate_password_byte_length(cls, value: str) -> str:
        if len(value.encode("utf-8")) > MAX_BCRYPT_PASSWORD_BYTES:
            raise ValueError("密码 UTF-8 字节长度不能超过 72 字节")
        return value


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class WeChatLoginRequest(BaseModel):
    code: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=128),
    ]


class UserBrief(ORMModel):
    id: int
    username: str
    role: str
    phone: str | None = None
    level_code: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserBrief


class LogoutResponse(BaseModel):
    detail: str
