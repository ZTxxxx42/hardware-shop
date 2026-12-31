# 五金商贸 MVP · API 接口说明

> 版本 v1.1 ｜ 权威契约以 `docs/api/openapi.json`（由 `backend/scripts/export_openapi.py` 自动导出）为准，本文为结构化接口说明。

## 0. 约定

- Base URL：`/api`（探针端点 `/livez`、`/readyz`、`/healthz` 挂在根路径）
- 请求/响应体：`application/json; charset=utf-8`（图片上传为 `multipart/form-data`）
- 链路追踪：支持透传或自动生成 `X-Request-ID` 响应头，所有未捕获 500 异常统一返回 JSON（含 `request_id`）
- 时间格式：ISO 8601；金额：字符串形式的十进制数（Decimal，保留两位小数），单位为元
- 鉴权：`Authorization: Bearer <JWT>`
- 业务错误响应结构：

```json
{"code": "错误码", "message": "人类可读信息", "detail": "可选，校验错误明细"}
```

### 0.1 通用错误码

| code | HTTP | 说明 |
| --- | --- | --- |
| VALIDATION_ERROR | 422 | 参数校验失败 |
| NOT_FOUND | 404 | 资源不存在 |
| BUSINESS_ERROR | 400/409 | 通用业务错误或唯一约束/引用冲突 |
| INSUFFICIENT_STOCK | 400 | 库存不足 |
| INVALID_STATE_TRANSITION | 400 | 非法订单状态流转 |
| PAYMENT_VERIFY_FAILED | 400/503 | 支付回调验签失败；真实验签未实现时以 503 安全失败关闭 |
| WECHAT_AUTH_FAILED | 401 | 微信登录凭证无效或已过期 |
| WECHAT_SERVICE_UNAVAILABLE | 503 | 微信登录未配置或微信服务不可用 |

HTTP 401 表示未登录/凭证无效/令牌已吊销，HTTP 403 表示角色无权限（会员接口需 `role=member`，管理接口需 `role=admin`）。

## 1. 鉴权方式与探针

JWT 无状态认证 + 服务端 `token_version` 校验，payload 携带：

```json
{"sub": "<user_id>", "role": "member|admin", "level_code": "retail|wholesale|vip", "tv": 0, "iat": 0, "exp": 0}
```

- 游客：无 JWT，可浏览商品/分类，**仅见零售价**。
- 会员：`role=member`，须满足 `is_active=true`、`deletion_status!="PENDING"` 且 `tv == user.token_version`。
- 管理员：`role=admin`，后台管理接口；前台以零售身份看价。
- 支付回调 `/api/payment/notify/{channel}` **不设登录鉴权，仅验签**。

### 1.1 健康检查探针（根路径，无鉴权）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/livez` | 进程存活探针（不查询数据库），返回 `200` |
| GET | `/readyz` | 就绪探针（执行 `SELECT 1` 校验数据库连通性），异常返回 `503` |
| GET | `/healthz` | 兼容就绪探针（同 `/readyz`，供既有 Docker 健康检查复用） |

## 2. 模块与端点

### 2.1 认证 `/auth`

| 方法 | 路径 | 鉴权 | 请求 | 响应 | 说明 |
| --- | --- | --- | --- | --- | --- |
| POST | `/auth/register` | 无 | `{username, password, phone?}` | `TokenResponse` | 注册即会员（`role=member`）；校验密码 UTF-8 长度 `<=72` 字节 |
| POST | `/auth/login` | 无 | `{username, password}` | `TokenResponse` | 登录返回 JWT（禁用或注销申请中账号拒绝登录） |
| POST | `/auth/wechat/login` | 无 | `{code}` | `TokenResponse` | 微信小程序登录，未配置 AppID/AppSecret 时 503 安全失败 |
| POST | `/auth/logout` | 登录 | — | `{"detail": "已退出登录"}` | 递增 `user.token_version`，立即作废当前用户全部已签发 JWT |
| GET | `/auth/me` | 登录 | — | `UserBrief` | 当前用户信息 |

`TokenResponse`：`{access_token, token_type, expires_in, user: UserBrief}`
`UserBrief`：`{id, username, role, phone?, level_code?}`

### 2.2 商品目录 `/catalog`（游客可访问，价格按登录态动态返回）

| 方法 | 路径 | 鉴权 | 请求 | 响应 | 说明 |
| --- | --- | --- | --- | --- | --- |
| GET | `/catalog/categories` | 无 | — | `list[CategoryOut]` | 分类树（带 `Cache-Control: public, max-age=300`） |
| GET | `/catalog/products` | 可选 | query：`category_id?`, `keyword?`, `page`, `page_size` | `PageResult[ProductBrief]` | 商品列表（仅在售），支持 `name`/`model` 模糊检索（`pg_trgm`） |
| GET | `/catalog/products/{product_id}` | 可选 | — | `ProductDetail` | 详情；分级价格仅管理员可见 |

### 2.3 购物车 `/cart`（会员）

| 方法 | 路径 | 鉴权 | 请求 | 响应 | 说明 |
| --- | --- | --- | --- | --- | --- |
| GET | `/cart` | member | — | `CartSummary` | 批量查询商品与等级价，实时计价不落库 |
| POST | `/cart/items` | member | `{product_id, quantity}` | `CartSummary` | 加购（拒绝下架商品，`uq_cart_user_product` 防并发重复行） |
| PATCH / PUT | `/cart/items/{item_id}` | member | `{quantity}` | `CartSummary` | 修改数量（`PUT` 别名用于兼容微信小程序 `wx.request`） |
| DELETE | `/cart/items/{item_id}` | member | — | `CartSummary` | 删除项 |

### 2.4 订单 `/orders`（会员）

| 方法 | 路径 | 鉴权 | 请求 | 响应 | 状态流转 / 说明 |
| --- | --- | --- | --- | --- | --- |
| POST | `/orders` | member | body：`{address_id, channel?, remark?}`；可选 Header：`Idempotency-Key` | `OrderDetail` | 创建 → `PENDING_PAYMENT`；锁购物车行 + 升序锁商品预占库存；支持幂等防重 |
| GET | `/orders` | member | query：`limit`(默认 50, 最大 200), `offset`(默认 0) | `list[OrderBrief]` | 订单中心列表（按 ID 倒序分页） |
| GET | `/orders/{order_id}` | member | — | `OrderDetail` | 订单详情 |
| POST | `/orders/{order_id}/cancel` | member | — | `OrderDetail` | `PENDING_PAYMENT` → `CANCELLED`，回补库存并将 `PENDING` 支付单置为 `CLOSED` |
| POST | `/orders/{order_id}/confirm` | member | — | `OrderDetail` | `SHIPPED` → `COMPLETED`（行锁保护确认收货） |

### 2.5 会员资料/地址 `/member`（会员）

| 方法 | 路径 | 鉴权 | 请求 | 响应 | 说明 |
| --- | --- | --- | --- | --- | --- |
| POST | `/member/account-deletion` | member | — | `AccountDeletionOut` | 置 `deletion_status=PENDING` 并递增 `token_version` 立即吊销 JWT，202 |
| GET | `/member/profile` | member | — | `ProfileOut` | 会员资料 |
| PATCH | `/member/profile` | member | `{phone?, real_name?}` | `ProfileOut` | 更新资料 |
| GET | `/member/level` | member | — | `LevelOut \| null` | 客户等级 |
| GET | `/member/addresses` | member | — | `list[AddressOut]` | 收货地址列表 |
| POST | `/member/addresses` | member | `{receiver, phone, region, detail}` | `AddressOut` | 新增地址 |
| PATCH / PUT | `/member/addresses/{address_id}` | member | `{receiver, phone, region, detail}` | `AddressOut` | 修改地址（`PUT` 别名兼容微信小程序） |
| DELETE | `/member/addresses/{address_id}` | member | — | 204 | 删除地址 |

### 2.6 管理 `/admin`（admin）

| 方法 | 路径 | 鉴权 | 请求 | 响应 | 说明 |
| --- | --- | --- | --- | --- | --- |
| GET | `/admin/categories` | admin | — | `list[CategoryOut]` | 分类列表 |
| POST | `/admin/categories` | admin | `{name, parent_id?, sort?}` | `CategoryOut` | 创建分类（校验 `parent_id` 存在） |
| PATCH | `/admin/categories/{category_id}` | admin | 部分字段 | `CategoryOut` | 更新分类（支持 `parent_id=null` 与环路检测） |
| DELETE | `/admin/categories/{category_id}` | admin | — | 204 | 删除分类（有关联商品时返回业务错误） |
| GET | `/admin/products` | admin | `page`, `page_size` | `PageResult[ProductBrief]` | 商品分页列表 |
| POST | `/admin/products` | admin | `ProductCreate` | `ProductBrief` | 创建商品（校验 `category_id` 与 `main_image` URL/slug） |
| GET | `/admin/products/{product_id}` | admin | — | `ProductBrief` | 商品详情 |
| PATCH | `/admin/products/{product_id}` | admin | `ProductUpdate` | `ProductBrief` | 更新商品（库存变更行锁保护） |
| PUT | `/admin/products/{product_id}/prices` | admin | `{prices: [{level_code, price}]}` | `list[ProductPriceItem]` | 单商品分级价维护 |
| GET | `/admin/prices` | admin | `category_id?`, `keyword?`, `page`, `page_size`(最大 200) | `{items, total}` | 分页聚合返回商品及其全部等级价格（消除后台 N+1） |
| PUT | `/admin/prices/batch` | admin | `{items: [{product_id, prices: [{level_code, price}]}]}`(1..200) | `{updated_count}` | 单事务批量更新多商品分级价 |
| POST | `/admin/uploads/image` | admin | `multipart/form-data` (`file`) | `{filename, url}` | 上传商品图片（PNG/JPEG/WebP，MIME 与魔数一致校验，上限 5MB） |
| GET | `/admin/customers` | admin | `keyword?`, `limit`(默认 50, 最大 200), `offset`(默认 0) | `list[ProfileOut]` | 会员列表分页与模糊查询 |
| PATCH | `/admin/customers/{user_id}` | admin | `{level_code}` | `ProfileOut` | 指定客户等级（`retail`/`wholesale`/`vip`） |
| GET | `/admin/orders` | admin | `status?`, `limit`(默认 100, 最大 500), `offset`(默认 0) | `list[OrderBrief]` | 订单列表筛选与分页 |
| PATCH | `/admin/orders/{order_id}/ship` | admin | `{carrier, tracking_no}` | `OrderDetail` | `PAID` → `SHIPPED`，写入物流与发货时间 |
| GET | `/admin/payments` | admin | `status?`, `limit`(默认 100, 最大 500), `offset`(默认 0) | `list[PaymentOut]` | 支付流水筛选与分页（状态含 `PENDING`/`SUCCESS`/`FAILED`/`CLOSED`） |

### 2.7 支付回调 `/payment`（仅验签，不鉴权）

| 方法 | 路径 | 鉴权 | 请求 | 响应 | 说明 |
| --- | --- | --- | --- | --- | --- |
| POST | `/payment/notify/{channel}` | 无 | 原始请求体 + 签名请求头（解析 `PaymentNotifyPayload`） | `{code, message}` | `channel ∈ {wechat, alipay}` |

> 验签函数按 `(channel, raw_body, headers)` 设计，便于无缝接入微信支付 v3 与支付宝 RSA2 验签；未配置真实商户证书前保持 **503 安全失败关闭**。系统同时校验跨渠道重复成功支付，并对「订单已取消后迟到的成功回调」写入 `payment_reconciliation` 异常对账表并输出 `ERROR` 结构化日志，避免静默丢单。

## 3. 订单与支付状态流转

| 动作 | 当前状态 | 目标状态 | 端点 / 触发器 |
| --- | --- | --- | --- |
| 下单 | — | `PENDING_PAYMENT` | `POST /orders`（预占扣减库存） |
| 支付成功回调 | `PENDING_PAYMENT` | `PAID` | `POST /payment/notify/{channel}`（不二次扣减库存） |
| 买家取消 / 超时回收 | `PENDING_PAYMENT` | `CANCELLED` | `POST /orders/{order_id}/cancel` 或 `expire_orders.py`（回补库存，支付单转 `CLOSED`） |
| 商家发货 | `PAID` | `SHIPPED` | `PATCH /admin/orders/{order_id}/ship` |
| 确认收货 | `SHIPPED` | `COMPLETED` | `POST /orders/{order_id}/confirm` |
