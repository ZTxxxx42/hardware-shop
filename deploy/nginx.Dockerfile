# syntax=docker/dockerfile:1

# 五金商贸 MVP · 前端构建 + Nginx 运行镜像(多阶段)
# 构建上下文:仓库根目录(见 docker-compose.yml 的 nginx.build)
# 目的:让 `docker compose up -d --build` 一键完成两个 Web 前端构建,
#       无需宿主机安装 Node/npm,也不再要求宿主机的 dist/ 产物。
#
# 说明:根目录 .dockerignore 已排除 **/node_modules、**/dist、**/.env.*,
#       故此处 COPY 不会带入本地依赖与构建产物;VITE_API_BASE_URL 通过
#       构建参数注入(Vite 真实环境变量优先级高于 .env 文件),默认 / 表示同源。

# ---- 阶段一:构建 shop-web(买家端,根路径 /) ----
FROM node:26-alpine AS shop-web-build
WORKDIR /app
COPY frontend/shop-web/package.json frontend/shop-web/package-lock.json ./
RUN npm ci
COPY frontend/shop-web ./
ARG VITE_API_BASE_URL=/
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

# ---- 阶段二:构建 admin-web(管理端,子路径 /admin/) ----
FROM node:26-alpine AS admin-web-build
WORKDIR /app
COPY frontend/admin-web/package.json frontend/admin-web/package-lock.json ./
RUN npm ci
COPY frontend/admin-web ./
ARG VITE_API_BASE_URL=/
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

# ---- 阶段三:Nginx 运行时 ----
FROM nginx:1.31-alpine
COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
COPY deploy/snippets /etc/nginx/snippets
COPY deploy/nginx-entrypoint.sh /usr/local/bin/nginx-entrypoint.sh
# 去除可能的 CRLF(Windows 检出),并赋予入口脚本可执行权限
RUN sed -i 's/\r$//' /etc/nginx/conf.d/default.conf /etc/nginx/snippets/*.conf /usr/local/bin/nginx-entrypoint.sh \
    && chmod +x /usr/local/bin/nginx-entrypoint.sh
COPY --from=shop-web-build /app/dist /usr/share/nginx/html/shop-web
COPY --from=admin-web-build /app/dist /usr/share/nginx/html/admin-web

# 容器健康检查：命中轻量 /nginx-health 端点，不穿透后端
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD ["wget", "-q", "--spider", "http://127.0.0.1:80/nginx-health"]

# 启动时先打印访问地址横幅，再由脚本转交官方 /docker-entrypoint.sh
# （保留 /docker-entrypoint.d/ 配置初始化流程）
# 注意：Docker 中声明 ENTRYPOINT 会清空基础镜像继承的 CMD，必须显式声明
# 官方默认启动命令 nginx -g 'daemon off;'
ENTRYPOINT ["/usr/local/bin/nginx-entrypoint.sh"]
CMD ["nginx", "-g", "daemon off;"]
