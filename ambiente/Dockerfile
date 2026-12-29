# Container do agente. Traz as dependências do serviço já instaladas, porque a rede dele só
# alcança a API do modelo: dependência nova é decisão da Patricia, não do agente.
FROM node:26-slim AS node
ARG CLAUDE_CODE_VERSION
RUN npm install --global --ignore-scripts --no-audit --no-fund "@anthropic-ai/claude-code@${CLAUDE_CODE_VERSION}" \
 && node /usr/local/lib/node_modules/@anthropic-ai/claude-code/install.cjs
WORKDIR /
COPY --from=service frontend/package.json frontend/package-lock.json /
RUN npm ci --ignore-scripts --no-audit --no-fund

FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends git libatomic1 ripgrep && rm -rf /var/lib/apt/lists/*
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
COPY --from=node /usr/local/bin/claude /usr/local/bin/claude
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && claude --version
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv
COPY --from=service backend/pyproject.toml backend/uv.lock /opt/service/
RUN cd /opt/service && UV_PROJECT_ENVIRONMENT=/opt/venv UV_LINK_MODE=copy uv sync --locked --no-build --no-cache
# Node procura node_modules subindo as pastas, então a raiz atende a /work/frontend.
COPY --from=node /node_modules /node_modules
RUN ln -s /work/contract /contract

# Pertencem ao root e o agente não é root: ele não consegue alterar as próprias travas.
COPY travas/managed-settings.json /etc/claude-code/managed-settings.json
COPY travas /opt/fabrica
RUN chmod -R a+rX,go-w /opt/fabrica /etc/claude-code

ENV PATH=/opt/venv/bin:/node_modules/.bin:$PATH PYTHONPATH=/work/backend/src PYTHONDONTWRITEBYTECODE=1 \
    HOME=/home/agent DISABLE_AUTOUPDATER=1 CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1
WORKDIR /work
# compose.yaml troca pelo usuário de quem executa.
USER 1000:1000
ENTRYPOINT ["/bin/sh", "/opt/fabrica/run-agent.sh"]
