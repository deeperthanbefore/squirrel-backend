# 量化交易系统

基于马丁格尔策略的自动化交易系统，支持 OKX、Binance、HTX、Gate 交易所。

## 功能特性

- ✅ 支持多交易所（OKX、Binance、HTX、Gate）
- ✅ 马丁格尔策略（补仓、止盈、循环）
- ✅ 市价单交易（无需等待挂单成交）
- ✅ 多用户多策略并发运行
- ✅ 策略状态持久化和恢复
- ✅ 一键补仓/平仓
- ✅ 积分系统集成
- ✅ 完整的日志记录
- ✅ Docker 容器化部署

## 安装

### 方式一：本地安装

```bash
cd trading_bot
pip install -r requirements.txt
```

### 方式二：Docker 部署（推荐）

```bash
cd trading_bot
docker-compose up -d
```

详细的 Docker 部署说明请查看 [DOCKER_README.md](DOCKER_README.md)

## 启动

### 本地启动

```bash
python main.py
```

服务将在 http://localhost:8006 启动

### 访问 API 文档

- Swagger UI: http://localhost:8006/docs
- ReDoc: http://localhost:8006/redoc
- 健康检查: http://localhost:8006/health

## 主要 API 接口

### 策略管理

#### 启动/恢复策略
```
POST /api/strategy/start
```

请求示例：
```json
{
  "config": {
    "user_id": 1,
    "strategy_id": 100,
    "exchange": "okx",
    "symbol": "BTC/USDT",
    "first_position": 10.0,
    "position_multiplier": 2.0,
    "max_add_position_times": 10,
    "add_position_drop_list": [0.03, 0.06, 0.09, 0.12, 0.15, 0.18, 0.21, 0.24, 0.27, 0.30],
    "up_adjust_ratio": 0.005,
    "take_profit_ratio": 0.015,
    "down_adjust_ratio": 0.001,
    "strategy_type": "loop",
    "max_cycle_times": 10,
    "stop_buy_drop_ratio": 0.3,
    "cycle_entry_drop": 0.04,
    "cycle_entry_callback": 0.005,
    "profit_points_ratio": 0.5,
    "api_key": "your_api_key",
    "api_secret": "your_api_secret",
    "passphrase": "your_passphrase",
    "sandbox": false
  },
  "state": null
}
```

#### 其他策略接口
- `POST /api/strategy/stop` - 停止策略
- `POST /api/strategy/pause` - 暂停策略
- `POST /api/strategy/resume` - 恢复策略
- `POST /api/strategy/status` - 获取策略状态
- `GET /api/strategy/list?user_id={user_id}` - 获取策略列表
- `POST /api/strategy/modify` - 修改策略参数
- `POST /api/strategy/delete` - 删除策略

### 手动操作

- `POST /api/strategy/pause-add` - 暂停补仓
- `POST /api/strategy/resume-add` - 恢复补仓
- `POST /api/strategy/manual-add` - 一键补仓
- `POST /api/strategy/manual-close` - 一键平仓

### 账户查询

- `POST /api/account/balance` - 查询账户余额
- `POST /api/account/info` - 查询账户信息

### 其他接口

- `GET /api/strategy/klines/{user_id}/{strategy_id}` - 获取 K 线历史
- `GET /api/exchanges` - 获取支持的交易所列表
- `GET /health` - 健康检查

## 配置说明

### config.yaml

```yaml
backend:
  base_url: "https://your-backend-url.com"
  update_position_endpoint: "api/v1/user/strategy/update_position_data"
  get_points_endpoint: "api/v1/user/points"
  get_running_strategies_endpoint: "api/v1/user/strategy/ai/strategies"
  timeout: 10
  sync_interval: 60
```

## 参数说明

### 策略配置参数

| 参数 | 类型 | 说明 | 示例 |
|------|------|------|------|
| user_id | int | 用户ID | 1 |
| strategy_id | int | 策略ID | 100 |
| exchange | string | 交易所 | "okx", "binance", "htx", "gate" |
| symbol | string | 交易对 | "BTC/USDT" |
| first_position | float | 首单仓位(USDT) | 10.0 |
| position_multiplier | float | 补仓倍数 | 2.0 |
| max_add_position_times | int | 最大补仓次数 | 10 |
| add_position_drop_list | array | 补仓跌幅列表(小数) | [0.03, 0.06, ...] |
| up_adjust_ratio | float | 上调比例(回调) | 0.005 (0.5%) |
| take_profit_ratio | float | 止盈比例 | 0.015 (1.5%) |
| down_adjust_ratio | float | 下调比例 | 0.001 (0.1%) |
| strategy_type | string | 策略类型 | "single", "loop" |
| max_cycle_times | int | 最大循环次数 | 10 |
| stop_buy_drop_ratio | float | 停止买入跌幅 | 0.3 (30%) |
| cycle_entry_drop | float | 循环入单跌幅 | 0.04 (4%) |
| cycle_entry_callback | float | 循环入单回调 | 0.005 (0.5%) |
| profit_points_ratio | float | 盈利积分比例 | 0.5 (50%) |
| sandbox | bool | 是否测试网 | false |

**注意：所有比例参数使用小数形式（0.03 = 3%），不是百分比**

## 日志

日志文件按用户和策略分类存储：
```
logs/
  └── {user_id}/
      └── {exchange}/
          └── {symbol}_{strategy_id}.log
```

## 开发

### 项目结构

```
trading_bot/
├── main.py              # FastAPI 主程序
├── trading_engine.py    # 交易引擎核心逻辑
├── exchange_client.py   # 交易所客户端封装
├── models.py            # 数据模型定义
├── config.yaml          # 配置文件
├── requirements.txt     # Python 依赖
├── Dockerfile           # Docker 镜像构建
├── docker-compose.yml   # Docker Compose 配置
└── logs/                # 日志目录
```

### 技术栈

- FastAPI - Web 框架
- CCXT - 交易所 API 封装
- Pydantic - 数据验证
- aiohttp - 异步 HTTP 客户端
- uvicorn - ASGI 服务器

## 注意事项

1. **API 密钥安全**：不要将 API 密钥硬编码或提交到代码仓库
2. **测试网测试**：建议先在测试网环境测试策略
3. **风险控制**：合理设置止损和仓位管理参数
4. **日志监控**：定期检查日志文件，及时发现问题
5. **资金安全**：建议使用子账户或限制 API 权限

## 许可证

MIT License
