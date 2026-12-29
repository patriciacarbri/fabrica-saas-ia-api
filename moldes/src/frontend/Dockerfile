FROM node:26-slim
# Tools keep temporary files in the home directory, which must exist for any user id.
ENV npm_config_update_notifier=false HOME=/tmp
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund && mkdir -p node_modules/.vite
COPY index.html tsconfig.json vite.config.ts eslint.config.js ./
COPY src ./src
# Vite writes here. The container runs with the id of whoever starts it, so any user may write.
RUN chmod a+rwx . node_modules/.vite
USER node
CMD ["npm", "run", "dev"]
