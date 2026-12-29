# Base da oficina: o que é preciso para construir e verificar o serviço, e nenhuma ferramenta.
# As dependências vêm instaladas: dependência nova é decisão da Patricia.
FROM node:26-slim AS node
COPY --from=service frontend/package.json frontend/package-lock.json /
RUN npm ci --ignore-scripts --no-audit --no-fund

FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends git libatomic1 ripgrep && rm -rf /var/lib/apt/lists/*
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv
COPY --from=service backend/pyproject.toml backend/uv.lock /opt/service/
RUN cd /opt/service && UV_PROJECT_ENVIRONMENT=/opt/venv UV_LINK_MODE=copy uv sync --locked --no-build --no-cache
# Node procura node_modules subindo as pastas, então a raiz atende a /work/frontend.
COPY --from=node /node_modules /node_modules
RUN ln -s /work/contract /contract

ENV PATH=/opt/venv/bin:/node_modules/.bin:$PATH PYTHONPATH=/work/backend/src PYTHONDONTWRITEBYTECODE=1 \
    HOME=/home/agent
WORKDIR /work
# Compose troca pelo usuário de quem executa.
USER 1000:1000
