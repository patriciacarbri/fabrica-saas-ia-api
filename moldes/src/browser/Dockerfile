# A versão precisa ser igual à de package.json, porque a imagem traz os navegadores dela.
FROM mcr.microsoft.com/playwright:v1.66.1-noble
WORKDIR /browser
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY playwright.config.ts ./
COPY tests ./tests
USER pwuser
CMD ["npx", "playwright", "test"]
