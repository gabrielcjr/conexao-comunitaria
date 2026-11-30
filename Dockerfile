# Stage 1: Compilação do Tailwind CSS v4
FROM node:22-alpine AS css-builder

WORKDIR /app

COPY package*.json ./
RUN npm ci

COPY templates ./templates
COPY rede ./rede
COPY painel ./painel
COPY static ./static
RUN npm run build:css

# Stage 2: Runtime de Produção Python 3.14 + Gunicorn + WhiteNoise
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/
RUN pip install --no-cache-dir --upgrade pip setuptools wheel \
    && pip install --no-cache-dir -r requirements.txt

COPY . /app/
COPY --from=css-builder /app/static/css/output.css /app/static/css/output.css

RUN chmod +x /app/scripts/entrypoint.sh \
    && USE_SQLITE=True python manage.py collectstatic --noinput --ignore css/input.css

RUN addgroup --system --gid 1000 appgroup \
    && adduser --system --uid 1000 --gid 1000 appuser \
    && chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:8000/healthz/ || exit 1

ENTRYPOINT ["/app/scripts/entrypoint.sh"]
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--timeout", "60", "conexao.wsgi:application"]
