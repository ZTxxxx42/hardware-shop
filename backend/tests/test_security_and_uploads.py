"""原生 bcrypt 密码哈希与管理员商品图片上传单元测试。"""
from __future__ import annotations

import asyncio
from io import BytesIO
from pathlib import Path

import pytest
from fastapi import UploadFile

from app.api.admin import upload_product_image
from app.core.config import settings
from app.core.exceptions import BusinessError
from app.core.security import hash_password, verify_password


def test_native_bcrypt_hash_and_verify() -> None:
    hashed = hash_password("StrongPass!123")
    assert hashed.startswith("$2b$")
    assert verify_password("StrongPass!123", hashed)
    assert not verify_password("wrong-pass", hashed)
    assert not verify_password("anything", "not-a-valid-hash")
    assert not verify_password("", hashed)


def test_upload_product_image_valid_png_and_rejects_invalid(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    valid_file = UploadFile(
        file=BytesIO(png_bytes),
        filename="bolt.png",
        headers={"content-type": "image/png"},
    )
    result = asyncio.run(upload_product_image(valid_file))
    assert result["url"].startswith("/uploads/")
    assert result["filename"].endswith(".png")
    assert (tmp_path / result["filename"]).read_bytes() == png_bytes

    # 伪造 MIME 但魔数不合法应被拒绝
    fake_png = UploadFile(
        file=BytesIO(b"not-a-real-png"),
        filename="evil.png",
        headers={"content-type": "image/png"},
    )
    with pytest.raises(BusinessError):
        asyncio.run(upload_product_image(fake_png))

    # 不支持的 MIME 应被拒绝
    svg_file = UploadFile(
        file=BytesIO(b"<svg></svg>"),
        filename="icon.svg",
        headers={"content-type": "image/svg+xml"},
    )
    with pytest.raises(BusinessError):
        asyncio.run(upload_product_image(svg_file))
