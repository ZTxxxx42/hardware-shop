#!/usr/bin/env bash
# 恒泰五金 · 一键启动并打印访问信息（Linux / macOS / Git Bash）
# 用法：./up.sh
# 说明：
#   1) 若缺少 .env，自动复制 .env.example 并生成 48 位随机 SECRET_KEY
#   2) 校验 DEBUG=false 时 SECRET_KEY 非默认且长度 >= 32，避免后端启动循环崩溃
#   3) 执行 docker compose up -d --build 并等待 nginx 就绪，超时则返回非零退出码
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if ! command -v docker >/dev/null 2>&1; then
  echo "[up] 未找到 docker 命令，请先安装并启动 Docker。" >&2
  exit 1
fi

generate_secret_key() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex 24
  elif command -v python3 >/dev/null 2>&1; then
    python3 -c 'import secrets; print(secrets.token_hex(24))'
  elif command -v python >/dev/null 2>&1; then
    python -c 'import secrets; print(secrets.token_hex(24))'
  else
    od -An -tx1 -N24 /dev/urandom | tr -d ' \n'
  fi
}

# 安全读取 .env 中指定键（同名键后者覆盖前者，兼容注释/空行/CRLF/引号）
read_env_var() {
  local target_key="$1"
  local default_val="${2:-}"
  local found="$default_val"
  local line value
  [ -f .env ] || { printf '%s' "$found"; return 0; }
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    line="${line#"${line%%[![:space:]]*}"}"
    line="${line%"${line##*[![:space:]]}"}"
    case "$line" in
      ''|'#'*) continue ;;
    esac
    if [[ ! "$line" =~ ^(export[[:space:]]+)?${target_key}[[:space:]]*= ]]; then
      continue
    fi
    value="${line#*=}"
    value="${value%%#*}"
    value="${value#"${value%%[![:space:]]*}"}"
    value="${value%"${value##*[![:space:]]}"}"
    value="${value%\"}"; value="${value#\"}"
    value="${value%\'}"; value="${value#\'}"
    found="$value"
  done < .env
  printf '%s' "$found"
}

if [ ! -f .env ]; then
  if [ ! -f .env.example ]; then
    echo "[up] 错误：未找到 .env 与 .env.example。" >&2
    exit 1
  fi
  cp .env.example .env
  NEW_SECRET="$(generate_secret_key)"
  if [ "${#NEW_SECRET}" -lt 32 ]; then
    echo "[up] 错误：无法生成随机 SECRET_KEY，请手动编辑 .env 配置至少 32 位密钥。" >&2
    exit 1
  fi
  # 使用 awk 精确替换 SECRET_KEY 行（避免 sed 在 macOS/Linux 参数差异）
  awk -v key="$NEW_SECRET" '
    BEGIN { replaced=0 }
    /^[[:space:]]*SECRET_KEY[[:space:]]*=/ { print "SECRET_KEY=" key; replaced=1; next }
    { print }
    END { if (!replaced) print "SECRET_KEY=" key }
  ' .env > .env.tmp && mv .env.tmp .env
  echo "[up] 未检测到 .env，已从 .env.example 自动创建并生成随机 SECRET_KEY。"
fi

DEBUG_VAL="$(read_env_var DEBUG false | tr '[:upper:]' '[:lower:]')"
SECRET_VAL="$(read_env_var SECRET_KEY '')"
if [ "$DEBUG_VAL" != "true" ]; then
  if [ -z "$SECRET_VAL" ] || [ "$SECRET_VAL" = "please-change-me" ] || [ "$SECRET_VAL" = "change-me" ] || [ "${#SECRET_VAL}" -lt 32 ]; then
    echo "[up] 错误：DEBUG=false 时 .env 中的 SECRET_KEY 不能使用默认占位值且长度须 >= 32 位。" >&2
    echo "[up] 请运行以下命令生成并写入 .env 后重试：" >&2
    echo "       openssl rand -hex 24" >&2
    exit 1
  fi
fi

RAW_PORT="$(read_env_var HTTP_PORT 80)"
if [[ "$RAW_PORT" =~ ^[0-9]+$ ]] && [ "$RAW_PORT" -ge 1 ] && [ "$RAW_PORT" -le 65535 ]; then
  HTTP_PORT="$RAW_PORT"
else
  echo "[up] 警告：.env 中 HTTP_PORT=\"${RAW_PORT}\" 无效，已回退为 80。" >&2
  HTTP_PORT=80
fi

SHOW_DEMO="$(read_env_var SHOW_DEMO_CREDENTIALS false | tr '[:upper:]' '[:lower:]')"

if [ "$HTTP_PORT" = "80" ]; then
  BASE_URL="http://localhost"
else
  BASE_URL="http://localhost:${HTTP_PORT}"
fi

echo "[up] 执行 docker compose up -d --build ..."
if ! docker compose up -d --build; then
  echo "[up] 启动失败，请查看上方构建/启动日志。" >&2
  exit 1
fi

http_ready() {
  if command -v curl >/dev/null 2>&1; then
    curl -fsS -o /dev/null --max-time 3 "${BASE_URL}/nginx-health" >/dev/null 2>&1
  else
    docker compose exec -T nginx wget -q -O /dev/null --timeout=3 http://127.0.0.1/nginx-health >/dev/null 2>&1
  fi
}

echo -n "[up] 等待 nginx 就绪"
READY=0
i=0
while [ "$i" -lt 30 ]; do
  if http_ready; then
    READY=1
    break
  fi
  echo -n "."
  sleep 2
  i=$((i + 1))
done
echo

if [ "$READY" -ne 1 ]; then
  echo "[up] 错误：等待 60 秒后仍无法访问 ${BASE_URL}/nginx-health，服务未就绪。" >&2
  echo "[up] 排查命令：docker compose ps && docker compose logs --tail=100 nginx api" >&2
  exit 1
fi

cat <<EOF
============================================================
  恒泰五金 · 服务已启动，访问地址如下
============================================================

  买家端（Web）   ${BASE_URL}/
  管理端（后台）  ${BASE_URL}/admin/
  REST API        ${BASE_URL}/api/
  上传图片        ${BASE_URL}/uploads/
EOF

if [ "$SHOW_DEMO" = "true" ]; then
  cat <<EOF

  测试账号（仅演示/开发环境）
    管理员        admin  / admin123
    批发会员      member / member123
EOF
fi

cat <<EOF

  提示：首次启动若需要初始化演示数据，请在开发/测试环境执行：
    docker compose exec -e ALLOW_DEMO_SEED=true api python -m scripts.seed

  常用命令
    查看日志      docker compose logs -f nginx api
    查看状态      docker compose ps
    停止服务      docker compose down
============================================================
EOF
