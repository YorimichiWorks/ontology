FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# Vite はビルド時に VITE_* を埋め込むため、ビルド引数で渡す。
ARG VITE_API_BASE_URL
ARG VITE_GOOGLE_CLIENT_ID
ARG VITE_GOOGLE_API_KEY
ENV VITE_API_MODE=real \
    VITE_AUTH_MODE=google \
    VITE_API_BASE_URL=${VITE_API_BASE_URL} \
    VITE_GOOGLE_CLIENT_ID=${VITE_GOOGLE_CLIENT_ID} \
    VITE_GOOGLE_API_KEY=${VITE_GOOGLE_API_KEY}
RUN npm run build

FROM nginx:1.29-alpine
# Cloud Run は PORT 環境変数のポートで待ち受ける。テンプレートは起動時に展開される。
# API_ORIGIN は CSP の connect-src に入る。実行時の環境変数で上書きできる。
ARG VITE_API_BASE_URL
ENV PORT=8080 \
    API_ORIGIN=${VITE_API_BASE_URL}
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
