# Changelog

本文件记录恒泰五金在线商贸平台（`hardware-shop`）的主要版本变更。

## [1.2.0] - 2027-01-01

全栈依赖与基础镜像跨主版本升级及本地开发体验增强：

- **chore(infra/backend)**：
  - 基础镜像与数据库升级：`postgres:16` → `postgres:19`（`19.0-2.pgdg13+1`，卷挂载迁移至 `/var/lib/postgresql` 并使用独立卷 `postgres_v19_data`）、`python:3.13-slim` → `python:3.15-slim`、`node:20-alpine` → `node:26-alpine`（Active LTS）、`nginx:1.27-alpine` → `nginx:1.31-alpine`。
  - 后端依赖升级至最新稳定版：`fastapi 0.170.9`、`SQLAlchemy 2.1.10`、`starlette 1.11.2`、`pytest 9.2.0`、`alembic 1.20+`、`uvicorn 0.58+`、`psycopg 3.3+`、`pydantic 2.14+`、`PyJWT 2.15+`、`bcrypt 5.1+`，同步更新 `docs/api/openapi.json` 与 CI 工作流（Python 3.15 / Node 26）。
- **chore(frontend)**：
  - `shop-web` / `admin-web`：`vue 3.5.48`、`vue-router 5.7.7`、`pinia 4.1.1`、`element-plus 2.14.10`、`axios 1.23.0`、`vite 8.4.6`、`@vitejs/plugin-vue 6.1.2`、`typescript 6.0.3`、`vue-tsc 3.4.5`（TS 7.1 因 `vue-tsc` 兼容性暂留 6.0.3；Vite 8 将 `esbuild.drop` 迁移为 `build.rolldownOptions.output.minify`）。
  - `mp-shop`：升级 `@dcloudio/uni-*` 至 `3.0.0-alpha-5040220261229001`、`sass 2.3.0`、`typescript 6.0.3`、`vue-tsc 3.4.5`（按 uni-app peer 约束保留 `vue 3.4.21` / `vite 5.2.8` / `pinia 2.2.4`）。
- **feat(dev)**：`dev.ps1` 与 `dev.sh` 新增实时彩色 HTTP 状态码日志流（尾随 `.dev-logs/api.{out,err}.log`，`2xx` 绿 / `3xx` 青 / `4xx` 黄 / `5xx` 红，过滤常规 `INFO:` 噪声并高亮输出警告与异常栈），保留 `.dev-logs/` 与 `Ctrl+C` 一键清理。

## [1.1.0] - 2026-12-31

全栈工程加固、架构安全优化、前端三端修复与生产部署升级：

- **ops(deploy/docker/nginx)**：
  - 修复 `backend/Dockerfile` 非 root 用户 `/app/uploads` 挂载卷权限问题（`USER app` 前预建并 `chown app:app`）。
  - 拆分 `deploy/snippets/{security-headers,proxy-api,app-locations}.conf`，彻底修复 Nginx `add_header` 继承覆盖导致 SPA/管理端 HTML 丢失安全响应头的问题，同时让 HTTP 与 HTTPS 模板 100% 同步（含 `server_tokens off`、CSP、`X-Frame-Options: DENY`、现代 TLS 1.2/1.3 密码套件、`/api/orders/` 尾部斜杠限流覆盖与 `/nginx-health` 探针）。
  - 全面加固 `deploy/backup-db.sh`：改用 `bash` + `set -euo pipefail`、自动定位仓库根目录并读取 `.env`、临时文件写入 + `gzip -t` 与非空校验后原子替换再清理旧备份，并设置 Git 可执行权限（`100755`）。
  - 加固 `docker-compose.yml`：`frontend` / `backend (internal)` 双网络隔离、`api` 与 `order-expirer` 共享本地镜像 `hardware-shop-api:local`、四容器健康检查与资源限额、`json-file` 日志轮转、`order-expirer` 优雅响应 `SIGTERM` 与心跳健康检查、补全 `UVICORN_WORKERS` / `ALLOW_DEMO_SEED` 等环境变量透传；`deploy/nginx-entrypoint.sh` 默认隐藏演示账号（`SHOW_DEMO_CREDENTIALS=true` 按需开启）。
  - 增强根目录一键启动脚本 `up.ps1` / `up.sh`：缺失 `.env` 时自动生成 48 位随机 `SECRET_KEY`，`DEBUG=false` 提前校验强密钥，等待超时返回非零退出码且不再误报成功横幅。
  - 新增 GitHub Actions CI 工作流（`.github/workflows/ci.yml`）：覆盖后端 `pytest` + OpenAPI 漂移校验、三端前端 `type-check` 与构建、以及 Docker 双镜像构建验证。
  - 新增 MIT `LICENSE`；将 `shots/` 界面预览图由 `3.47 MB` PNG 压缩为 `262 KB` WebP（`-92.5%`）并嵌入 `README.md`；清理 `project.config.json` 占位配置与 `.gitignore`/`.dockerignore` 规则。
- **feat/security(backend)**：
  - 新增 Alembic 迁移 `0004_optimization_constraints_and_indexes.py`：`user.token_version` / `user.is_active`、`order.idempotency_key`、`cart_item(user_id, product_id)` 唯一约束、`payment_reconciliation` 支付异常对账表、复合/部分索引及 `CHECK` 约束。
  - 新增 `POST /api/auth/logout` 令牌主动吊销、`PUT /api/cart/items/{item_id}` 与 `PUT /api/member/addresses/{address_id}` 微信小程序兼容别名、`GET /api/admin/prices` 与 `PUT /api/admin/prices/batch` 批量调价接口、`GET /livez` 与 `GET /readyz` 探针、`POST /api/orders` 可选 `Idempotency-Key` 幂等防重，以及 `GET /api/orders` / `GET /api/admin/customers` 分页参数。
  - 加固并发与安全：拦截下架商品加购/下单、购物车行锁防并发重复下单、校验 `>72` 字节密码避免 `bcrypt` 500、禁止 `scripts/seed.py` 覆盖既有用户密码、支付验签重构为原始请求体+请求头并支持取消后迟到支付回调落入对账表、修复上传阻塞 I/O 与 MIME/魔数一致性校验。
  - 引入结构化 JSON 日志、`X-Request-ID` 链路追踪、全局 500 JSON 兜底、`engine.dispose()` 优雅关闭与 `expire_orders.py` 多批次排空循环；补齐 HTTP 集成测试并同步最新 `docs/api/openapi.json`。
- **fix/perf(frontend)**：
  - `admin-web`：修复 401 错跳 `/login`（改跳 `/admin/login`）、接入真实图片上传、批量调价改用新聚合/批量接口消除 N+1、金额改用整型分精确运算、修复订单/商品分页与空状态保护、移除默认明文密码预填与冗余 mock/SVG 文件。
  - `shop-web`：补齐 Element Plus `message`/`message-box` 样式引入、修复支付状态映射与物流信息展示、下单支持 `Idempotency-Key` 防重、修复并发改数量与库存校验、清理冗余 SVG。
  - `mp-shop`：购物车与地址更新切换 `PUT` 适配微信 `wx.request`、修复登录回跳 URL 解码与 `onShow` 重检、拆出 `subPackages` 分包并清理 183 KB+ 无用静态素材、`ProductArtwork` 支持远程与 `/uploads/` 图片。

## [1.0.1] - 2026-12-30

全栈精工视觉升级、棚拍素材替换与启动体验优化：

- **style(assets)**：全新生成并替换三端共 10 组工业精工棚拍与场景视觉素材；Web 端统一采用轻量 WebP，小程序端采用量化压缩 PNG。
- **style(shop-web/admin-web/mp-shop)**：升级全局视觉设计系统为「精工钢蓝 `#0B1B2E` × 精密钴蓝 `#155EEF` × 锻造琥珀 `#D96B16`」，重塑买家端首页、商品卡片与管理端视觉层级。
- **perf(frontend/backend)**：前端分类接口新增 5 分钟缓存与并发去重；后端商品详情、订单与批量调价引入 `selectinload` 与批量查询；`deploy/nginx.conf` 补充 `gzip_vary`/`open_file_cache`。
- **feat/fix(deploy)**：新增 `up.ps1`/`up.sh` 与 nginx 启动横幅；修复 `admin-web` Docker 构建 `TS2591` 与 Windows 下 CRLF 导致容器启动失败问题。

## [1.0.0] - 2026-12-29

首个正式发布版本：整合 MVP 三端实现（Web 买家端 / Web 管理端 / 微信小程序）、Docker Compose 一键部署、架构安全优化与 Issues #44–#50 全部改动，并精简清理开发过程文档。

## [0.1.2] - 2026-12-29

全面落实架构待办与测试验证（关闭 Issues #44–#50）：

- **security(backend)**：将密码哈希从停更的 `passlib[bcrypt]` 迁移至原生 `bcrypt`（#44），保持 `$2b$` 哈希向后兼容。
- **feat(backend/deploy/frontend)**：新增管理员图片上传接口 `POST /api/admin/uploads/image`、FastAPI `/uploads` 静态挂载、Docker `uploads_data` 共享卷与 Nginx `/uploads/` 路由（#45）。
- **ops(deploy)**：`docker-compose.yml` 新增 `order-expirer` 定时回收 sidecar 容器（#48）；新增 PostgreSQL 定时备份脚本 `deploy/backup-db.sh` 与 Alembic `0003` `pg_trgm` GIN 搜索索引迁移（#49）。
- **perf(frontend)**：`shop-web` 接入 `unplugin-vue-components` + `unplugin-auto-import` 按需引入 Element Plus（#50）。
- **dx(api)**：新增 `backend/scripts/export_openapi.py` 并导出 `docs/api/openapi.json`（#47）。

## [0.1.1] - 2026-12-29

架构审查与稳定性/安全优化：

- **feat(backend)**：新增超时未支付订单自动取消与预占库存回补用例 `cancel_expired_orders` 及幂等脚本 `backend/scripts/expire_orders.py`。
- **fix/perf(backend)**：修复畸形 JWT `sub` 可能触发 500；PostgreSQL 显式配置连接池；抽离 `_batch_price_map`；管理端订单/支付流水增加筛选与分页参数。
- **perf(frontend)**：`shop-web` 与 `admin-web` 新增 Vite `manualChunks` 拆包策略。
- **ops(deploy)**：`backend/Dockerfile` 支持 `UVICORN_WORKERS` 多进程；`deploy/nginx.conf` 新增 `/api/auth/` 与 `/api/orders` 限流规则。

## [0.1.0] - 2026-11-13

首个 MVP 开发版本：完成后端 FastAPI 分层脚手架、PostgreSQL 数据层、三个前端（买家端 Web、管理端 Web、买家端小程序）与配套文档。
