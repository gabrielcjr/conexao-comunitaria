#!/bin/sh
set -e

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
    echo "==> Executando migrações do banco de dados..."
    python manage.py migrate --noinput
fi

if [ "${SEED_ON_BOOT:-false}" = "true" ]; then
    echo "==> Verificando carga inicial (seed_feira)..."
    python manage.py seed_feira
fi

exec "$@"
