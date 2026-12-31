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
  echo "[dev] 错误：未找到 npm，请先安装 Node.js 22+（推荐 Node.js 26 LTS）。" >&2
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
  if [ -n "${TAIL_PID:-}" ] && kill -0 "$TAIL_PID" 2>/dev/null; then
    kill "$TAIL_PID" 2>/dev/null || true
  fi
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

"$PYTHON_BIN" -u - "$LOG_DIR/api.out.log" "$LOG_DIR/api.err.log" <<'PYEOF' &
import datetime as dt
import json
import os
import re
import sys
import time

out_path, err_path = sys.argv[1], sys.argv[2]
use_color = not os.environ.get("NO_COLOR")

GREEN = "\033[32m" if use_color else ""
CYAN = "\033[36m" if use_color else ""
YELLOW = "\033[33m" if use_color else ""
RED = "\033[31m" if use_color else ""
GRAY = "\033[90m" if use_color else ""
RESET = "\033[0m" if use_color else ""

BANNER_PREFIX_RE = re.compile(
    r"^(INFO:|====|----|  恒泰五金|  API 根路径|  Swagger 接口文档|  ReDoc 接口文档|  健康检查|  前端页面|  买家端 shop-web|  管理端 admin-web|  小程序 mp-shop)"
)
ERR_PREFIX_RE = re.compile(r"^(ERROR|CRITICAL|Traceback|  File )")

def fmt_ts(iso_ts):
    if iso_ts:
        try:
            return dt.datetime.fromisoformat(str(iso_ts)).astimezone().strftime("%H:%M:%S")
        except Exception:
            pass
    return dt.datetime.now().strftime("%H:%M:%S")

def emit_line(line, is_stderr=False):
    text = line.rstrip("\r\n")
    if not text.strip():
        return
    if text.startswith("{"):
        try:
            obj = json.loads(text)
            ts = fmt_ts(obj.get("ts"))
            if obj.get("message") == "http_request" and obj.get("status_code") is not None:
                status = int(obj["status_code"])
                method = str(obj.get("method", ""))
                path = str(obj.get("path", ""))
                ms = f" ({float(obj['duration_ms']):.1f}ms)" if obj.get("duration_ms") is not None else ""
                rid = str(obj.get("request_id", ""))
                req = f" req={rid[:8]}" if rid and rid != "-" else ""
                color = RED if status >= 500 else YELLOW if status >= 400 else CYAN if status >= 300 else GREEN if status >= 200 else GRAY
                print(f"{color}[{ts}] {status} {method} {path}{ms}{req}{RESET}", flush=True)
                return
            level = str(obj.get("level", "INFO")).upper()
            msg = str(obj.get("message", ""))
            color = RED if level in ("ERROR", "CRITICAL") else YELLOW if level == "WARNING" else GRAY
            print(f"{color}[{ts}] [{level}] {msg}{RESET}", flush=True)
            if obj.get("exc_info"):
                print(f"{RED}{obj['exc_info']}{RESET}", flush=True)
            return
        except Exception:
            pass
    if is_stderr:
        if BANNER_PREFIX_RE.match(text):
            return
        color = YELLOW if text.startswith("WARNING:") else RED
        print(f"{color}{text}{RESET}", flush=True)
        return
    if text.startswith("INFO:"):
        return
    if text.startswith("WARNING:"):
        print(f"{YELLOW}{text}{RESET}", flush=True)
    elif ERR_PREFIX_RE.match(text):
        print(f"{RED}{text}{RESET}", flush=True)
    else:
        print(f"{GRAY}{text}{RESET}", flush=True)

def read_complete(path, offset):
    if not os.path.exists(path):
        return offset, []
    try:
        with open(path, "rb") as f:
            size = os.fstat(f.fileno()).st_size
            if size < offset:
                offset = 0
            if size <= offset:
                return offset, []
            f.seek(offset)
            data = f.read(min(1048576, size - offset))
        last_nl = data.rfind(b"\n")
        if last_nl < 0:
            return offset, []
        chunk = data[:last_nl + 1]
        offset += len(chunk)
        return offset, chunk.decode("utf-8", errors="replace").splitlines()
    except OSError:
        return offset, []

out_off = os.path.getsize(out_path) if os.path.exists(out_path) else 0
err_off = os.path.getsize(err_path) if os.path.exists(err_path) else 0

try:
    while True:
        out_off, lines = read_complete(out_path, out_off)
        for ln in lines:
            emit_line(ln, is_stderr=False)
        err_off, lines = read_complete(err_path, err_off)
        for ln in lines:
            emit_line(ln, is_stderr=True)
        time.sleep(0.25)
except KeyboardInterrupt:
    pass
PYEOF
TAIL_PID="$!"

while true; do
  sleep 1
  for pid in "${PIDS[@]}"; do
    if ! kill -0 "$pid" 2>/dev/null; then
      echo "[dev] 检测到子进程 (PID $pid) 异常退出，请查看 .dev-logs/ 日志。" >&2
      exit 1
    fi
  done
done
