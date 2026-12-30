#!/usr/bin/env bash
# 恒泰五金 · 一键启动并打印访问信息（Linux / macOS / Git Bash）
# 用法：./up.sh
# 说明：执行 docker compose up -d --build，短暂等待 nginx 就绪后，
#       在终端打印与 nginx 容器启动横幅一致的访问地址与测试账号。
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if ! command -v docker >/dev/null 2>&1; then
  echo "[up] 未找到 docker 命令，请先安装并启动 Docker。" >&2
  exit 1
fi

# 从 .env 读取 HTTP_PORT（兼容注释、空行、CRLF、引号与行尾注释），缺省 80
read_env_port() {
  local line value
  [ -f .env ] || return 0
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    line="${line#"${line%%[![:space:]]*}"}"
    line="${line%"${line##*[![:space:]]}"}"
    case "$line" in
      ''|'#'*) continue ;;
    esac
    # 允许行首 export 与等号两侧空白：export HTTP_PORT = 8080
    if [[ ! "$line" =~ ^(export[[:space:]]+)?HTTP_PORT[[:space:]]*= ]]; then
      continue
    fi
    value="${line#*=}"
    value="${value%%#*}"
    value="${value#"${value%%[![:space:]]*}"}"
    value="${value%"${value##*[![:space:]]}"}"
    value="${value%\"}"; value="${value#\"}"
    value="${value%\'}"; value="${value#\'}"
    if [ -z "$value" ]; then
      continue
    elif [[ "$value" =~ ^[0-9]+$ ]] && [ "$value" -ge 1 ] && [ "$value" -le 65535 ]; then
      HTTP_PORT="$value"
    else
      echo "[up] 警告：.env 中 HTTP_PORT=\"${value}\" 无效，已回退为 80。" >&2
      HTTP_PORT=80
    fi
  done < .env
}

HTTP_PORT=80
read_env_port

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
    curl -fsS -o /dev/null --max-time 3 "${BASE_URL}/" >/dev/null 2>&1
  else
    # 无 curl 时借助 nginx 容器内的 busybox wget 探测
    docker compose exec -T nginx wget -q -O /dev/null --timeout=3 http://127.0.0.1/ >/dev/null 2>&1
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
  echo "[up] 警告：等待 60 秒后仍无法访问 ${BASE_URL}/，容器可能仍在启动或构建未完成。" >&2
  echo "[up] 排查命令：docker compose ps；docker compose logs --tail=100 nginx api" >&2
fi

cat <<EOF
============================================================
  恒泰五金 · 服务已启动，访问地址如下
============================================================

  买家端（Web）   ${BASE_URL}/
  管理端（后台）  ${BASE_URL}/admin/
  REST API        ${BASE_URL}/api/
  上传图片        ${BASE_URL}/uploads/

  测试账号
    管理员        admin  / admin123
    批发会员      member / member123

  提示：首次启动若没有商品或测试账号数据，请执行：
    docker compose exec api python -m scripts.seed
  （或在 .env 中设置 SEED_DATA=true 后重新启动）

  常用命令
    查看日志      docker compose logs -f nginx api
    查看状态      docker compose ps
    停止服务      docker compose down
============================================================
EOF
