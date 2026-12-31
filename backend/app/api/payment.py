"""支付回调路由。仅验签,不鉴权(架构设计.md 6.2),保留原始报文与请求头供渠道验签。"""
from __future__ import annotations

import anyio
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.deps import get_db
from app.schemas.payment import PaymentNotifyPayload
from app.services import payment as payment_service

router = APIRouter(prefix="/payment", tags=["支付回调"])


@router.post("/notify/{channel}")
async def payment_notify(
    channel: str,
    payload: PaymentNotifyPayload,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    raw_body = await request.body()
    headers = dict(request.headers)
    # 在工作线程执行同步数据库事务，避免阻塞事件循环
    await anyio.to_thread.run_sync(
        lambda: payment_service.handle_notify(
            db,
            channel,
            payload,
            raw_body=raw_body,
            headers=headers,
        )
    )
    return {"code": "SUCCESS", "message": "ok"}
