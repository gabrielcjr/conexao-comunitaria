#!/usr/bin/env bash
# ==============================================================================
# Deploy Automatizado na VM Oracle (K3s + PostgreSQL em Docker no Host + Nginx)
# Uso na VM: ./scripts/deploy_vm.sh <NOME_CONTAINER_POSTGRES> [USUARIO_ADMIN_PG]
# ==============================================================================
set -euo pipefail

PG_CONTAINER="${1:-}"
PG_SUPERUSER="${2:-postgres}"
DB_NAME="${POSTGRES_DB:-conexao_comunitaria}"
DB_USER="${POSTGRES_USER:-conexao}"
DB_PASS="${POSTGRES_PASSWORD:-}"
IMAGE_TAG="gacarneirojrx/conexao-comunitaria:latest"

if [ -z "$PG_CONTAINER" ]; then
    echo "Uso: $0 <nome_do_container_postgres_docker> [usuario_superuser_pg]"
    echo "Containers Postgres em execução:"
    docker ps --filter "ancestor=postgres" --format "  - {{.Names}} ({{.Image}})" || true
    exit 1
fi

if [ -z "$DB_PASS" ]; then
    DB_PASS=$(python3 -c "import secrets; print(secrets.token_urlsafe(24))")
    echo "==> Senha gerada automaticamente para o usuário '${DB_USER}'."
fi

SECRET_KEY_VAL="${SECRET_KEY:-$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')}"

echo "==> [1/5] Criando usuário e database '${DB_NAME}' no container Docker '${PG_CONTAINER}'..."
docker exec -i "$PG_CONTAINER" psql -U "$PG_SUPERUSER" -v ON_ERROR_STOP=1 <<SQL
DO \$\$
BEGIN
   IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '${DB_USER}') THEN
      CREATE ROLE ${DB_USER} LOGIN PASSWORD '${DB_PASS}';
   ELSE
      ALTER ROLE ${DB_USER} WITH LOGIN PASSWORD '${DB_PASS}';
   END IF;
END
\$\$;
SELECT 'CREATE DATABASE ${DB_NAME} OWNER ${DB_USER}'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '${DB_NAME}')\gexec
GRANT ALL PRIVILEGES ON DATABASE ${DB_NAME} TO ${DB_USER};
\c ${DB_NAME}
GRANT ALL ON SCHEMA public TO ${DB_USER};
ALTER DATABASE ${DB_NAME} OWNER TO ${DB_USER};
SQL

PG_IP=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}' "$PG_CONTAINER" | awk '{print $1}')
echo "==> IP de rede Docker detectado para '${PG_CONTAINER}': ${PG_IP}"

echo "==> [2/5] Construindo imagem de produção '${IMAGE_TAG}'..."
docker build -t "$IMAGE_TAG" .

echo "==> [3/5] Importando imagem no containerd do K3s..."
docker save "$IMAGE_TAG" | sudo k3s ctr images import -

echo "==> [4/5] Aplicando Namespace, Secret e Deployment no K3s..."
kubectl create namespace conexao --dry-run=client -o yaml | kubectl apply -f -

kubectl -n conexao create secret generic conexao-secret \
    --from-literal=DEBUG="False" \
    --from-literal=SECRET_KEY="$SECRET_KEY_VAL" \
    --from-literal=ALLOWED_HOSTS="localhost,127.0.0.1,ccomunitaria.gabrielcjr.website" \
    --from-literal=CSRF_TRUSTED_ORIGINS="https://ccomunitaria.gabrielcjr.website" \
    --from-literal=POSTGRES_HOST="$PG_IP" \
    --from-literal=POSTGRES_PORT="5432" \
    --from-literal=POSTGRES_DB="$DB_NAME" \
    --from-literal=POSTGRES_USER="$DB_USER" \
    --from-literal=POSTGRES_PASSWORD="$DB_PASS" \
    --from-literal=CARTO_API_KEY="${CARTO_API_KEY:-}" \
    --dry-run=client -o yaml | kubectl apply -f -

kubectl apply -f k8s/conexao.yaml
kubectl -n conexao rollout restart deployment/web
kubectl -n conexao rollout status deployment/web --timeout=120s

echo "==> [5/6] Verificando healthcheck via NodePort 30094..."
curl -fsS -H "Host: localhost" http://127.0.0.1:30094/healthz/ && echo ""

if [ -d /etc/nginx/sites-available ]; then
    echo "==> [6/6] Configurando Nginx do host para https://ccomunitaria.gabrielcjr.website ..."
    sudo cp deploy/nginx.conf /etc/nginx/sites-available/ccomunitaria.gabrielcjr.website
    sudo ln -sf /etc/nginx/sites-available/ccomunitaria.gabrielcjr.website /etc/nginx/sites-enabled/ccomunitaria.gabrielcjr.website
    sudo nginx -t && sudo systemctl reload nginx
    echo "Nginx recarregado com sucesso para https://ccomunitaria.gabrielcjr.website !"
else
    echo "Deploy K3s concluído! Em produção na VM, copie deploy/nginx.conf para /etc/nginx/sites-available/ccomunitaria.gabrielcjr.website."
fi
