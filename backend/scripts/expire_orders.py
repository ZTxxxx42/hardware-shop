"""定时清理超时未支付订单并回补预占库存（幂等，循环排空积压批次）。

用法（在 backend/ 目录）：
    python -m scripts.expire_orders
"""
from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import SessionLocal
from app.core.logging import configure_logging
from app.services.order import cancel_expired_orders

logger = logging.getLogger("scripts.expire_orders")

DEFAULT_BATCH_SIZE = 100


def drain_expired_orders(
    db: Session,
    *,
    expire_minutes: int,
    batch_size: int = DEFAULT_BATCH_SIZE,
) -> int:
    """循环调用 cancel_expired_orders 直到单批返回数小于 batch_size，避免积压。"""
    total = 0
    batches = 0
    while True:
        count = cancel_expired_orders(
            db,
            expire_minutes=expire_minutes,
            batch_size=batch_size,
        )
        total += count
        batches += 1
        if count < batch_size:
            break
    logger.info(
        "expire_orders_completed",
        extra={
            "expired_total": total,
            "batches": batches,
            "expire_minutes": expire_minutes,
            "batch_size": batch_size,
        },
    )
    return total


def main() -> None:
    configure_logging(settings.log_level)
    with SessionLocal() as db:
        total = drain_expired_orders(
            db,
            expire_minutes=settings.order_unpaid_expire_minutes,
            batch_size=DEFAULT_BATCH_SIZE,
        )
    logger.info("expire_orders_summary", extra={"expired_total": total})


if __name__ == "__main__":
    main()
