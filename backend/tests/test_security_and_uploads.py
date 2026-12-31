"""原生 bcrypt 密码哈希、种子口令保护与管理员商品图片上传单元测试。"""
from __future__ import annotations

import asyncio
from io import BytesIO
from pathlib import Path

import pytest
from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.api.admin import upload_product_image
from app.core.config import settings
from app.core.exceptions import BusinessError
from app.core.security import hash_password, verify_password
from app.models import CustomerLevel, User
from scripts.seed import upsert_users

VALID_PNG = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + b"\x00" * 24
VALID_JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF" + b"\x00" * 24
VALID_WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 24


def test_native_bcrypt_hash_and_verify() -> None:
    hashed = hash_password("StrongPass!123")
    assert hashed.startswith("$2b$")
    assert verify_password("StrongPass!123", hashed)
    assert not verify_password("wrong-pass", hashed)
    assert not verify_password("anything", "not-a-valid-hash")
    assert not verify_password("", hashed)
    # 超过 72 UTF-8 字节时不抛出 500 异常，verify 安全返回 False，hash 明确抛 ValueError
    over_limit = "A" * 73
    assert not verify_password(over_limit, hashed)
    with pytest.raises(ValueError, match="72"):
        hash_password(over_limit)


def test_upload_product_image_valid_formats_and_rejects_invalid(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))

    for mime, payload, ext in (
        ("image/png", VALID_PNG, ".png"),
        ("image/jpeg", VALID_JPEG, ".jpg"),
        ("image/webp", VALID_WEBP, ".webp"),
    ):
        valid_file = UploadFile(
            file=BytesIO(payload),
            filename=f"bolt{ext}",
            headers={"content-type": mime},
        )
        result = asyncio.run(upload_product_image(valid_file))
        assert result["url"].startswith("/uploads/")
        assert result["filename"].endswith(ext)
        assert (tmp_path / result["filename"]).read_bytes() == payload

    # 伪造 MIME 但魔数不合法应被拒绝
    fake_png = UploadFile(
        file=BytesIO(b"not-a-real-png"),
        filename="evil.png",
        headers={"content-type": "image/png"},
    )
    with pytest.raises(BusinessError):
        asyncio.run(upload_product_image(fake_png))

    # MIME 与实际魔数不一致（声明 PNG 实际传 JPEG）应被拒绝
    mismatched = UploadFile(
        file=BytesIO(VALID_JPEG),
        filename="mismatch.png",
        headers={"content-type": "image/png"},
    )
    with pytest.raises(BusinessError, match="不匹配"):
        asyncio.run(upload_product_image(mismatched))

    # 含脚本标签的多态载荷应被拒绝
    polyglot = UploadFile(
        file=BytesIO(VALID_PNG + b"<script>alert(1)</script>"),
        filename="poly.png",
        headers={"content-type": "image/png"},
    )
    with pytest.raises(BusinessError, match="非法"):
        asyncio.run(upload_product_image(polyglot))

    # 超出体积上限应被拒绝
    monkeypatch.setattr(settings, "upload_max_size_bytes", 32)
    oversized = UploadFile(
        file=BytesIO(VALID_PNG + b"\x00" * 64),
        filename="big.png",
        headers={"content-type": "image/png"},
    )
    with pytest.raises(BusinessError, match="体积"):
        asyncio.run(upload_product_image(oversized))

    # 不支持的 MIME 应被拒绝
    svg_file = UploadFile(
        file=BytesIO(b"<svg></svg>"),
        filename="icon.svg",
        headers={"content-type": "image/svg+xml"},
    )
    with pytest.raises(BusinessError):
        asyncio.run(upload_product_image(svg_file))


def test_seed_never_overwrites_existing_admin_password(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db.add(CustomerLevel(code="wholesale", name="批发客户", sort=2))
    custom_hash = hash_password("CustomStrongAdminPass!2026")
    db.add(User(username="admin", password_hash=custom_hash, role="admin"))
    db.commit()

    monkeypatch.setenv("ALLOW_DEMO_SEED", "true")
    upsert_users(db)
    db.commit()

    admin = db.query(User).filter(User.username == "admin").one()
    assert admin.password_hash == custom_hash
    assert verify_password("CustomStrongAdminPass!2026", admin.password_hash)
    assert not verify_password("admin123", admin.password_hash)
