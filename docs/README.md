# 五金商贸网站 · 项目文档总纲

> 项目：五金商贸网站（买家端品牌「恒泰五金」）。本文件是 `docs/` 的文档入口，覆盖项目定位、整体架构、技术栈、模块划分与核心文档索引。

## 1. 项目定位

面向五金工具、五金配件/辅料的在线商贸平台，同一站点同时服务 **零售** 与 **批发** 两类客户，按客户等级展示不同价格，通过在线支付完成「商品展示 → 下单 → 支付 → 订单履约」闭环。

## 2. 整体架构

前后端分离，**单体 FastAPI 后端 + 三个前端**：

```text
买家端 Web（shop-web / Vue 3 SPA）
管理端 Web（admin-web / Vue 3 SPA，挂载 /admin/）
买家端小程序（mp-shop / uni-app，mp-weixin + h5）
        │  HTTPS / REST JSON（X-Request-ID + JWT）
        ▼
Nginx（静态资源 + /uploads/ + 限流 + 安全响应头 + 反向代理）
        │
        ▼
FastAPI 单体（api → services → domain → models） + order-expirer 回收器
        │
        ▼
PostgreSQL 19（backend 内网隔离）     微信/支付宝支付网关（安全失败桩）
```

架构决策、技术选型与部署拓扑见 [architecture/架构设计.md](architecture/架构设计.md)。

## 3. 技术栈

| 层 | 选型 | 说明 |
| --- | --- | --- |
| 后端框架 | FastAPI + Pydantic v2 | FastAPI 0.170+ / Pydantic 2.14+，结构化 JSON 日志 + `X-Request-ID` |
| ORM / 迁移 | SQLAlchemy 2.1 + Alembic | 14 张表，含 `0003` `pg_trgm` 检索索引与 `0004` 约束/索引/对账表 |
| 数据库 | PostgreSQL 19 | `psycopg3` 驱动，显式连接池与内网隔离（PG 18+ 卷挂载 `/var/lib/postgresql`） |
| 认证 | PyJWT + 原生 `bcrypt` | 兼容 `$2b$` 哈希，支持 `token_version` 主动登出吊销 |
| Web 买家端 / 管理端 | Vue 3.5 + TypeScript 6.0 + Vite 8.4 + Element Plus 2.14 + Pinia 4.1 + Vue Router 5.7 | `shop-web`（按需引入）/ `admin-web`（挂载 `/admin/`） |
| 小程序端 | uni-app（Vue 3.4 / Vite 5.2）+ Pinia 2.2 + TypeScript 6.0 | 编译微信小程序与 H5，非 Tab 页面已拆入 `subPackages` |
| 部署与 CI | Docker Compose + Nginx 1.31 + GitHub Actions | `deploy/snippets/` 安全头/路由复用、`deploy/backup-db.sh` 原子备份、`.github/workflows/ci.yml`（Python 3.15 / Node 26） |

## 4. 文档索引

### 架构与业务

| 文档 | 说明 |
| --- | --- |
| [architecture/架构设计.md](architecture/架构设计.md) | 技术选型、分层、流程、数据模型、权限与部署 |
| [architecture/目录结构说明.md](architecture/目录结构说明.md) | 仓库目录树与各目录职责 |
| [architecture/system-architecture.drawio](architecture/system-architecture.drawio) | 系统架构图 |
| [architecture/er-diagram.drawio](architecture/er-diagram.drawio) | 核心 ER 图 |
| [architecture/order-payment-flow.drawio](architecture/order-payment-flow.drawio) | 下单支付流程图 |
| [business/业务合同.md](business/业务合同.md) | 订单状态机、分级价格、库存、角色权限与业务流程 |

### 数据与接口

| 文档 | 说明 |
| --- | --- |
| [database/schema.md](database/schema.md) | 14 张表数据模型、索引与约束（权威） |
| [database/seed-data.md](database/seed-data.md) | 种子数据（等级 / 分类 / 商品 / 分级价 / 演示账号） |
| [api/api.md](api/api.md) | REST API 接口说明 |
| [api/openapi.json](api/openapi.json) | FastAPI 导出的 OpenAPI 3.1 Schema（CI 自动校验同步） |
| [api/api-client-mapping.md](api/api-client-mapping.md) | 三端调用对应关系与核对记录 |

### 前端、测试与运维

| 文档 | 说明 |
| --- | --- |
| [frontend/前端文案与组件清单.md](frontend/前端文案与组件清单.md) | 三端页面、组件、文案与状态管理 |
| [frontend/素材清单.md](frontend/素材清单.md) | 三端素材资产与用途 |
| [testing/验收用例.md](testing/验收用例.md) | 端到端验收测试用例 |
| [deployment/部署说明.md](deployment/部署说明.md) | 后端 / Web / 小程序 / Docker 部署与运维要点 |
| [CHANGELOG.md](CHANGELOG.md) | 变更日志 |

## 5. 快速开始

```bash
# Docker Compose 一键启动（自动初始化 .env 与随机 SECRET_KEY）
./up.sh                     # Linux / macOS / Git Bash；Windows PowerShell 用 .\up.ps1

# 开发/测试环境首次填充演示种子数据（生产请通过 SEED_*_PASSWORD 指定强口令）
docker compose exec -e ALLOW_DEMO_SEED=true api python -m scripts.seed
```

开发环境演示账号（仅 `ALLOW_DEMO_SEED=true` 首次写入）：`admin / admin123`（管理员）、`member / member123`（批发客户）。
