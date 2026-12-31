#!/usr/bin/env bash
# PostgreSQL 定时逻辑备份脚本（原子写入 + 完整性校验 + 历史备份清理）
# 用法示例（宿主机 crontab 每日 03:00 执行，无需手动 cd）：
#   0 3 * * * /path/to/hardware-shop/deploy/backup-db.sh >> /var/log/hardware-shop-backup.log 2>&1
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

# 安全读取根目录 .env 中的指定键（不执行任意 shell，同名键后者覆盖前者，允许外部环境变量优先覆盖）
read_dotenv_var() {
  local key="$1"
  local env_file="${REPO_ROOT}/.env"
  local found=""
  [ -f "${env_file}" ] || return 0
  local line value
  while IFS= read -r line || [ -n "${line}" ]; do
    line="${line%$'\r'}"
    line="${line#"${line%%[![:space:]]*}"}"
    line="${line%"${line##*[![:space:]]}"}"
    case "${line}" in
      ''|'#'*) continue ;;
    esac
    if [[ "${line}" =~ ^(export[[:space:]]+)?${key}[[:space:]]*=(.*)$ ]]; then
      value="${BASH_REMATCH[2]}"
      value="${value%%#*}"
      value="${value#"${value%%[![:space:]]*}"}"
      value="${value%"${value##*[![:space:]]}"}"
      value="${value%\"}"; value="${value#\"}"
      value="${value%\'}"; value="${value#\'}"
      found="${value}"
    fi
  done < "${env_file}"
  printf '%s' "${found}"
}

ENV_POSTGRES_DB="$(read_dotenv_var POSTGRES_DB || true)"
ENV_POSTGRES_USER="$(read_dotenv_var POSTGRES_USER || true)"

BACKUP_DIR="${BACKUP_DIR:-${REPO_ROOT}/deploy/backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
COMPOSE_FILE="${COMPOSE_FILE:-${REPO_ROOT}/docker-compose.yml}"
POSTGRES_DB="${POSTGRES_DB:-${ENV_POSTGRES_DB:-hardware_shop}}"
POSTGRES_USER="${POSTGRES_USER:-${ENV_POSTGRES_USER:-postgres}}"

mkdir -p "${BACKUP_DIR}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${BACKUP_DIR}/${POSTGRES_DB}_${TIMESTAMP}.sql.gz"
TMP_FILE="${OUT_FILE}.tmp.$$"

cleanup_tmp() {
  rm -f "${TMP_FILE}"
}
trap cleanup_tmp EXIT

echo "[backup-db] 开始备份 ${POSTGRES_DB} (user=${POSTGRES_USER}) -> ${OUT_FILE}"
docker compose -f "${COMPOSE_FILE}" exec -T db \
  pg_dump -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" --no-owner --no-acl \
  | gzip -c > "${TMP_FILE}"

# 校验压缩完整性且解压后非空，失败则中止并保留旧备份
if ! gzip -t "${TMP_FILE}"; then
  echo "[backup-db] 错误：压缩校验失败，已放弃本次备份并保留历史备份。" >&2
  exit 1
fi

UNCOMPRESSED_BYTES="$(gzip -dc "${TMP_FILE}" | wc -c | tr -d '[:space:]')"
if [ -z "${UNCOMPRESSED_BYTES}" ] || [ "${UNCOMPRESSED_BYTES}" -le 0 ]; then
  echo "[backup-db] 错误：备份解压内容为空，已放弃本次备份并保留历史备份。" >&2
  exit 1
fi

mv -f "${TMP_FILE}" "${OUT_FILE}"
trap - EXIT

echo "[backup-db] 校验通过（解压后 ${UNCOMPRESSED_BYTES} bytes），清理超过 ${RETENTION_DAYS} 天的历史备份"
find "${BACKUP_DIR}" -type f -name "${POSTGRES_DB}_*.sql.gz" -mtime +"${RETENTION_DAYS}" -delete
echo "[backup-db] 完成: ${OUT_FILE}"
