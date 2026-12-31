# 恒泰五金 · 在线商贸平台（hardware-shop）

[![CI](https://github.com/ZTxxxx42/hardware-shop/actions/workflows/ci.yml/badge.svg)](https://github.com/ZTxxxx42/hardware-shop/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

面向五金工具与工业配件的在线商贸平台，采用前后端分离单体分层架构，一套后端同时支撑 **Web 买家端**、**Web 管理端** 与 **微信小程序买家端（uni-app）**，实现零售/批发分级定价、库存预占与超时自动回收、订单履约、可观测性及支付幂等闭环。

## 界面预览

| Web 买家端（shop-web） | 移动端 / 小程序（mp-shop） |
| :---: | :---: |
| ![恒泰五金 Web 买家端界面](shots/shop-web-preview.webp) | ![恒泰五金移动端界面](shots/mp-shop-preview.webp) |

## 核心特性

- **分级定价体系**：游客展示零售价，登录会员按实时客户等级（`retail` / `wholesale` / `vip`）动态取价，下单时锁价固化；后台支持 `GET /api/admin/prices` 分页聚合查询与 `PUT /api/admin/prices/batch` 事务级批量调价，前端采用整型分（cents）精确计算杜绝浮点误差。
- **并发安全与库存闭环**：下单按用户购物车行锁 + `product_id` 升序加行锁（`SELECT ... FOR UPDATE`）并支持 `Idempotency-Key` 幂等防重；内置 `order-expirer` 定时循环回收超时未支付订单并自动回补预占库存。
- **认证安全与支付兜底**：原生 `bcrypt` 哈希 + JWT `token_version` 主动吊销（`POST /api/auth/logout` 及账号注销立即失效）；支付回调按原始请求体与签名头验签（未接入真实商户证书前保持 `503` 安全失败关闭），并配备 `payment_reconciliation` 异常对账表处理取消后迟到支付回调。
- **生产级可观测性与运维底座**：结构化 JSON 日志 + `X-Request-ID` 链路追踪 + `/livez` / `/readyz` / `/healthz` 健康探针；Docker Compose 网络隔离（`frontend` + `backend internal`）、容器资源限制与日志轮转、Nginx 统一安全头与限流、原子校验 `pg_dump` 定时备份脚本与 GitHub Actions CI。

## 技术栈

| 模块 | 技术选型 |
| --- | --- |
| 后端 | FastAPI 0.170 + SQLAlchemy 2.1 + PostgreSQL 19 (`psycopg3`) + Alembic + Pydantic v2 + PyJWT + 原生 `bcrypt` |
| Web 买家端 (`frontend/shop-web`) | Vue 3.5 + TypeScript 6.0 + Vite 8.4 + Pinia 4.1 + Vue Router 5.7 + Element Plus 2.14（按需引入 + `manualChunks` 拆包） |
| Web 管理端 (`frontend/admin-web`) | Vue 3.5 + TypeScript 6.0 + Vite 8.4 + Pinia 4.1 + Vue Router 5.7 + Element Plus 2.14（`/admin/` 子路径挂载） |
| 小程序端 (`frontend/mp-shop`) | uni-app（Vue 3.4 / Vite 5.2）+ Pinia 2.2 + TypeScript 6.0 + 分包加载（`subPackages`），一套代码编译微信小程序（`mp-weixin`）与 H5 |
| 部署与 CI | Docker Compose + Nginx 1.31 + PostgreSQL `pg_trgm` 检索索引 + `deploy/backup-db.sh` + GitHub Actions |

## 仓库结构

```text
hardware-shop/
├── .github/workflows/      # CI 工作流（后端 pytest/OpenAPI 校验 + 三端前端构建 + Docker 构建验证）
├── backend/                # FastAPI 后端（api / services / domain / models / schemas / core / alembic / scripts / tests）
├── frontend/
│   ├── shop-web/           # Web 买家端（默认端口 5173）
│   ├── admin-web/          # Web 管理端（默认端口 5174，生产挂载 /admin/）
│   └── mp-shop/            # uni-app 微信小程序与 H5 买家端（H5 端口 5175）
├── deploy/                 # Nginx 配置与安全头/路由片段、多阶段 Dockerfile、PostgreSQL 原子备份脚本
├── docs/                   # 完整项目文档（总纲见 docs/README.md）
├── shots/                  # 压缩后的 WebP 界面预览图
├── docker-compose.yml      # 单机生产编排（nginx + api + order-expirer + db，含网络隔离/限流/日志轮转）
├── up.ps1 / up.sh          # 一键启动脚本（自动初始化 .env 与随机 SECRET_KEY）
├── LICENSE                 # MIT 开源许可证
└── CLAUDE.md               # AI 协作开发约定与常用命令
```

## 快速开始

### 方式一：Docker Compose 一键启动（推荐）

无需宿主机安装 Python 或 Node.js。启动脚本在缺少 `.env` 时会自动复制 `.env.example` 并生成 48 位随机 `SECRET_KEY`（生产环境请同步修改 `POSTGRES_PASSWORD`）：

Windows（PowerShell 5.1 / PowerShell 7）：

```powershell
.\up.ps1
# 若执行策略拦截：powershell -ExecutionPolicy Bypass -File .\up.ps1
```

Linux / macOS / Git Bash：

```bash
./up.sh
```

也可以使用原生 Docker Compose 启动（需先手动将 `.env` 中的 `SECRET_KEY` 修改为至少 32 位随机密钥）：

```bash
cp .env.example .env
# 编辑 .env：设置 32 位以上 SECRET_KEY 与强 POSTGRES_PASSWORD
docker compose up -d --build
docker compose logs nginx    # 查看 nginx 启动横幅
```

首次初始化开发/演示种子数据（幂等；生产请通过 `SEED_ADMIN_PASSWORD` / `SEED_MEMBER_PASSWORD` 指定强口令）：

```bash
docker compose exec -e ALLOW_DEMO_SEED=true api python -m scripts.seed
```

默认访问路径（端口由 `.env` 的 `HTTP_PORT` 决定，默认 80）：

- Web 买家端：`http://localhost/`
- Web 管理端：`http://localhost/admin/`
- REST API：`http://localhost/api/...`
- 上传图片：`http://localhost/uploads/`

### 方式二：本地非 Docker 开发启动

一键拉起后端（8000）+ 买家端（5173）+ 管理端（5174），就绪后自动输出可点击访问横幅（需先启动本地 PostgreSQL）：

Windows（PowerShell 5.1 / PowerShell 7）：

```powershell
.\dev.ps1                 # 加 -WithMp 可同时拉起小程序 H5(5175)
# 若执行策略拦截：powershell -ExecutionPolicy Bypass -File .\dev.ps1
```

Linux / macOS / Git Bash：

```bash
./dev.sh                  # 加 --with-mp 可同时拉起小程序 H5(5175)
```

也可以按端手动分开启动：

```bash
# 1. 后端（需本地 PostgreSQL 19；DEBUG=true 启动时也会打印可点击的本地链接横幅）
cd backend
python -m venv .venv
.venv\Scripts\activate              # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env                # 设置 DEBUG=true 或 32 位以上 SECRET_KEY
alembic upgrade head
ALLOW_DEMO_SEED=true python -m scripts.seed
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# 运行后端单元测试与 API 集成测试（独立 SQLite 内存库）
pytest tests/ -v

# 导出最新 OpenAPI Schema（供三端前端校对接口契约）
python -m scripts.export_openapi ../docs/api/openapi.json

# 2. 前端各端
cd frontend/shop-web  && npm ci && npm run dev        # 端口 5173
cd frontend/admin-web && npm ci && npm run dev        # 端口 5174（/admin/）
cd frontend/mp-shop   && npm ci && npm run dev:h5     # 端口 5175
```

开发环境演示账号（仅在 `ALLOW_DEMO_SEED=true` 或 `DEBUG=true` 首次执行种子脚本时创建）：

- 管理员：`admin / admin123`
- 批发会员：`member / member123`（等级 `wholesale`）

## 文档导航

- [文档总纲与完整索引](docs/README.md)
- [架构设计](docs/architecture/架构设计.md) · [目录结构说明](docs/architecture/目录结构说明.md) · [业务合同](docs/business/业务合同.md)
- [数据库 Schema](docs/database/schema.md) · [REST API 文档](docs/api/api.md) · [OpenAPI 3.1 Schema](docs/api/openapi.json)
- [部署与运维说明](docs/deployment/部署说明.md) · [变更日志](docs/CHANGELOG.md)

## 开源许可

本项目基于 [MIT License](LICENSE) 开源。
