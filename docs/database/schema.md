# 五金商贸网站 · 数据模型说明（PostgreSQL 19）

> 版本 v1.1 ｜ 2026-12-31 ｜ 实现：`backend/app/models/`（SQLAlchemy 2.0）+ Alembic 迁移 `0001`–`0004`

## 1. 统一约定

| 项 | 约定 | 说明 |
| --- | --- | --- |
| 数据库 | PostgreSQL 19 | 驱动 `psycopg3`（`postgresql+psycopg://`），Docker 卷挂载 `/var/lib/postgresql`（`postgres_v19_data`） |
| 迁移清单 | `0001`–`0004` | `0001` 初始 13 表；`0002` 微信/注销/物流；`0003` `pg_trgm` GIN 搜索索引；`0004` 安全/幂等/约束/复合索引/对账表 |
| 主键 | `BIGINT GENERATED ALWAYS AS IDENTITY` | SQLite 测试环境通过 `Integer` variant 自动兼容 |
| 时间 | `DateTime(timezone=True)`（`timestamptz`） | `server_default=now()` |
| 金额 | `Numeric(10, 2)` | 精确十进制，杜绝浮点误差 |
| 枚举 | `VARCHAR` | 领域层状态机校验 + 数据库 `CHECK` 数值防线 |

枚举取值约定：

| 字段 | 取值 |
| --- | --- |
| `user.role` | `member` / `admin` |
| `user.deletion_status` | `NONE` / `PENDING` |
| `customer_level.code` | `retail` / `wholesale` / `vip` |
| `product.status` | `ON_SALE` / `OFF_SALE` |
| `order.status` | `PENDING_PAYMENT` / `PAID` / `SHIPPED` / `COMPLETED` / `CANCELLED` |
| `payment.channel` | `wechat` / `alipay` |
| `payment.status` | `PENDING` / `SUCCESS` / `FAILED` / `CLOSED` |

## 2. 表清单（14 张）

| # | 表 | 模型类 | 主键 | 说明 |
| --- | --- | --- | --- | --- |
| 1 | `user` | `User` | `id` 自增 | 用户（买家/管理员，含 `token_version` / `is_active`） |
| 2 | `customer_level` | `CustomerLevel` | `code` 自然主键 | 客户等级字典（`retail` / `wholesale` / `vip`） |
| 3 | `member_profile` | `MemberProfile` | `user_id` 共享主键 | 会员资料（1:1 `user`） |
| 4 | `category` | `Category` | `id` 自增 | 多级分类（自引用） |
| 5 | `product` | `Product` | `id` 自增 | 商品 SPU（含 `pg_trgm` 检索索引与 `CHECK` 约束） |
| 6 | `product_image` | `ProductImage` | `id` 自增 | 商品多图 |
| 7 | `product_spec` | `ProductSpec` | `id` 自增 | 规格属性文本 |
| 8 | `product_price` | `ProductPrice` | `id` 自增 | 分级价格（商品 × 等级） |
| 9 | `cart_item` | `CartItem` | `id` 自增 | 购物车项（唯一 `(user_id, product_id)`） |
| 10 | `address` | `Address` | `id` 自增 | 收货地址 |
| 11 | `order` | `Order` | `id` 自增 | 订单主表（含地址快照、物流与 `idempotency_key`） |
| 12 | `order_item` | `OrderItem` | `id` 自增 | 订单项（价格/名称快照） |
| 13 | `payment` | `Payment` | `id` 自增 | 支付流水 |
| 14 | `payment_reconciliation` | `PaymentReconciliation` | `id` 自增 | 支付异常回调对账记录（如已取消订单收到延迟成功回调） |

## 3. 核心表结构变更与字段定义

### 3.1 `user`

| 字段 | 类型 | 约束/默认 | 说明 |
| --- | --- | --- | --- |
| id | BIGINT | PK, IDENTITY(ALWAYS) | |
| username | VARCHAR(64) | NOT NULL, UNIQUE | 登录名 |
| password_hash | VARCHAR(255) | NOT NULL | 原生 `bcrypt` 哈希 |
| role | VARCHAR(16) | NOT NULL, DEFAULT `'member'` | `member` / `admin` |
| phone | VARCHAR(20) | NULL | 手机号 |
| openid | VARCHAR(64) | NULL, UNIQUE | 微信小程序 openid |
| unionid | VARCHAR(64) | NULL, INDEX | 微信开放平台 unionid |
| token_version | INTEGER | NOT NULL, DEFAULT `0` | JWT 版本号，登出/注销递增实现主动吊销（`0004`） |
| is_active | BOOLEAN | NOT NULL, DEFAULT `true` | 账号启用标志（`0004`） |
| deletion_status | VARCHAR(16) | NOT NULL, DEFAULT `'NONE'` | 注销状态：`NONE` / `PENDING` |
| deletion_requested_at | TIMESTAMPTZ | NULL | 注销申请时间 |
| created_at / updated_at | TIMESTAMPTZ | NOT NULL, DEFAULT `now()` | 时间戳 |

### 3.2 `customer_level` / `member_profile` / `category`

- `customer_level`：`code`(PK), `name`, `sort`。
- `member_profile`：`user_id`(PK, FK→`user.id` CASCADE), `level_code`(FK→`customer_level.code` RESTRICT), `real_name`, `created_at`, `updated_at`。
- `category`：`id`(PK), `parent_id`(FK→`category.id` SET NULL), `name`, `sort`, `created_at`, `updated_at`。

### 3.3 `product` / `product_image` / `product_spec` / `product_price`

- `product`：`id`(PK), `category_id`(FK→`category.id` RESTRICT), `name`, `model`, `description`, `retail_price`(`NUMERIC(10,2)`), `stock`(`INTEGER`), `status`(`ON_SALE`/`OFF_SALE`), `main_image`, `created_at`, `updated_at`。
  - `CHECK` 约束（`0004`）：`stock >= 0`、`retail_price >= 0`。
  - 检索与列表索引：`ix_product_category_id`、`ix_product_status_category_id(status, category_id, id)`（`0004`）、`ix_product_name_trgm` & `ix_product_model_trgm`（`0003` PostgreSQL `pg_trgm` GIN 索引）。
- `product_image`：`id`(PK), `product_id`(FK CASCADE), `url`, `sort`, `created_at`。
- `product_spec`：`id`(PK), `product_id`(FK CASCADE), `spec_name`, `spec_value`, `created_at`。
- `product_price`：`id`(PK), `product_id`(FK CASCADE), `level_code`(FK RESTRICT), `price`(`NUMERIC(10,2)`), `created_at`, `updated_at`。
  - 唯一约束：`uq_product_price_product_level(product_id, level_code)`；`CHECK` 约束（`0004`）：`price >= 0`。

### 3.4 `cart_item` / `address`

- `cart_item`：`id`(PK), `user_id`(FK CASCADE), `product_id`(FK CASCADE), `quantity`(`INTEGER`), `created_at`, `updated_at`。
  - 唯一约束（`0004`）：`uq_cart_user_product(user_id, product_id)`，防止并发加购产生重复行。
  - `CHECK` 约束（`0004`）：`quantity > 0`。
- `address`：`id`(PK), `user_id`(FK CASCADE), `receiver`, `phone`, `region`, `detail`, `created_at`, `updated_at`。

### 3.5 `order` / `order_item`

- `order`（PostgreSQL 引号表 `"order"`）：`id`(PK), `order_no`(UNIQUE), `user_id`(FK RESTRICT), `status`, `product_amount`, `freight_amount`, `total_amount`, `receiver_name`, `receiver_phone`, `receiver_region`, `receiver_detail`, `remark`, `carrier`, `tracking_no`, `shipped_at`, `idempotency_key`(`VARCHAR(64)`, NULL, `0004`), `created_at`, `updated_at`。
  - 约束与索引：`uq_order_order_no(order_no)`、`(user_id, idempotency_key)` 幂等唯一约束/索引（`0004`）、`ix_order_user_id_desc(user_id, id)`（`0004`）、部分索引 `ix_order_pending_created(created_at, id) WHERE status = 'PENDING_PAYMENT'`（加速 `order-expirer` 超时扫表，`0004`）。
- `order_item`：`id`(PK), `order_id`(FK CASCADE), `product_id`(FK SET NULL), `product_name`, `price`, `quantity`, `subtotal`, `created_at`。

### 3.6 `payment` / `payment_reconciliation`

- `payment`：`id`(PK), `order_id`(FK CASCADE), `channel`(`wechat`/`alipay`), `trade_no`, `amount`, `status`(`PENDING`/`SUCCESS`/`FAILED`/`CLOSED`), `paid_at`, `created_at`。
  - 约束与索引：`uq_payment_order_channel(order_id, channel)`、`ix_payment_status(status)`、部分唯一索引 `uq_payment_channel_trade_no(channel, trade_no) WHERE trade_no IS NOT NULL`（防止同渠道外部流水号重复入账，`0004`）。
- `payment_reconciliation`（`0004` 新增）：

| 字段 | 类型 | 约束/默认 | 说明 |
| --- | --- | --- | --- |
| id | BIGINT | PK, IDENTITY(ALWAYS) | |
| order_id | BIGINT | NOT NULL, FK→`order.id` | 关联订单 |
| channel | VARCHAR(16) | NOT NULL | 支付渠道 |
| trade_no | VARCHAR(64) | NOT NULL | 第三方流水号 |
| amount | NUMERIC(10,2) | NOT NULL | 回调支付金额 |
| order_status_at_notify | VARCHAR(32) | NOT NULL | 收到回调时的订单状态（如 `CANCELLED`） |
| reason | VARCHAR(255) | NOT NULL | 异常原因分类 |
| raw_payload | TEXT | NULL | 回调原始载荷，供人工核对与退款对账 |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT `now()` | 记录时间 |

## 4. 关键索引与约束汇总

| 名称 | 表 / 列 | 类型 | 迁移 | 目的 |
| --- | --- | --- | --- | --- |
| `uq_user_username` / `uq_user_openid` | `user(username)` / `user(openid)` | UNIQUE | `0001`/`0002` | 登录与微信绑定唯一 |
| `ix_product_name_trgm` / `ix_product_model_trgm` | `product(name)` / `product(model)` | GIN (`pg_trgm`) | `0003` | 加速 `ILIKE` 模糊搜索 |
| `ix_product_status_category_id` | `product(status, category_id, id)` | 复合索引 | `0004` | 在售商品分类分页热点 |
| `uq_cart_user_product` | `cart_item(user_id, product_id)` | UNIQUE | `0004` | 防止并发加购重复行 |
| `ix_order_pending_created` | `order(created_at, id) WHERE status='PENDING_PAYMENT'` | 部分索引 | `0004` | 超时关单定时扫表 |
| `ix_order_user_id_desc` | `order(user_id, id)` | 复合索引 | `0004` | 会员订单列表倒序分页 |
| `uq_payment_order_channel` | `payment(order_id, channel)` | UNIQUE | `0001` | 支付幂等唯一键 |
| `uq_payment_channel_trade_no` | `payment(channel, trade_no) WHERE trade_no IS NOT NULL` | 部分 UNIQUE | `0004` | 防止第三方交易号重放 |
| `ck_*` | `product`/`product_price`/`cart_item` | CHECK | `0004` | 库存非负、价格非负、数量正整数 |
