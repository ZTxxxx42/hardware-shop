"""结构化 JSON 日志、请求关联 ID 与关键业务审计日志。"""
from __future__ import annotations

import datetime as dt
import json
import logging
import sys
from contextvars import ContextVar
from typing import Any

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

_STANDARD_RECORD_ATTRS = frozenset(
    {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "module",
        "msecs",
        "message",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "taskName",
        "thread",
        "threadName",
        "structured_fields",
    }
)


class JsonFormatter(logging.Formatter):
    """输出单行结构化 JSON 日志，便于容器日志采集与检索。"""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": dt.datetime.fromtimestamp(record.created, tz=dt.timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": request_id_var.get(),
            "message": record.getMessage(),
        }
        structured = getattr(record, "structured_fields", None)
        if isinstance(structured, dict):
            payload.update(structured)
        for key, value in record.__dict__.items():
            if key not in _STANDARD_RECORD_ATTRS and not key.startswith("_"):
                payload[key] = value
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(level: str = "INFO") -> None:
    """配置根日志为 stdout JSON 输出（幂等）。"""
    log_level = getattr(logging, level.upper(), logging.INFO)
    root = logging.getLogger()
    root.setLevel(log_level)

    if not any(getattr(h, "_hardware_shop_json", False) for h in root.handlers):
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        setattr(handler, "_hardware_shop_json", True)
        root.handlers = [handler]


audit_logger = logging.getLogger("app.audit")


def audit_log(event: str, *, level: int = logging.INFO, **fields: Any) -> None:
    """记录关键业务审计事件（嵌套在 structured_fields 中，避免与 LogRecord 保留属性冲突）。"""
    audit_logger.log(
        level,
        event,
        extra={"structured_fields": {"event": event, **fields}},
    )
