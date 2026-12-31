#!/usr/bin/env bash
# Nightly copy of the database and uploaded photos, kept for 14 days. Cron runs it (see bootstrap-vps.sh).
# Copy ./backups to another place too: a backup on the same server does not survive losing the server.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
umask 077
mkdir -p backups
stamp=$(date -u +%Y%m%dT%H%M%SZ)

# The connection string stays inside the container's environment and out of the process list.
docker run --rm --env-file .env --network "${BACKUP_NETWORK:-kithulgala_internal}" mongo:7 bash -c '
  printf "uri: \"%s\"\n" "$MONGODB_URI" >/tmp/c.yml
  mongodump --config=/tmp/c.yml --db="$MONGODB_DB_NAME" --archive --gzip --quiet' >"backups/db-$stamp.gz.part"
[ -s "backups/db-$stamp.gz.part" ] || { echo "The database backup is empty" >&2; exit 1; }
mv "backups/db-$stamp.gz.part" "backups/db-$stamp.gz"

docker run --rm -v "${UPLOADS_VOLUME:-kithulgala_uploads}:/u:ro" redis:7-alpine tar -czf - -C /u . >"backups/uploads-$stamp.tgz.part"
mv "backups/uploads-$stamp.tgz.part" "backups/uploads-$stamp.tgz"

find backups -type f -mtime +14 -delete
echo "Saved backups/db-$stamp.gz and backups/uploads-$stamp.tgz"
