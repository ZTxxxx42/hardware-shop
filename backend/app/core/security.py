"""安全:JWT 生成/校验 + 原生 bcrypt 密码哈希。

JWT 无状态认证(架构设计.md 第 5 节):payload 携带 sub/role/level_code/tv(token_version)。
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Any

import bcrypt
import jwt

from app.core.config import settings

ALGORITHM = settings.jwt_algorithm
MAX_BCRYPT_PASSWORD_BYTES = 72


@dataclass(frozen=True)
class AuthUser:
    """依赖注入后的当前登录用户视图。"""

    id: int
    username: str
    role: str
    level_code: str | None
    phone: str | None
    token_version: int = 0


def hash_password(password: str) -> str:
    """使用原生 bcrypt 生成 $2b$ 密码哈希（与历史 passlib[bcrypt] 哈希完全兼容）。"""
    encoded = password.encode("utf-8")
    if len(encoded) > MAX_BCRYPT_PASSWORD_BYTES:
        raise ValueError("密码 UTF-8 字节长度不能超过 72 字节")
    hashed = bcrypt.hashpw(encoded, bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """校验明文密码与 bcrypt 哈希，格式非法或超长时安全返回 False。"""
    if not plain or not hashed:
        return False
    encoded = plain.encode("utf-8")
    if len(encoded) > MAX_BCRYPT_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(encoded, hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_access_token(
    user_id: int,
    role: str,
    level_code: str | None = None,
    expires_delta: dt.timedelta | None = None,
    token_version: int = 0,
) -> str:
    now = dt.datetime.now(dt.timezone.utc)
    expire = now + (expires_delta or dt.timedelta(minutes=settings.access_token_expire_minutes))
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "tv": token_version,
        "iat": now,
        "exp": expire,
    }
    if level_code:
        payload["level_code"] = level_code
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any]:
    """校验签名与过期时间,失败时抛 jwt 异常,由调用方转换为 401。"""
    return jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
