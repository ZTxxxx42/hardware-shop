# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

「恒泰五金」在线商贸平台（`hardware-shop`）：面向五金工具与工业配件的前后端分离商贸系统，包含 Web 买家端（`shop-web`）、Web 管理端（`admin-web`）与微信小程序/H5 买家端（`mp-shop`，uni-app 一套代码编译 `mp-weixin` + `h5`）。

## 技术栈

- **后端**：FastAPI 0.170 + SQLAlchemy 2.1 + PostgreSQL 19 (`psycopg3`) + Alembic + Pydantic v2 + PyJWT + 原生 `bcrypt`（Python 3.15）
- **Web 前端**：Vue 3.5 + TypeScript 6.0 + Vite 8.4 + Element Plus 2.14 + Pinia 4.1 + Vue Router 5.7（`shop-web` / `admin-web`）
- **小程序前端**：uni-app（Vue 3.4 + Vite 5.2）+ Pinia 2.2 + TypeScript 6.0 + `subPackages` 分包
- **部署与 CI**：Docker Compose（`nginx:1.31-alpine` + `api` + `order-expirer` + `postgres:19`）+ GitHub Actions（`.github/workflows/ci.yml`，Python 3.15 / Node 26）

## 常用命令

### 后端（`backend/`）

推荐使用 `backend/.venv` 虚拟环境（Python 3.14 / 3.15）：

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate   Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt

# 启动本地开发服务
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# 数据库迁移（含 0003 pg_trgm 索引与 0004 约束/索引/对账表）
alembic upgrade head

# 开发环境填充演示种子数据（幂等；不覆盖已有用户密码）
ALLOW_DEMO_SEED=true python -m scripts.seed

# 运行单元测试与 HTTP 集成测试（SQLite 内存库）
pytest tests/ -v

# 导出最新 OpenAPI 3.1 Schema（CI 会校验无漂移）
python -m scripts.export_openapi ../docs/api/openapi.json
```

开发环境演示账号（仅 `ALLOW_DEMO_SEED=true` 首次写入）：`admin / admin123`（管理员）、`member / member123`（会员，等级 `wholesale`）。

### 前端（`frontend/`）

| 端 | 目录 | 常用命令 | 端口/路径 |
| --- | --- | --- | --- |
| Web 买家端 | `shop-web` | `npm run dev` / `npm run type-check` / `npm run build` | 5173 |
| Web 管理端 | `admin-web` | `npm run dev` / `npm run type-check` / `npm run build` | 5174（`/admin/` 子路径） |
| 小程序买家端 | `mp-shop` | `npm run dev:h5` / `npm run type-check` / `npm run build:h5` / `npm run build:mp-weixin` | H5 端口 5175 |

### 一键本地开发（非 Docker）

- Windows：`.\dev.ps1`（执行策略拦截时 `powershell -ExecutionPolicy Bypass -File .\dev.ps1`；加 `-WithMp` 同时启动小程序 H5）
- Linux / macOS / Git Bash：`./dev.sh`（加 `--with-mp` 同时启动小程序 H5）
- 自动校验 `backend/.env` 与本地 PostgreSQL 连通性、执行 `alembic upgrade head`、并行拉起后端 + 前端并在就绪后打印可点击访问横幅，同时在当前终端实时彩色流式输出后端 HTTP 状态码日志（`2xx` 绿 / `3xx` 青 / `4xx` 黄 / `5xx` 红）与错误栈；后端单独以 `DEBUG=true` 启动时也会打印本地链接横幅并开放 `GET /` 友好入口。

### 一键部署（Docker Compose）

- Windows：`.\up.ps1`（执行策略拦截时 `powershell -ExecutionPolicy Bypass -File .\up.ps1`）
- Linux / macOS / Git Bash：`./up.sh`
- 启动脚本在缺少 `.env` 时自动复制 `.env.example` 并生成 48 位随机 `SECRET_KEY`，并在 `DEBUG=false` 时校验 `SECRET_KEY` 非默认且长度 `>= 32`。
- `docker-compose.yml` 采用双网络隔离（`frontend` + `backend internal`）、`api` 与 `order-expirer` 共享本地镜像 `hardware-shop-api:local`、四容器健康检查、资源限额与 `json-file` 日志轮转。
- Nginx 配置拆分至 `deploy/nginx.conf` 与 `deploy/snippets/{security-headers,proxy-api,app-locations}.conf`，确保 HTTP/HTTPS 与每个 `location` 统一输出安全响应头（解决 Nginx `add_header` 继承覆盖问题）。

## 架构与核心规则

### 后端分层（`backend/app/`）

```text
api/        表现层：路由、鉴权（require_admin/require_member）、参数校验、分发，不写业务
services/   应用服务层：用例编排（下单、购物车、管理端 CRUD 与批量调价、支付回调）
domain/     领域层：纯规则，不依赖 ORM/HTTP —— 订单状态机、分级价格、库存扣减/回补、支付幂等
models/     SQLAlchemy 2.0 ORM（14 张表，含 payment_reconciliation 对账表，见 docs/database/schema.md）
schemas/    Pydantic v2 请求/响应模型（含长度/数值精度/枚举边界校验）
core/       config、db、deps、security（JWT + token_version + bcrypt）、logging（JSON 日志）、exceptions
```

关键业务与工程规则（详见 `docs/business/业务合同.md`）：

- **分级价格**：游客看零售价；会员按 `level_code`（`retail`/`wholesale`/`vip`）取 `product_price`，无则回退 `retail_price`；后台提供 `GET /api/admin/prices` 聚合查询与 `PUT /api/admin/prices/batch` 事务批量调价。
- **订单状态机与并发幂等**：待支付→已支付/已取消；已支付→已发货→已完成。下单先锁用户购物车行、再按 `product_id` 升序加行锁预占库存，并支持 `Idempotency-Key` 请求头防重；下架商品（`status != ON_SALE`）禁止加购与下单。
- **主动登出与令牌吊销**：`user.token_version` + `user.is_active` 校验；`POST /api/auth/logout` 及 `POST /api/member/account-deletion` 会递增 `token_version` 立即作废已有 JWT。
- **超时订单回收**：`scripts/expire_orders.py` 循环分批回收直至排空，由 `order-expirer` 容器每 5 分钟执行并写心跳文件供健康检查。
- **支付回调与对账**：`POST /api/payment/notify/{channel}` 按原始请求体与签名头验签（未配置商户证书前 `503` 安全失败关闭）；若已取消订单收到延迟支付成功回调，写入 `payment_reconciliation` 对账表并记录 `ERROR` 日志。
- **商品图片上传**：`POST /api/admin/uploads/image`（MIME 与魔数一致校验、上限 5MB、线程池落盘）存至 `uploads/`，由 Nginx `/uploads/` + `uploads_data` 卷托管（`backend/Dockerfile` 预建并 `chown app:app /app/uploads`）。
- **可观测性与探针**：结构化 JSON 日志 + `X-Request-ID` 链路追踪 + 全局 500 JSON 兜底；提供 `/livez`（存活）、`/readyz`（就绪）、`/healthz`（兼容就绪）与 Nginx `/nginx-health`。
- **微信兼容性**：提供 `PUT /api/cart/items/{item_id}` 与 `PUT /api/member/addresses/{address_id}` 别名以兼容微信小程序 `wx.request` 不支持 `PATCH` 的限制。

### 前端三端

- `shop-web`：游客浏览 + 会员购物车/下单/订单中心（含物流展示与 `Idempotency-Key` 防重）；Element Plus 按需引入并显式引入 `message`/`message-box` 样式；`VITE_API_BASE_URL` 使用空值合并 `??`。
- `admin-web`：商品/分类/价格/客户/订单/支付流水管理；`base='/admin/'`，401 统一由路由跳转 `/admin/login`；价格与金额计算使用整型分（cents）精确运算；商品图对接真实 `/api/admin/uploads/image`。
- `mp-shop`：uni-app 复用业务接口契约；非 Tab 页面拆入 `subPackages` 控制主包体积；`ProductArtwork.vue` 支持 `/uploads/` 与 `https://` 远程图片；未登录页使用 `components/LoginPrompt.vue` 显式引导。

### 文档（`docs/`）

根目录 `README.md` 是仓库门面，`docs/README.md` 是文档总纲与索引。子目录：`architecture`、`api`（含 `openapi.json`）、`database`、`business`、`frontend`、`testing`、`deployment`。**约定：项目代码变动后需同步更新对应文档与 `docs/api/openapi.json`。**

## 关键约定

- 前端 API 地址通过 `VITE_API_BASE_URL` 配置，本地开发默认 `http://127.0.0.1:8000`；Docker 同源部署默认 `/`。
- 品牌名统一为「恒泰五金」；logo 路径为 `frontend/shop-web/src/assets/brand/logo.svg`、`frontend/admin-web/src/assets/logo.svg`、`frontend/mp-shop/src/static/brand/logo.png`（小程序 `<image>` 不支持 SVG）。
- 端口：后端 8000、shop-web 5173、admin-web 5174、mp-shop H5 5175。
- 金额/价格以字符串 Decimal 传输，前后端严禁浮点直接运算。
- 微信 AppID/AppSecret、商户号/证书、JWT `SECRET_KEY` 等敏感配置严禁入库或硬编码，均通过 `.env` / 私有配置注入；根目录 `project.config.json` 仅保留 `touristappid` 占位与 `miniprogramRoot` 指向 `frontend/mp-shop/dist/build/mp-weixin`。
