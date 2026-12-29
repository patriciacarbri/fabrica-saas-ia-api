FROM node:26-slim
ENV npm_config_update_notifier=false
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund && mkdir -p node_modules/.vite && chown node node_modules/.vite /app
COPY . .
USER node
CMD ["npm", "run", "dev"]
