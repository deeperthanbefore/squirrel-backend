# Docker 部署指南

## 快速开始

### 方式一：使用 Docker Compose（推荐）

1. **构建并启动容器**
```bash
cd trading_bot
docker-compose up -d
```

2. **查看日志**
```bash
docker-compose logs -f
```

3. **停止容器**
```bash
docker-compose down
```

4. **重启容器**
```bash
docker-compose restart
```

### 方式二：使用 Docker 命令

1. **构建镜像**
```bash
cd trading_bot
docker build -t trading-bot:latest .
```

2. **运行容器**
```bash
docker run -d \
  --name trading-bot \
  -p 8006:8006 \
  -v $(pwd)/logs:/app/logs \
  -v $(pwd)/config.yaml:/app/config.yaml \
  -e TZ=Asia/Shanghai \
  --restart unless-stopped \
  trading-bot:latest
```

3. **查看日志**
```bash
docker logs -f trading-bot
```

4. **停止容器**
```bash
docker stop trading-bot
```

5. **删除容器**
```bash
docker rm trading-bot
```

## 配置说明

### 端口映射
- 默认端口：`8006`
- 可以在 `docker-compose.yml` 中修改端口映射：
  ```yaml
  ports:
    - "自定义端口:8006"
  ```

### 数据持久化
项目使用 Volume 挂载以下目录：
- `./logs:/app/logs` - 日志文件持久化到宿主机
- `./config.yaml:/app/config.yaml` - 配置文件可在宿主机修改

### 环境变量
- `TZ=Asia/Shanghai` - 设置时区为上海（东八区）

## 健康检查

容器内置健康检查，每 30 秒检查一次服务状态：
```bash
# 查看健康状态
docker ps
# 或
docker inspect trading-bot | grep -A 10 Health
```

## 常用命令

### 查看容器状态
```bash
docker ps -a | grep trading-bot
```

### 进入容器
```bash
docker exec -it trading-bot bash
```

### 查看实时日志
```bash
# Docker Compose
docker-compose logs -f

# Docker
docker logs -f trading-bot
```

### 更新镜像
```bash
# 停止并删除旧容器
docker-compose down

# 重新构建镜像
docker-compose build --no-cache

# 启动新容器
docker-compose up -d
```

### 清理未使用的镜像
```bash
docker image prune -a
```

## 生产环境部署建议

1. **使用环境变量管理敏感配置**
   - 不要将 API 密钥硬编码在配置文件中
   - 使用 Docker secrets 或环境变量传递

2. **配置日志轮转**
   - 限制日志文件大小，避免磁盘占满
   - 可以使用 Docker 的日志驱动配置

3. **监控和告警**
   - 配置容器监控（如 Prometheus + Grafana）
   - 设置健康检查失败告警

4. **备份策略**
   - 定期备份日志目录
   - 备份配置文件

5. **资源限制**
   在 `docker-compose.yml` 中添加资源限制：
   ```yaml
   services:
     trading-bot:
       deploy:
         resources:
           limits:
             cpus: '2'
             memory: 2G
           reservations:
             cpus: '1'
             memory: 1G
   ```

## 故障排查

### 容器无法启动
```bash
# 查看详细日志
docker logs trading-bot

# 检查配置文件
docker exec trading-bot cat /app/config.yaml
```

### 端口被占用
```bash
# 查看端口占用
netstat -tulpn | grep 8006

# 修改 docker-compose.yml 中的端口映射
```

### 权限问题
```bash
# 确保日志目录有写权限
chmod -R 755 logs/
```

## API 访问

容器启动后，可以通过以下地址访问 API：
- 健康检查：`http://localhost:8006/health`
- API 文档：`http://localhost:8006/docs`
- 启动策略：`http://localhost:8006/api/strategy/start`

## 注意事项

1. 首次运行前，请确保 `config.yaml` 配置正确
2. 日志文件会持久化到宿主机的 `logs` 目录
3. 容器会自动重启（除非手动停止）
4. 建议在生产环境使用反向代理（如 Nginx）
