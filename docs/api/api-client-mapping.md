# 五金商贸 MVP · API 各端调用对应关系与差异核对

> 本文件是 [api.md](api.md) 与 [openapi.json](openapi.json) 的补充，记录三端前端对后端端点的调用映射及差异核对结果。

## 1. 各端调用对应关系

### 1.1 买家端 Web（`frontend/shop-web`）

API 封装：`frontend/shop-web/src/api/{auth,cart,catalog,member,order,http}.ts`

| 前端 API 模块 | 方法 | 后端端点 | 备注 |
| --- | --- | --- | --- |
| authApi | login / register / me / logout | `POST /api/auth/login`、`POST /api/auth/register`、`GET /api/auth/me`、`POST /api/auth/logout` | 退出登录主动吊销令牌 |
| catalogApi | categories / products / product | `GET /api/catalog/categories`、`GET /api/catalog/products`、`GET /api/catalog/products/{id}` | 分类带前端 5 分钟内存缓存 |
| cartApi | summary / addItem / updateItem / removeItem | `GET /api/cart`、`POST /api/cart/items`、`PATCH /api/cart/items/{id}`、`DELETE /api/cart/items/{id}` | — |
| memberApi | profile / level / addresses CRUD | `GET/PATCH /api/member/profile`、`GET /api/member/level`、`GET/POST/PATCH/DELETE /api/member/addresses` | — |
| orderApi | list / detail / create / cancel / confirm | `GET/POST /api/orders`、`GET /api/orders/{id}`、`POST /api/orders/{id}/{cancel,confirm}` | `POST /api/orders` 携带 `Idempotency-Key` 请求头防重 |

### 1.2 买家端小程序（`frontend/mp-shop`）

API 封装：`frontend/mp-shop/src/api/{auth,cart,catalog,member,order,http}.ts`

- 复用与 `shop-web` 相同的会员接口体系，HTTP 客户端采用 `uni.request` 替代 `axios`。
- **微信小程序特有差异**：
  - 微信登录：`POST /api/auth/wechat/login`
  - 账号注销申请：`POST /api/member/account-deletion`
  - 兼容 `wx.request` 不支持 `PATCH`：购物车改数量使用 `PUT /api/cart/items/{item_id}`，编辑地址使用 `PUT /api/member/addresses/{address_id}`。
  - 下单同样支持 `Idempotency-Key` 防重，退出登录调用 `POST /api/auth/logout`。

### 1.3 管理端 Web（`frontend/admin-web`）

API 封装：`frontend/admin-web/src/api/admin.ts`（含登录与后台端点）。

| 前端 API 方法 | 后端端点 | 说明 |
| --- | --- | --- |
| adminApi.login / logout | `POST /api/auth/login`、`POST /api/auth/logout` | 登录后校验 `role=admin`；401 统一跳转 `/admin/login` |
| 商品 CRUD & 图片上传 | `GET/POST /api/admin/products`、`GET/PATCH /api/admin/products/{id}`、`POST /api/admin/uploads/image` | 对接真实后端图片上传接口 |
| 分级价格管理 | `GET /api/admin/prices`、`PUT /api/admin/prices/batch`、`PUT /api/admin/products/{id}/prices` | 分页聚合查询 + 单事务批量调价，消除 N+1 |
| 分类 CRUD | `GET/POST /api/admin/categories`、`PATCH/DELETE /api/admin/categories/{id}` | — |
| 客户管理 | `GET /api/admin/customers`、`PATCH /api/admin/customers/{id}` | 支持 `keyword`/`limit`/`offset` |
| 订单与发货 | `GET /api/admin/orders`、`PATCH /api/admin/orders/{id}/ship` | 支持 `status`/`limit`/`offset` 分页筛选 |
| 支付流水 | `GET /api/admin/payments` | 支持 `status`/`limit`/`offset` 与 `CLOSED` 状态 |

## 2. 接口契约核对状态

| # | 核对项 | 状态 | 说明 |
| --- | --- | --- | --- |
| 1 | `openapi.json` 与代码同步 | 已自动化校验 | GitHub Actions CI 每次推送自动比对 `export_openapi.py` 输出与 `docs/api/openapi.json` |
| 2 | 路径参数命名（`category_id` / `order_id`） | 已对齐 | `api.md` 与 `backend/app/api/admin.py` 已统一 |
| 3 | 微信小程序 `PUT` 兼容别名 | 已落地 | 购物车与地址修改路由同时暴露 `PATCH` 与 `PUT` |
| 4 | 管理端分级价批量读写 | 已落地 | 新增 `GET /api/admin/prices` 与 `PUT /api/admin/prices/batch` |
| 5 | 支付状态 `CLOSED` 与对账表 | 已落地 | 取消订单时 `PENDING` 流水转 `CLOSED`；迟到成功回调记录 `payment_reconciliation` |
| 6 | 三端 Token 存储键 | 独立隔离 | `shop-web`：`hengtai_access_token`；`admin-web`：`admin_access_token`；`mp-shop`：见 `utils/storage.ts` |
