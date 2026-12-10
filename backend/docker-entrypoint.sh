#!/bin/sh
set -eu
if [ "${MIGRATE_LOCAL_DB:-}" = "yes" ]; then
    if [ "$DB_HOST" != "db" ] || [ "$DB_NAME" != "misala_stage12_local" ]; then
        echo "Local migrations require the Stage 1/2 Compose database." >&2
        exit 1
    fi
    python manage.py migrate --noinput
fi
python manage.py collectstatic --noinput
exec "$@"
