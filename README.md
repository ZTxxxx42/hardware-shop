# 恒泰五金 · 在线商贸平台（hardware-shop）

面向五金工具与工业配件的在线商贸平台，采用前后端分离单体分层架构，一套后端同时支撑 **Web 买家端**、**Web 管理端** 与 **微信小程序买家端（uni-app）**，实现零售/批发分级定价、库存预占与超时自动回收、订单履约及支付幂等闭环。

## 核心特性

- **分级定价体系**：游客展示零售价，登录会员按实时客户等级（`retail` / `wholesale` / `vip`）动态取价，下单时锁价固化。
- **并发安全与库存闭环**：下单与取消均按 `product_id` 升序加行锁（`SELECT ... FOR UPDATE`）防超卖与死锁；内置 `order-expirer` 定时回收超时未支付订单并自动回补预占库存。
- **支付幂等与安全关闭**：`(order_id, channel)` 唯一约束 + 订单状态机 + 金额/流水号双重核对；未接入真实商户证书前保持安全失败关闭（返回 `503`）。
- **开箱即用的生产部署**：Docker Compose 一键拉起 `nginx`（多阶段构建双端 Web）+ `api`（Uvicorn 多进程）+ `order-expirer` + `postgres`（16），内置 `/uploads/` 共享持久化卷、接口限流与 `pg_dump` 定时备份脚本。

## 技术栈

| 模块 | 技术选型 |
| --- | --- |
| 后端 | FastAPI + SQLAlchemy 2.0 + PostgreSQL 16 (`psycopg3`) + Alembic + Pydantic v2 + PyJWT + 原生 `bcrypt` |
| Web 买家端 (`frontend/shop-web`) | Vue 3.5 + TypeScript + Vite 6 + Pinia 3 + Vue Router + Element Plus（按需引入 + `manualChunks` 拆包） |
| Web 管理端 (`frontend/admin-web`) | Vue 3.5 + TypeScript + Vite 6 + Pinia 3 + Vue Router + Element Plus（`/admin/` 子路径挂载） |
| 小程序端 (`frontend/mp-shop`) | uni-app（Vue 3 `vue3` 通道）+ Pinia，一套代码编译微信小程序（`mp-weixin`）与 H5 |
| 部署运维 | Docker Compose + Nginx 1.27 + PostgreSQL `pg_trgm` 全文检索索引 + `deploy/backup-db.sh` |

## 仓库结构

```text
hardware-shop/
├── backend/                # FastAPI 后端（api / services / domain / models / schemas / core / alembic / scripts / tests）
├── frontend/
│   ├── shop-web/           # Web 买家端（默认端口 5173）
│   ├── admin-web/          # Web 管理端（默认端口 5174，生产挂载 /admin/）
│   └── mp-shop/            # uni-app 微信小程序与 H5 买家端（H5 端口 5175）
├── deploy/                 # Nginx 配置、多阶段 Dockerfile、PostgreSQL 定时备份脚本
├── docs/                   # 完整项目文档（总纲见 docs/README.md）
├── shots/                  # 界面视觉参考截图
├── docker-compose.yml      # 单机一键编排（nginx + api + order-expirer + db）
└── CLAUDE.md               # AI 协作开发约定与常用命令
```

## 快速开始

### 方式一：Docker Compose 一键启动（推荐）

无需宿主机安装 Python 或 Node.js：

```bash
cp .env.example .env        # 生产环境务必修改 SECRET_KEY 与 POSTGRES_PASSWORD
```

Windows（PowerShell）：

```powershell
.\up.ps1
# 若提示禁止运行脚本：powershell -ExecutionPolicy Bypass -File .\up.ps1
```

Linux / macOS / Git Bash：

```bash
./up.sh
```

启动脚本会执行 `docker compose up -d --build`，待 nginx 就绪后在终端直接打印买家端 / 管理端 / API / 上传图片地址与测试账号，无需再查文档；nginx 容器启动时也会把同样的横幅写入日志。

也可以使用原生方式启动：

```bash
docker compose up -d --build
docker compose logs nginx    # 查看 nginx 启动横幅（访问地址与测试账号）
```

首次初始化可按需填充测试种子数据（幂等，启动横幅也会提示）：

```bash
docker compose exec api python -m scripts.seed
```

默认访问路径（端口由 `.env` 的 `HTTP_PORT` 决定，默认 80；80 时可省略端口）：
- Web 买家端：`http://localhost/`
- Web 管理端：`http://localhost/admin/`
- REST API：`http://localhost/api/...`
- 上传图片：`http://localhost/uploads/`

### 方式二：本地开发启动

```bash
# 1. 后端（需本地 PostgreSQL 16）
cd backend
python -m venv .venv
.venv\Scripts\activate              # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head
python -m scripts.seed
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# 运行后端单元测试（使用独立 SQLite 内存库，不依赖开发库）
pytest tests/ -v

# 导出最新 OpenAPI Schema（供三端生成共享 TS 类型）
python -m scripts.export_openapi ../docs/api/openapi.json

# 2. 前端各端
cd frontend/shop-web  && npm install && npm run dev        # 端口 5173
cd frontend/admin-web && npm install && npm run dev        # 端口 5174（/admin/）
cd frontend/mp-shop   && npm install && npm run dev:h5     # 端口 5175
```

默认测试账号：
- 管理员：`admin / admin123`
- 批发会员：`member / member123`（等级 `wholesale`）

## 文档导航

- [文档总纲与完整索引](docs/README.md)
- [架构设计](docs/architecture/架构设计.md) · [业务合同](docs/business/业务合同.md) · [数据库 Schema](docs/database/schema.md)
- [REST API 文档](docs/api/api.md) · [OpenAPI 3.1 Schema](docs/api/openapi.json)
- [部署与运维说明](docs/deployment/部署说明.md) · [变更日志](docs/CHANGELOG.md)
