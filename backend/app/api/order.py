"""订单路由(会员)。支持 Idempotency-Key 防重下单与分页查询。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from app.core.deps import get_db, require_member
from app.core.security import AuthUser
from app.schemas.order import OrderBrief, OrderCreate, OrderDetail
from app.services import order as order_service

router = APIRouter(prefix="/orders", tags=["订单"], dependencies=[Depends(require_member)])


@router.post("", response_model=OrderDetail, status_code=201)
def create_order(
    payload: OrderCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key", max_length=64),
    db: Session = Depends(get_db),
    user: AuthUser = Depends(require_member),
) -> OrderDetail:
    return order_service.create_order(db, user, payload, idempotency_key=idempotency_key)


@router.get("", response_model=list[OrderBrief])
def list_orders(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: AuthUser = Depends(require_member),
) -> list[OrderBrief]:
    return order_service.list_orders(db, user, limit=limit, offset=offset)


@router.get("/{order_id}", response_model=OrderDetail)
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(require_member),
) -> OrderDetail:
    return order_service.get_order(db, user, order_id)


@router.post("/{order_id}/cancel", response_model=OrderDetail)
def cancel_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(require_member),
) -> OrderDetail:
    return order_service.cancel_order(db, user, order_id)


@router.post("/{order_id}/confirm", response_model=OrderDetail)
def confirm_receipt(
    order_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(require_member),
) -> OrderDetail:
    return order_service.confirm_receipt(db, user, order_id)
