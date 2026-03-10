# 多阶段构建 - 构建阶段
FROM node:20-alpine AS builder

# 接收构建参数
ARG VITE_API_URL

# 设置工作目录
WORKDIR /app

# 复制 package 文件
COPY package*.json ./

# 安装依赖
RUN npm ci

# 复制源代码
COPY . .

# 设置环境变量供 Vite 构建使用
ENV VITE_API_URL=$VITE_API_URL

# 构建应用
RUN npm run build

# 生产阶段 - 使用 nginx 提供静态文件
FROM nginx:alpine

# 安装 curl 用于健康检查，安装 tzdata 用于时区设置
RUN apk add --no-cache curl tzdata

# 复制自定义 nginx 配置
COPY nginx.conf /etc/nginx/conf.d/default.conf

# 从构建阶段复制构建产物
COPY --from=builder /app/dist /usr/share/nginx/html

# 暴露端口
EXPOSE 80

# 启动 nginx
CMD ["nginx", "-g", "daemon off;"]
