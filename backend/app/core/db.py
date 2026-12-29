"""数据库引擎与会话工厂。

database agent 负责 `app.models` 元数据与 `alembic`;本模块只提供应用层会话,
URL 取自 `app.core.config.settings.database_url`,避免与 models/alembic 目录冲突。
"""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

_is_sqlite = settings.database_url.startswith("sqlite")
_engine_kwargs: dict[str, object] = {"pool_pre_ping": True}
if not _is_sqlite:
    # 生产 PostgreSQL 连接池参数；SQLite 测试环境跳过以免报错
    _engine_kwargs.update(
        pool_size=10,
        max_overflow=20,
        pool_recycle=1800,
    )

engine = create_engine(settings.database_url, **_engine_kwargs)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
