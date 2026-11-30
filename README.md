# Conexão Comunitária — Feira de Santana (BA)

Plataforma colaborativa para articulação de entidades voluntárias e sociais que atuam no combate à insegurança alimentar em **Feira de Santana - BA**.

## Principais Funcionalidades

- **Cadastro Institucional com Proteção LGPD**: registro apenas de dados básicos das iniciativas (voluntárias ou não), alimentos distribuídos e canais institucionais públicos — bloqueando automaticamente a inclusão acidental de CPFs em campos públicos.
- **Mapa Interativo de Cobertura Territorial (Leaflet + OpenStreetMap)**:
  - **Locais Assistidos** (verde)
  - **Alerta de Sobreposição (+1 entidade no mesmo turno)** (âmbar)
  - **Cobertura Parcial / Alta Demanda** (laranja)
  - **Regiões Desassistidas / Precisam de Assistência** (vermelho com destaque visual)
- **Motor Híbrido de Agendas (Recorrente Semanal + Datas Específicas)**:
  - Permite que **uma mesma entidade atenda múltiplos locais num mesmo turno** (como rotas de sopão e mingau).
  - Detecta sobreposições entre diferentes entidades (Semanal × Semanal, Pontual × Semanal, Semanal × Pontual futura e Pontual × Pontual na mesma data) emitindo **alerta solidário em tempo real via HTMX** e sugerindo locais desassistidos — **sem bloquear o voluntariado**.
- **Matriz de Turnos por Local**: visualização clara de vagas livres e ocupadas (Manhã, Tarde, Noite e Madrugada × Segunda a Domingo), ideal para organizar 1 entidade por turno em UPAs e Hospitais Públicos.
- **Gestão Administrativa Dupla**: Painel Gestor moderno integrado ao site (com marcação de latitude/longitude clicando no mapa) + Django Admin customizado em português, restritos exclusivamente à equipe administrativa (`is_staff`).

## Stack Tecnológica

- **Backend**: Python 3.14 + Django 6.1.2 + Gunicorn + WhiteNoise + Psycopg 3
- **Banco de Dados**: PostgreSQL (conectando ao container PostgreSQL em Docker na VM)
- **Frontend**: Django Templates + Tailwind CSS v4 (`@tailwindcss/cli`) + HTMX 2 + Leaflet 1.9
- **Testes**: `pytest` + `pytest-django` + `pytest-xdist`
- **Infraestrutura / Deploy**: Docker multi-stage + Kubernetes (`K3s`, NodePort `30094`) + Host Nginx TLS (`https://ccomunitaria.gabrielcjr.website`)

## Execução Local

```bash
# 1. Ativar ambiente virtual e instalar dependências
source .venv/bin/activate
pip install -r requirements.txt
npm install && npm run build:css

# 2. Configurar variáveis de ambiente (.env)
cp .env.sample .env

# 3. Aplicar migrações, carregar dados demonstrativos de Feira de Santana e criar admin
python manage.py migrate
python manage.py seed_feira
python manage.py createsuperuser

# 4. Iniciar servidor
python manage.py runserver 0.0.0.0:8000
```

## Executando os Testes Automatizados

```bash
pytest
```

## Deploy na Máquina Virtual (K3s + PostgreSQL em Docker no Host)

Na VM Oracle, com o container PostgreSQL já rodando em Docker:

```bash
chmod +x scripts/deploy_vm.sh
./scripts/deploy_vm.sh <NOME_DO_CONTAINER_POSTGRES> [USUARIO_ADMIN_PG]
```

O script cria automaticamente o banco `conexao_comunitaria` no container Postgres existente, compila a imagem de produção (Tailwind v4 + Gunicorn + WhiteNoise), importa no `k3s`, aplica `k8s/conexao.yaml` (namespace `conexao`, `NodePort 30094`) e valida o endpoint `/healthz/`.
