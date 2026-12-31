#!/usr/bin/env bash
# 恒泰五金 · 本地非 Docker 一键开发启动脚本（Linux / macOS / Git Bash）
# 用法：
#   ./dev.sh                 # 启动后端(8000) + 买家端(5173) + 管理端(5174)
#   ./dev.sh --with-mp       # 额外启动小程序 H5(5175)
#   ./dev.sh --skip-migrate  # 跳过 alembic upgrade head
#   ./dev.sh --skip-db-check # 跳过 PostgreSQL 端口检查

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

WITH_MP=false
SKIP_MIGRATE=false
SKIP_DB_CHECK=false

for arg in "$@"; do
  case "$arg" in
    --with-mp) WITH_MP=true ;;
    --skip-migrate) SKIP_MIGRATE=true ;;
    --skip-db-check) SKIP_DB_CHECK=true ;;
    *)
      echo "[dev] 未知参数：$arg" >&2
      exit 1
      ;;
  esac
done

BACKEND_DIR="$SCRIPT_DIR/backend"
SHOP_WEB_DIR="$SCRIPT_DIR/frontend/shop-web"
ADMIN_WEB_DIR="$SCRIPT_DIR/frontend/admin-web"
MP_SHOP_DIR="$SCRIPT_DIR/frontend/mp-shop"
LOG_DIR="$SCRIPT_DIR/.dev-logs"

if [ -x "$BACKEND_DIR/.venv/bin/python" ]; then
  PYTHON_BIN="$BACKEND_DIR/.venv/bin/python"
elif [ -x "$BACKEND_DIR/.venv/Scripts/python.exe" ]; then
  PYTHON_BIN="$BACKEND_DIR/.venv/Scripts/python.exe"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3)"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python)"
else
  echo "[dev] 错误：未找到 Python，请先在 backend 目录创建 .venv 并安装依赖。" >&2
  exit 1
fi

if ! command -v npm >/dev/null 2>&1; then
  echo "[dev] 错误：未找到 npm，请先安装 Node.js 20+。" >&2
  exit 1
fi

BACKEND_ENV="$BACKEND_DIR/.env"
if [ ! -f "$BACKEND_ENV" ]; then
  if [ ! -f "$BACKEND_DIR/.env.example" ]; then
    echo "[dev] 错误：未找到 backend/.env 与 backend/.env.example。" >&2
    exit 1
  fi
  "$PYTHON_BIN" - "$BACKEND_DIR/.env.example" "$BACKEND_ENV" <<'PYEOF'
import re, secrets, sys
from pathlib import Path
src, dst = Path(sys.argv[1]), Path(sys.argv[2])
text = src.read_text(encoding="utf-8")
text = re.sub(r"(?m)^[ \t]*DEBUG[ \t]*=.*$", "DEBUG=true", text)
text = re.sub(r"(?m)^[ \t]*SECRET_KEY[ \t]*=.*$", f"SECRET_KEY={secrets.token_hex(32)}", text)
dst.write_text(text, encoding="utf-8")
PYEOF
  echo "[dev] 未检测到 backend/.env，已自动创建（DEBUG=true + 随机 64 位 SECRET_KEY）。"
fi

if [ "$SKIP_DB_CHECK" = false ]; then
  check_pg() {
    "$PYTHON_BIN" - "$BACKEND_ENV" <<'PYEOF'
import re, socket, sys
from pathlib import Path
url = "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/hardware_shop"
for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    s = line.strip()
    if s.startswith("DATABASE_URL="):
        url = s.split("=", 1)[1].strip().strip('"').strip("'")
m = re.search(r"@([^:/?]+)(?::(\d+))?/", url)
host = m.group(1) if m else "127.0.0.1"
port = int(m.group(2)) if (m and m.group(2)) else 5432
try:
    with socket.create_connection((host, port), timeout=1.5):
        pass
except OSError:
    sys.exit(1)
PYEOF
  }

  if ! check_pg; then
    if [ -f "$SCRIPT_DIR/docker-compose.dev.yml" ] && command -v docker >/dev/null 2>&1; then
      DEV_DB_PORT="$("$PYTHON_BIN" - "$BACKEND_ENV" <<'PYEOF'
import re, sys
from pathlib import Path
url = ""
for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    s = line.strip()
    if s.startswith("DATABASE_URL="):
        url = s.split("=", 1)[1].strip().strip('"').strip("'")
m = re.search(r"@[^:/?]+:(\d+)/", url)
print(m.group(1) if m else "5432")
PYEOF
)"
      echo "[dev] 未检测到本机 PostgreSQL，尝试仅拉起 Compose db 容器并映射 127.0.0.1:${DEV_DB_PORT} ..."
      if POSTGRES_DEV_PORT="$DEV_DB_PORT" docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d db; then
        printf '[dev] 等待 PostgreSQL 就绪'
        for _ in $(seq 1 15); do
          if check_pg; then break; fi
          printf '.'
          sleep 1
        done
        echo ""
      fi
    fi
    if ! check_pg; then
      echo "[dev] 警告：无法连接 PostgreSQL。" >&2
      echo "[dev] 请先启动本机 PostgreSQL 服务，或执行：docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d db" >&2
      exit 1
    fi
  fi
fi

if [ "$SKIP_MIGRATE" = false ]; then
  echo "[dev] 检查并执行数据库迁移 (alembic upgrade head) ..."
  (cd "$BACKEND_DIR" && "$PYTHON_BIN" -m alembic upgrade head)
fi

for dir in "$SHOP_WEB_DIR" "$ADMIN_WEB_DIR"; do
  if [ ! -d "$dir/node_modules" ]; then
    echo "[dev] 错误：${dir}/node_modules 不存在，请先在该目录运行 npm ci。" >&2
    exit 1
  fi
done
if [ "$WITH_MP" = true ] && [ ! -d "$MP_SHOP_DIR/node_modules" ]; then
  echo "[dev] 错误：${MP_SHOP_DIR}/node_modules 不存在，请先在该目录运行 npm ci。" >&2
  exit 1
fi

mkdir -p "$LOG_DIR"
PIDS=()

cleanup() {
  echo ""
  echo "[dev] 正在停止所有本地开发服务 ..."
  for pid in "${PIDS[@]:-}"; do
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
    fi
  done
  wait 2>/dev/null || true
  echo "[dev] 已全部停止。"
}
trap cleanup INT TERM EXIT

echo "[dev] 启动后端 API (127.0.0.1:8000) ..."
(cd "$BACKEND_DIR" && "$PYTHON_BIN" -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000) >"$LOG_DIR/api.out.log" 2>"$LOG_DIR/api.err.log" &
PIDS+=("$!")

echo "[dev] 启动 shop-web (http://127.0.0.1:5173/) ..."
(cd "$SHOP_WEB_DIR" && npm run dev -- --host 127.0.0.1) >"$LOG_DIR/shop-web.out.log" 2>"$LOG_DIR/shop-web.err.log" &
PIDS+=("$!")

echo "[dev] 启动 admin-web (http://127.0.0.1:5174/admin/) ..."
(cd "$ADMIN_WEB_DIR" && npm run dev -- --host 127.0.0.1) >"$LOG_DIR/admin-web.out.log" 2>"$LOG_DIR/admin-web.err.log" &
PIDS+=("$!")

CHECKS=("http://127.0.0.1:8000/livez" "http://127.0.0.1:5173/" "http://127.0.0.1:5174/admin/")
if [ "$WITH_MP" = true ]; then
  echo "[dev] 启动 mp-shop (http://127.0.0.1:5175/) ..."
  (cd "$MP_SHOP_DIR" && npm run dev:h5 -- --host 127.0.0.1) >"$LOG_DIR/mp-shop.out.log" 2>"$LOG_DIR/mp-shop.err.log" &
  PIDS+=("$!")
  CHECKS+=("http://127.0.0.1:5175/")
fi

printf '[dev] 等待所有本地开发服务就绪'
READY=false
for _ in $(seq 1 30); do
  if "$PYTHON_BIN" - "${CHECKS[@]}" <<'PYEOF'
import sys, urllib.request
for url in sys.argv[1:]:
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            if r.status >= 500:
                sys.exit(1)
    except Exception:
        sys.exit(1)
PYEOF
  then
    READY=true
    break
  fi
  printf '.'
  sleep 2
done
echo ""

if [ "$READY" != true ]; then
  echo "[dev] 错误：等待 60 秒后仍有服务未就绪，请查看 .dev-logs/ 下日志。" >&2
  exit 1
fi

echo "============================================================"
echo "  恒泰五金 · 本地开发服务已启动（非 Docker），访问地址如下"
echo "============================================================"
echo ""
echo "  买家端首页        http://127.0.0.1:5173/"
echo "  管理后台          http://127.0.0.1:5174/admin/"
if [ "$WITH_MP" = true ]; then
  echo "  小程序 H5         http://127.0.0.1:5175/"
fi
echo "  后端 Swagger 文档 http://127.0.0.1:8000/docs"
echo "  后端健康检查      http://127.0.0.1:8000/healthz"
echo "  日志目录          .dev-logs/"
echo ""
echo "  开发测试账号（需已执行种子脚本）"
echo "    管理员          admin  / admin123"
echo "    批发会员        member / member123"
echo ""
echo "  按 Ctrl+C 一键停止全部本地开发服务"
echo "============================================================"

wait
