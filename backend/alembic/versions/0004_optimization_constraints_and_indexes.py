"""生产优化：令牌版本、下单幂等键、购物车唯一约束、支付对账单、索引与 CHECK 约束

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-31

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. user: token_version / is_active
    op.add_column(
        "user",
        sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "user",
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )

    # 2. order: idempotency_key + 唯一/局部/组合索引
    op.add_column(
        "order",
        sa.Column("idempotency_key", sa.String(length=64), nullable=True),
    )
    op.create_index(
        "uq_order_user_idempotency_key",
        "order",
        ["user_id", "idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )
    op.create_index(
        "ix_order_pending_created",
        "order",
        ["created_at", "id"],
        postgresql_where=sa.text("status = 'PENDING_PAYMENT'"),
    )
    op.create_index(
        "ix_order_user_id_desc",
        "order",
        ["user_id", "id"],
    )

    # 3. cart_item: 合并历史重复行后建立唯一约束与数量正整数约束
    op.execute(
        """
        WITH ranked AS (
            SELECT id,
                   user_id,
                   product_id,
                   SUM(quantity) OVER (PARTITION BY user_id, product_id) AS total_qty,
                   ROW_NUMBER() OVER (PARTITION BY user_id, product_id ORDER BY id) AS rn
            FROM cart_item
        )
        UPDATE cart_item
        SET quantity = ranked.total_qty
        FROM ranked
        WHERE cart_item.id = ranked.id AND ranked.rn = 1 AND cart_item.quantity <> ranked.total_qty
        """
    )
    op.execute(
        """
        DELETE FROM cart_item
        WHERE id IN (
            SELECT id FROM (
                SELECT id, ROW_NUMBER() OVER (PARTITION BY user_id, product_id ORDER BY id) AS rn
                FROM cart_item
            ) dup
            WHERE dup.rn > 1
        )
        """
    )
    op.create_unique_constraint(
        "uq_cart_user_product", "cart_item", ["user_id", "product_id"]
    )
    op.create_check_constraint(
        "cart_item_quantity_positive", "cart_item", "quantity > 0"
    )

    # 4. product & product_price: 组合索引与 CHECK 约束
    op.create_index(
        "ix_product_status_category_id",
        "product",
        ["status", "category_id", "id"],
    )
    op.create_check_constraint(
        "product_stock_non_negative", "product", "stock >= 0"
    )
    op.create_check_constraint(
        "product_retail_price_non_negative", "product", "retail_price >= 0"
    )
    op.create_check_constraint(
        "product_price_non_negative", "product_price", "price >= 0"
    )

    # 5. payment: (channel, trade_no) 非空局部唯一索引
    op.create_index(
        "uq_payment_channel_trade_no",
        "payment",
        ["channel", "trade_no"],
        unique=True,
        postgresql_where=sa.text("trade_no IS NOT NULL"),
    )

    # 6. payment_reconciliation: 异常支付对账表
    op.create_table(
        "payment_reconciliation",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column(
            "order_id",
            sa.BigInteger(),
            sa.ForeignKey("order.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("trade_no", sa.String(length=64), nullable=False),
        sa.Column("amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("order_status_at_notify", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.String(length=255), nullable=False),
        sa.Column("raw_payload", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "order_id",
            "channel",
            "trade_no",
            name="uq_payment_reconciliation_order_channel_trade",
        ),
    )
    op.create_index(
        "ix_payment_reconciliation_order_id", "payment_reconciliation", ["order_id"]
    )
    op.create_index(
        "ix_payment_reconciliation_trade_no", "payment_reconciliation", ["trade_no"]
    )


def downgrade() -> None:
    op.drop_index("ix_payment_reconciliation_trade_no", table_name="payment_reconciliation")
    op.drop_index("ix_payment_reconciliation_order_id", table_name="payment_reconciliation")
    op.drop_table("payment_reconciliation")

    op.drop_index("uq_payment_channel_trade_no", table_name="payment")

    op.drop_constraint("product_price_non_negative", "product_price", type_="check")
    op.drop_constraint("product_retail_price_non_negative", "product", type_="check")
    op.drop_constraint("product_stock_non_negative", "product", type_="check")
    op.drop_index("ix_product_status_category_id", table_name="product")

    op.drop_constraint("cart_item_quantity_positive", "cart_item", type_="check")
    op.drop_constraint("uq_cart_user_product", "cart_item", type_="unique")

    op.drop_index("ix_order_user_id_desc", table_name="order")
    op.drop_index("ix_order_pending_created", table_name="order")
    op.drop_index("uq_order_user_idempotency_key", table_name="order")
    op.drop_column("order", "idempotency_key")

    op.drop_column("user", "is_active")
    op.drop_column("user", "token_version")
