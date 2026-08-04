# AI Chat App — Web 形态镜像（多阶段）
# 阶段 1：Expo web 静态导出（EXPO_PUBLIC_API_URL 构建时注入，写入 JS 供浏览器解析）
# 阶段 2：nginx 托管静态产物（轻量生产形态，非 dev server）
FROM node:24-alpine AS build
WORKDIR /app

# 先装依赖（利用 Docker 层缓存）
COPY package.json package-lock.json ./
RUN npm ci

# 复制源码并导出 web 静态产物
COPY . .
ARG EXPO_PUBLIC_API_URL=http://localhost:8765
ENV EXPO_PUBLIC_API_URL=$EXPO_PUBLIC_API_URL
RUN npx expo export --platform web

# 运行阶段
FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
