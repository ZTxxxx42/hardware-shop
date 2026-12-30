# 五金商贸网站 · 项目文档总纲

> 项目：五金商贸网站（买家端品牌「恒泰五金」）。本文件是 `docs/` 的文档入口，覆盖项目定位、整体架构、技术栈、模块划分与核心文档索引。

## 1. 项目定位

面向五金工具、五金配件/辅料的在线商贸平台，同一站点同时服务 **零售** 与 **批发** 两类客户，按客户等级展示不同价格，通过在线支付完成「商品展示 → 下单 → 支付 → 订单履约」闭环。

## 2. 整体架构

前后端分离，**单体 FastAPI 后端 + 三个前端**：

```text
买家端 Web（shop-web / Vue3 SPA）
管理端 Web（admin-web / Vue3 SPA）
买家端小程序（mp-shop / uni-app，mp-weixin + h5）
        │  HTTPS / REST JSON
        ▼
FastAPI 单体（api → services → domain → models）
        │
        ▼
PostgreSQL 16          微信/支付宝支付网关（桩实现）
```

架构决策、技术选型与部署拓扑见 [architecture/架构设计.md](architecture/架构设计.md)。

## 3. 技术栈

| 层 | 选型 | 说明 |
| --- | --- | --- |
| 后端框架 | FastAPI + Pydantic v2 | FastAPI 0.115+ / Pydantic 2.7+ |
| ORM / 迁移 | SQLAlchemy 2.0 + Alembic | 含 `pg_trgm` 检索索引迁移 |
| 数据库 | PostgreSQL 16 | `psycopg3` 驱动，显式连接池 |
| 认证 | PyJWT + 原生 `bcrypt` | 兼容 `$2b$` 哈希 |
| Web 买家端 / 管理端 | Vue 3 + TypeScript + Vite 6 + Element Plus + Pinia | 按需引入 + `manualChunks` 拆包；管理端挂载 `/admin/` |
| 小程序端 | uni-app（Vue 3）+ Pinia | 一套代码编译微信小程序与 H5 |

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
| [database/schema.md](database/schema.md) | 13 张表数据模型（权威） |
| [database/seed-data.md](database/seed-data.md) | 种子数据（等级 / 分类 / 商品 / 分级价 / 测试账号） |
| [api/api.md](api/api.md) | REST API 接口说明（权威） |
| [api/openapi.json](api/openapi.json) | FastAPI 导出的 OpenAPI 3.1 Schema |
| [api/api-client-mapping.md](api/api-client-mapping.md) | 各端调用对应关系与差异核对 |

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
# Docker Compose 一键启动（nginx + api + order-expirer + db）
cp .env.example .env
./up.sh                     # Linux / macOS / Git Bash；Windows PowerShell 用 .\up.ps1
# 启动后终端会直接打印各页面地址与测试账号；也可原生执行：
#   docker compose up -d --build && docker compose logs nginx
# 首次需要种子数据时：
docker compose exec api python -m scripts.seed
```

测试账号：`admin / admin123`（管理员）、`member / member123`（批发客户）。
