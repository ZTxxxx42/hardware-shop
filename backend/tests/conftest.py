from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import db as db_module
from app.core.config import settings
from app.core.deps import get_db
from app.main import create_app
from app.models import Base

TEST_SECRET_KEY = "test-secret-key-at-least-32-bytes-long-0123456789"


@pytest.fixture(autouse=True)
def _secure_test_secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """统一为测试注入 >=32 字节密钥，消除 PyJWT 短密钥告警并避免依赖本地 .env。"""
    monkeypatch.setattr(settings, "secret_key", TEST_SECRET_KEY)


@pytest.fixture
def db() -> Generator[Session, None, None]:
    """每个测试使用独立内存库，绝不连接开发数据库。"""
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.fixture
def api_context(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    """提供带独立内存 SQLite 库与临时上传目录的 FastAPI TestClient。"""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    monkeypatch.setattr(settings, "debug", False)
    monkeypatch.setattr(db_module, "engine", engine)
    import app.main as main_module

    monkeypatch.setattr(main_module, "engine", engine)

    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        session = TestingSessionLocal()
        try:
            yield session
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app, raise_server_exceptions=False) as client:
        yield client, TestingSessionLocal

    engine.dispose()
