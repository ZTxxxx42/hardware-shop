#!/bin/sh
# PostgreSQL 定时逻辑备份脚本（含历史备份自动清理）
# 用法示例（宿主机 crontab 每日 03:00 执行）：
#   0 3 * * * /path/to/hardware-shop/deploy/backup-db.sh >> /var/log/hardware-shop-backup.log 2>&1
set -eu

BACKUP_DIR="${BACKUP_DIR:-./deploy/backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
COMPOSE_FILE="${COMPOSE_FILE:-./docker-compose.yml}"
POSTGRES_DB="${POSTGRES_DB:-hardware_shop}"
POSTGRES_USER="${POSTGRES_USER:-postgres}"

mkdir -p "${BACKUP_DIR}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${BACKUP_DIR}/${POSTGRES_DB}_${TIMESTAMP}.sql.gz"

echo "[backup-db] 开始备份 ${POSTGRES_DB} -> ${OUT_FILE}"
docker compose -f "${COMPOSE_FILE}" exec -T db \
  pg_dump -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" --no-owner --no-acl \
  | gzip > "${OUT_FILE}"

echo "[backup-db] 清理超过 ${RETENTION_DAYS} 天的历史备份"
find "${BACKUP_DIR}" -type f -name "${POSTGRES_DB}_*.sql.gz" -mtime +"${RETENTION_DAYS}" -delete
echo "[backup-db] 完成: ${OUT_FILE}"
