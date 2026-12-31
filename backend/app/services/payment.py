"""支付用例:原始报文验签、跨渠道防重、对账异常记录、幂等状态流转。

幂等保证(架构设计.md 6.2):payment(order_id, channel) 唯一约束 + 订单状态机 + 事务。
库存已在下单时预占,回调不二次扣减(见 services/order.py 与 docs/api/issues.md)。
"""
from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Mapping

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, PaymentVerifyError
from app.core.logging import audit_log
from app.domain.order_state import OrderStatus, assert_transition
from app.domain.payment import PaymentStatus, is_success_payment
from app.models import Order, Payment, PaymentReconciliation  # 由 database agent 提供
from app.schemas.payment import PaymentNotifyPayload


def _verify_signature(
    channel: str,
    raw_body: bytes,
    headers: Mapping[str, str],
) -> None:
    """未接入真实渠道验签前必须失败关闭，不得流转订单。

    后续接入微信支付 v3 / 支付宝 RSA2 时，直接基于 raw_body + headers 完成验签与重放窗口校验。
    """
    raise PaymentVerifyError(
        "支付渠道真实验签尚未实现，拒绝处理回调",
        status_code=503,
    )


def _record_reconciliation(
    db: Session,
    order: Order,
    channel: str,
    payload: PaymentNotifyPayload,
    raw_body: bytes,
    reason: str,
) -> None:
    """幂等记录异常支付回调至 payment_reconciliation，避免已取消订单的真实付款被静默丢弃。"""
    existing = db.scalars(
        select(PaymentReconciliation).where(
            PaymentReconciliation.order_id == order.id,
            PaymentReconciliation.channel == channel,
            PaymentReconciliation.trade_no == payload.trade_no,
        )
    ).first()
    if existing is None:
        raw_text = (
            raw_body.decode("utf-8", errors="replace")
            if raw_body
            else payload.model_dump_json()
        )
        db.add(
            PaymentReconciliation(
                order_id=order.id,
                channel=channel,
                trade_no=payload.trade_no,
                amount=payload.amount,
                order_status_at_notify=order.status,
                reason=reason,
                raw_payload=raw_text,
            )
        )
        try:
            db.commit()
        except IntegrityError:
            db.rollback()

    audit_log(
        "payment.reconciliation_required",
        level=logging.ERROR,
        order_id=order.id,
        order_no=order.order_no,
        channel=channel,
        trade_no=payload.trade_no,
        amount=str(payload.amount),
        order_status=order.status,
        reason=reason,
    )


def handle_notify(
    db: Session,
    channel: str,
    payload: PaymentNotifyPayload,
    *,
    raw_body: bytes = b"",
    headers: Mapping[str, str] | None = None,
) -> bool:
    """处理支付网关异步回调,返回 True 表示应向网关应答成功。"""
    _verify_signature(channel, raw_body, headers or {})

    if channel != payload.channel:
        raise PaymentVerifyError("支付渠道与回调载荷不一致")
    if payload.status != PaymentStatus.SUCCESS:
        raise PaymentVerifyError("仅接受支付成功状态的回调")

    order = db.scalars(
        select(Order).where(Order.order_no == payload.order_no).with_for_update()
    ).first()
    if order is None:
        raise NotFoundError("订单不存在")
    if payload.amount != order.total_amount:
        raise PaymentVerifyError("支付金额与订单金额不一致")

    order_payments = db.scalars(
        select(Payment).where(Payment.order_id == order.id)
    ).all()
    payment = next((p for p in order_payments if p.channel == channel), None)

    # 禁止跨渠道重复成功：若其他渠道已支付成功，拒绝再次记账
    other_success = next(
        (p for p in order_payments if p.channel != channel and is_success_payment(p.status)),
        None,
    )
    if other_success is not None:
        raise PaymentVerifyError("订单已通过其他渠道完成支付")

    if payment is not None and payload.amount != payment.amount:
        raise PaymentVerifyError("支付金额与已有支付单不一致")

    # 幂等命中必须同时核对流水号，禁止不同流水复用成功状态。
    if payment is not None and is_success_payment(payment.status):
        if payment.trade_no != payload.trade_no:
            raise PaymentVerifyError("重复支付回调的交易流水号不一致")
        return True

    # 已取消订单收到延迟到达的有效支付成功回调：落库对账异常单并告警，不回退已取消状态
    if order.status == OrderStatus.CANCELLED:
        _record_reconciliation(
            db,
            order,
            channel,
            payload,
            raw_body,
            reason="已取消订单收到有效支付成功回调，需人工核销退款或履约",
        )
        return True

    now = dt.datetime.now(dt.timezone.utc)

    # 订单已支付但本渠道流水未成功(异常中断):补齐流水后幂等应答
    if order.status == OrderStatus.PAID:
        if payment is None:
            db.add(
                Payment(
                    order_id=order.id,
                    channel=channel,
                    trade_no=payload.trade_no,
                    amount=payload.amount,
                    status=PaymentStatus.SUCCESS,
                    paid_at=now,
                )
            )
        else:
            payment.trade_no = payload.trade_no
            payment.amount = payload.amount
            payment.status = PaymentStatus.SUCCESS
            payment.paid_at = now
        db.commit()
        audit_log(
            "payment.repaired",
            order_id=order.id,
            order_no=order.order_no,
            channel=channel,
            trade_no=payload.trade_no,
        )
        return True

    assert_transition(order.status, OrderStatus.PAID)

    if payment is None:
        payment = Payment(
            order_id=order.id,
            channel=channel,
            trade_no=payload.trade_no,
            amount=payload.amount,
            status=PaymentStatus.SUCCESS,
            paid_at=now,
        )
        db.add(payment)
    else:
        payment.trade_no = payload.trade_no
        payment.amount = payload.amount
        payment.status = PaymentStatus.SUCCESS
        payment.paid_at = now

    order.status = OrderStatus.PAID

    try:
        db.commit()
    except IntegrityError:
        # 并发重复回调:唯一约束(order_id, channel)拦截后,重载并完整核对幂等条件
        db.rollback()
        payment = db.scalars(
            select(Payment).where(Payment.order_id == order.id, Payment.channel == channel)
        ).first()
        if payment is not None and is_success_payment(payment.status):
            if payment.trade_no != payload.trade_no or payment.amount != payload.amount:
                raise PaymentVerifyError("并发重复支付回调的数据不一致")
            return True
        raise

    audit_log(
        "payment.succeeded",
        order_id=order.id,
        order_no=order.order_no,
        channel=channel,
        trade_no=payload.trade_no,
        amount=str(payload.amount),
    )
    return True
