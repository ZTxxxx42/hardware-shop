#!/bin/sh
# 恒泰五金 · Nginx 启动横幅
# 由 deploy/nginx.Dockerfile 安装为容器 ENTRYPOINT：
#   1) 打印各页面 / 端口等访问信息（docker compose logs nginx 可见）
#   2) 仅在 SHOW_DEMO_CREDENTIALS=true 时打印测试账号，避免生产日志泄露默认口令
#   3) 转交官方 /docker-entrypoint.sh，继续执行 /docker-entrypoint.d/ 配置初始化
# 环境变量：
#   PUBLIC_HTTP_PORT      —— 宿主机映射的 HTTP 端口（默认 80，80 时 URL 省略端口）
#   SHOW_DEMO_CREDENTIALS —— 是否在启动横幅展示默认测试账号（默认 false）
set -eu

PORT="${PUBLIC_HTTP_PORT:-80}"
case "$PORT" in
  ''|*[!0-9]*) PORT=80 ;;
esac

if [ "$PORT" = "80" ]; then
  BASE_URL="http://localhost"
else
  BASE_URL="http://localhost:${PORT}"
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

if [ "${SHOW_DEMO_CREDENTIALS:-false}" = "true" ]; then
  cat <<EOF

  测试账号（仅演示/开发环境）
    管理员        admin  / admin123
    批发会员      member / member123
EOF
fi

cat <<EOF

  提示：首次启动若需要初始化演示数据，请在开发/测试环境执行：
    ALLOW_DEMO_SEED=true docker compose exec -e ALLOW_DEMO_SEED=true api python -m scripts.seed

  常用命令
    查看日志      docker compose logs -f nginx api
    查看状态      docker compose ps
    停止服务      docker compose down
============================================================
EOF

# 保留官方 entrypoint 的配置加载机制与默认启动命令；
# 若官方脚本不存在则直接启动传入的命令。
if [ -x /docker-entrypoint.sh ]; then
  exec /docker-entrypoint.sh "$@"
fi
exec "$@"
