# Changelog

本文件记录恒泰五金在线商贸平台（`hardware-shop`）的主要版本变更。

## [1.0.0] - 2026-12-29

首个正式发布版本：整合 MVP 三端实现（Web 买家端 / Web 管理端 / 微信小程序）、Docker Compose 一键部署、架构安全优化与 Issues #44–#50 全部改动，并精简清理开发过程文档。

## [0.1.2] - 2026-12-29

全面落实架构待办与测试验证（关闭 Issues #44–#50）：

- **security(backend)**：将密码哈希从停更的 `passlib[bcrypt]` 迁移至原生 `bcrypt`（#44），解除 `bcrypt==4.0.1` 锁死，保持 `$2b$` 哈希向后兼容。
- **feat(backend/deploy/frontend)**：新增管理员图片上传接口 `POST /api/admin/uploads/image`（MIME + 魔数 + 5MB 校验）、FastAPI `/uploads` 静态挂载、Docker `uploads_data` 共享卷与 Nginx `/uploads/` 路由，买家端 `ProductArtwork.vue` 同步支持上传 URL 与存量 slug（#45）。
- **ops(deploy)**：`docker-compose.yml` 新增 `order-expirer` 定时回收 sidecar 容器（每 5 分钟执行 `python -m scripts.expire_orders`，#48）；新增 PostgreSQL 定时备份脚本 `deploy/backup-db.sh` 与 Alembic `0003` `pg_trgm` GIN 搜索索引迁移（#49）。
- **perf(frontend)**：`shop-web` 接入 `unplugin-vue-components` + `unplugin-auto-import` 按需引入 Element Plus，`element-plus` CSS 由 `363.29 kB` 降至 `96.24 kB`（压缩 73%，#50）。
- **dx(api)**：新增 `backend/scripts/export_openapi.py` 并导出 `docs/api/openapi.json`，供三端生成共享 TypeScript 类型（#47）。
- **fix(db/test)**：`IntPkMixin` 增加 SQLite `Integer` variant 兼容，补齐 21 项后端单元测试全部通过（21 passed）。

## [0.1.1] - 2026-12-29

架构审查与稳定性/安全优化：

- **feat(backend)**：新增超时未支付订单自动取消与预占库存回补用例 `cancel_expired_orders` 及幂等脚本 `backend/scripts/expire_orders.py`，配置项 `order_unpaid_expire_minutes`（默认 30 分钟）。
- **fix(backend)**：修复 `core/deps.py` 畸形 JWT `sub` 可能触发 500 的问题（统一返回 401），并使用 `joinedload(User.profile)` 消除每次鉴权的额外懒加载 SQL。
- **perf(backend)**：`core/db.py` 为 PostgreSQL 显式配置连接池（`pool_size=10, max_overflow=20, pool_recycle=1800`），保持 SQLite 测试兼容。
- **refactor(backend)**：将 `_batch_price_map` 抽离至 `services/common.py`，消除 `catalog.py` 与 `order.py` 的重复代码。
- **perf(backend)**：`api/admin.py` 为后台订单列表与支付流水列表增加向后兼容的 `status` 筛选与 `limit`/`offset` 分页参数。
- **test(backend)**：新增超时订单自动取消/库存回补幂等测试与畸形 JWT 鉴权测试。
- **perf(frontend)**：`shop-web` 与 `admin-web` 新增 Vite `manualChunks` 拆包策略（分离 `vue-vendor`、`element-plus`、`axios`），缩小入口 chunk 体积并提升长缓存命中率。
- **ops(deploy)**：`backend/Dockerfile` 支持 `UVICORN_WORKERS` 环境变量多进程启动（默认 2）；`deploy/nginx.conf` 新增 `/api/auth/` 与 `/api/orders` 基础限流规则。
- **docs**：新增 `docs/architecture/优化与待办清单.md`，记录已完成改动与待提交 GitHub Issues 的后续项。

## [0.1.0] - 2026-11-13

首个 MVP 开发版本：完成后端 FastAPI 分层脚手架、PostgreSQL 数据层、三个前端（买家端 Web、管理端 Web、买家端小程序）与配套文档。

### 2026-11-13

- **docs**：更新 CLAUDE.md 反映小程序上线改动 `2401957`
- **fix(mp-shop)**：商标改用 logo 图片并修复商品列表参数校验失败 `8404fa3`
- **chore**：纳入微信小程序工程配置，忽略私有配置 `1d24401`
- **feat(mp-shop)**：未登录改为提示引导而非自动跳转 `1ae9057`
- **fix(mp-shop)**：SVG 转 PNG 修复小程序图片加载 `be48a60`
- **style(mp-shop)**：小程序视觉由工业橙改回品牌蓝白统一配色 `f1fb7ce`
- **feat(mp-shop)**：环境配置、微信登录、合规入口（隐私政策/用户协议）、工业橙视觉、订单物流展示 `53623b0`
- **feat(admin-web)**：订单发货弹窗补物流公司/单号输入 `43ec6f9`
- **feat(backend)**：新增微信登录、账号注销申请、订单备注物流字段与支付安全失败桩 `f4d01f2`
- **feat(mp-shop)**：新增微信小程序买家端（uni-app，编译 mp-weixin + h5）`285c5e7`
- **fix(admin-web)**：补回 env.d.ts 的 .vue 模块声明，修复 TS2307 报错 `fc64e20`

### 2026-11-10

- **fix(admin-web)**：管理端添加 favicon 图标 `d17e04c`
- **fix(admin-web)**：重命名 logo 文件消除浏览器缓存不一致 `c5257b9`
- **chore(shop-web)**：favicon 移入 assets 目录统一素材管理 `b83a22e`
- **fix(frontend)**：统一两端品牌名为「恒泰五金」及图标 `0a51028`

### 2026-11-09

- **fix(backend)**：CORS 白名单加入 127.0.0.1，修复前端跨域加载失败 `3d62b95`
- **feat(shop-web)**：购物车与下单接入后端真实 API `88b9180`
- **feat(admin-web)**：管理端接入后端真实 API `c2e3688`
- **feat(shop-web)**：买家端目录接入后端真实 API `f8c1d47`
- **feat(backend)**：新增种子数据脚本（分类/商品/分级价/等级/测试用户）`ddb1ed9`

### 2026-11-08

- **chore(assets)**：添加前端样式参考截图 `f9d567d`
- **feat(admin-web)**：新增管理端 Vue3 脚手架与后台布局 `43a062e`
- **feat(shop-web)**：新增买家端 Vue3 脚手架与响应式首页 `2b7f95b`
- **docs**：同步后端 Python 版本为 3.13 `109c83e`
- **fix(backend)**：统一数据库名并修复 alembic 编码与 204 端点启动错误 `a9c6c12`
- **feat(backend)**：新增 FastAPI 分层脚手架与 API 接口文档 `f795cb5`
- **feat(db)**：新增 PostgreSQL 数据层（SQLAlchemy 模型 + Alembic 迁移）`0393463`
- **docs**：新增核心 ER 图与下单支付流程图 `7231a9b`
- **docs**：架构设计数据库选型由 MySQL 改为 PostgreSQL `a0eef85`

### 2026-11-07

- **docs**：MVP 需求初稿确认为基准版本 `f5f6148`
- **docs**：新增五金商贸网站 MVP 需求初稿 `f266b8f`
