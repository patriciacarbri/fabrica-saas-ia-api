FROM node:26-slim
# Tools keep temporary files in the home directory, which must exist for any user id.
ENV npm_config_update_notifier=false HOME=/tmp
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund && mkdir -p node_modules/.vite
COPY index.html tsconfig.json vite.config.ts eslint.config.js knip.json ./
COPY src ./src
# Vite writes here. The container runs with the id of whoever starts it, set in compose.yaml.
ARG HOST_UID=1000 HOST_GID=1000
RUN chown "$HOST_UID:$HOST_GID" . node_modules/.vite
USER $HOST_UID:$HOST_GID
CMD ["npm", "run", "dev"]
