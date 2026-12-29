"""定时清理超时未支付订单并回补预占库存（幂等，可由 cron / 定时任务重复调用）。

用法（在 backend/ 目录）：
    python -m scripts.expire_orders
"""
from __future__ import annotations

from app.core.config import settings
from app.core.db import SessionLocal
from app.services.order import cancel_expired_orders


def main() -> None:
    with SessionLocal() as db:
        count = cancel_expired_orders(db, expire_minutes=settings.order_unpaid_expire_minutes)
    print(f"[expire_orders] 已自动取消并回补库存的超时订单数: {count}")


if __name__ == "__main__":
    main()
