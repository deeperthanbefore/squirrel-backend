# 量化交易系统 API 文档

## 基本信息

- 基础URL: `http://localhost:8006`
- 数据格式: JSON
- 字符编码: UTF-8

## 通用说明

### 用户和策略标识
- `user_id`: 用户ID，int类型
- `strategy_id`: 策略ID，int类型
- 引擎唯一标识: `{user_id}_{strategy_id}`

### 交易所类型
| 值 | 说明 |
|---|---|
| okx | OKX交易所 |
| binance | 币安交易所 |
| htx | 火币交易所 |
| gate | Gate.io交易所 |

### 策略类型
| 值 | 说明 |
|---|---|
| loop | 循环单，平仓后继续下一轮 |
| single | 单次单，平仓后结束 |

### 系统状态
| 值 | 说明 |
|---|---|
| stopped | 已停止 |
| paused | 已暂停 |
| waiting_entry | 等待建仓 |
| waiting_profit | 等待止盈/补仓 |

---

## 交易逻辑说明

### 订单类型
所有订单均为**市价单**，条件满足时立即成交，不使用限价单或条件单。

### 追踪回调机制

系统采用"触发 + 追踪 + 回调"的机制：
1. 价格达到**触发条件**后，开始追踪最高价/最低价
2. 从最高价/最低价**回调**指定比例后，执行市价单

**重要：触发条件 = 目标比例 + 回调比例**

### 各场景触发逻辑

| 场景 | 触发条件 | 追踪 | 执行条件 | 执行操作 |
|------|---------|------|---------|---------|
| **首次建仓** | 无 | 无 | 立即执行 | 市价买入 |
| **循环建仓(drop=0)** | 涨幅 ≥ `cycle_entry_callback` | 无 | 立即执行 | 市价买入 |
| **循环建仓(drop>0)** | 跌幅 ≥ `cycle_entry_drop + cycle_entry_callback` | 追踪最低价 | 反弹 ≥ `cycle_entry_callback` | 市价买入 |
| **止盈** | 涨幅 ≥ `take_profit_ratio + down_adjust_ratio` | 追踪最高价 | 回调 ≥ `down_adjust_ratio` | 市价卖出 |
| **补仓** | 跌幅 ≥ `add_position_drop_list[i] + up_adjust_ratio` | 追踪最低价 | 反弹 ≥ `up_adjust_ratio` | 市价买入 |

### 参数示例（默认值）

| 参数 | 默认值 | 说明 |
|------|--------|------|
| take_profit_ratio | 0.015 (1.5%) | 止盈比例 |
| down_adjust_ratio | 0.001 (0.1%) | 止盈回调 |
| **止盈触发** | **1.6%** | 涨幅达到1.6%开始追踪最高价 |
| add_position_drop_list[0] | 0.03 (3%) | 第一次补仓跌幅 |
| up_adjust_ratio | 0.005 (0.5%) | 补仓反弹 |
| **第一次补仓触发** | **3.5%** | 跌幅达到3.5%开始追踪最低价 |
| cycle_entry_drop | 0.04 (4%) | 循环入单跌幅 |
| cycle_entry_callback | 0.005 (0.5%) | 循环入单回调 |
| **循环建仓触发** | **4.5%** | 跌幅达到4.5%开始追踪最低价 |

### 止盈示例

1. 持仓均价 100 USDT
2. 价格涨到 101.6（+1.6%），开始追踪最高价
3. 价格继续涨到 105，最高价更新为 105
4. 价格回调到 104.895（从最高点跌 0.1%）
5. 触发市价卖出

### 补仓示例

1. 持仓均价 100 USDT
2. 价格跌到 96.5（-3.5%），开始追踪最低价
3. 价格继续跌到 95，最低价更新为 95
4. 价格反弹到 95.475（从最低点涨 0.5%）
5. 触发市价买入补仓

---

## 接口列表

### 1. 启动策略

**POST** `/api/strategy/start`

启动新策略或恢复已暂停的策略。

#### 请求参数

```json
{
  "config": {
    "user_id": 123,
    "strategy_id": 456,
    "exchange": "okx",
    "symbol": "BTC/USDT",
    "first_position": 100.0,
    "position_multiplier": 2.0,
    "max_add_position_times": 10,
    "add_position_drop_list": [0.03, 0.06, 0.09, 0.12, 0.15],
    "up_adjust_ratio": 0.005,
    "take_profit_ratio": 0.015,
    "down_adjust_ratio": 0.001,
    "max_cycle_times": 10,
    "strategy_type": "loop",
    "stop_buy_drop_ratio": 0.3,
    "cycle_entry_drop": 0.04,
    "cycle_entry_callback": 0.005,
    "api_key": "your-api-key",
    "api_secret": "your-api-secret",
    "passphrase": "your-passphrase",
    "sandbox": false,
    "profit_points_ratio": 0.3
  },
  "state": null
}
```

#### config 参数说明

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|---|---|---|---|---|
| user_id | int | 是 | - | 用户ID |
| strategy_id | int | 是 | - | 策略ID |
| exchange | string | 是 | - | 交易所(okx/binance/htx/gate) |
| symbol | string | 是 | - | 交易对，如 BTC/USDT |
| first_position | float | 是 | - | 首单仓位(USDT) |
| position_multiplier | float | 否 | 2.0 | 补仓倍数 |
| max_add_position_times | int | 否 | 10 | 最大补仓次数 |
| add_position_drop_list | float[] | 否 | [0.03...0.30] | 补仓跌幅列表 |
| up_adjust_ratio | float | 否 | 0.005 | 上调比例(回调买入) |
| take_profit_ratio | float | 否 | 0.015 | 止盈比例(1.5%) |
| down_adjust_ratio | float | 否 | 0.001 | 下调比例(回调卖出) |
| max_cycle_times | int | 否 | 10 | 最大循环次数 |
| strategy_type | string | 否 | loop | 策略类型(loop/single) |
| stop_buy_drop_ratio | float | 否 | 0.3 | 停止买入跌幅(30%) |
| cycle_entry_drop | float | 否 | 0.04 | 循环入单跌幅 |
| cycle_entry_callback | float | 否 | 0.005 | 循环入单回调 |
| api_key | string | 是 | - | 交易所API Key |
| api_secret | string | 是 | - | 交易所API Secret |
| passphrase | string | 否 | null | OKX密码(仅OKX需要) |
| sandbox | bool | 否 | false | 是否使用测试网 |
| profit_points_ratio | float | 否 | 0.3 | 盈利所需积分比例 |

#### state 参数说明（恢复策略时传入）

| 参数 | 类型 | 说明 |
|---|---|---|
| status | string | 当前状态 |
| is_paused | bool | 是否暂停 |
| is_add_paused | bool | 是否暂停补仓 |
| current_cycle | int | 当前循环次数 |
| current_add_position_times | int | 当前补仓次数 |
| initial_price | float | 初始价格 |
| avg_position_price | float | 持仓均价 |
| total_position_amount | float | 总持仓数量 |
| total_position_cost | float | 总持仓成本 |
| last_position_amount | float | 上次仓位数量 |
| highest_price | float | 最高价（用于止盈判断） |
| lowest_price | float | 最低价（用于补仓判断） |
| pending_order_id | string | 当前挂单ID |

#### 响应

```json
{
  "success": true,
  "message": "策略已启动",
  "user_id": 123,
  "strategy_id": 456
}
```

---

### 2. 停止策略

**POST** `/api/strategy/stop`

停止策略运行，返回当前状态供保存。

#### 请求参数

```json
{
  "user_id": 123,
  "strategy_id": 456
}
```

#### 响应

```json
{
  "success": true,
  "user_id": 123,
  "strategy_id": 456,
  "state": {
    "status": "stopped",
    "is_paused": false,
    "is_add_paused": false,
    "current_cycle": 2,
    "current_add_position_times": 1,
    "initial_price": 95000.0,
    "avg_position_price": 94500.0,
    "total_position_amount": 0.003,
    "total_position_cost": 283.5,
    "last_position_amount": 0.002
  },
  "latest_price": 95200.0,
  "message": "策略已停止，请保存state用于恢复"
}
```

---

### 3. 暂停策略

**POST** `/api/strategy/pause`

暂停策略，会撤销所有挂单。

#### 请求参数

```json
{
  "user_id": 123,
  "strategy_id": 456
}
```

#### 响应

```json
{
  "success": true,
  "user_id": 123,
  "strategy_id": 456,
  "state": { ... },
  "latest_price": 95200.0,
  "message": "策略已暂停"
}
```

---

### 4. 恢复策略

**POST** `/api/strategy/resume`

恢复已暂停的策略。

#### 请求参数

```json
{
  "user_id": 123,
  "strategy_id": 456
}
```

#### 响应

```json
{
  "success": true,
  "message": "策略已恢复",
  "user_id": 123,
  "strategy_id": 456
}
```

---

### 5. 获取策略状态

**POST** `/api/strategy/status`

获取单个策略的详细状态。

#### 请求参数

```json
{
  "user_id": 123,
  "strategy_id": 456
}
```

#### 响应

```json
{
  "success": true,
  "user_id": 123,
  "strategy_id": 456,
  "state": {
    "status": "waiting_profit",
    "is_paused": false,
    "is_add_paused": false,
    "current_cycle": 0,
    "current_add_position_times": 2,
    "initial_price": 95000.0,
    "avg_position_price": 93500.0,
    "total_position_amount": 0.007,
    "total_position_cost": 654.5,
    "last_position_amount": 0.004
  },
  "latest_price": 94800.0
}
```

---

### 6. 获取策略列表

**GET** `/api/strategy/list?user_id={user_id}`

获取指定用户的所有运行中和暂停的策略。

#### 请求参数

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| user_id | int | 是 | 用户ID |

#### 响应

```json
{
  "success": true,
  "count": 2,
  "strategies": [
    {
      "user_id": 123,
      "strategy_id": 456,
      "exchange": "okx",
      "symbol": "BTC/USDT",
      "status": "waiting_profit",
      "total_position_cost": 654.5,
      "total_position_amount": 0.007,
      "profit": 10.1,
      "profit_ratio": 0.0154,
      "current_add_position_times": 2,
      "current_order_count": 3,
      "current_cycle": 0,
      "change_ratio": 0.0139,
      "current_price": 94800.0,
      "avg_position_price": 93500.0
    }
  ]
}
```

#### 返回字段说明

| 字段 | 类型 | 说明 |
|---|---|---|
| total_position_cost | float | 持仓总成本(USDT) |
| total_position_amount | float | 持仓总数量 |
| profit | float | 浮动盈亏(USDT) = 当前市值 - 持仓成本 |
| profit_ratio | float | 盈亏幅度 = (当前价 - 均价) / 均价 |
| current_add_position_times | int | 当前补仓次数 |
| current_order_count | int | 做单次数(已建仓则为补仓次数+1，未建仓则为0) |
| current_cycle | int | 当前循环次数(已完成平仓次数) |
| change_ratio | float | 行情24h涨跌幅(从交易所获取) |
| current_price | float | 当前价格 |
| avg_position_price | float | 持仓均价 |

---

### 7. 修改策略

**POST** `/api/strategy/modify`

修改运行中策略的参数，不可修改交易所、交易对、首单仓位。

#### 请求参数

```json
{
  "user_id": 123,
  "strategy_id": 456,
  "take_profit_ratio": 0.02,
  "max_add_position_times": 5
}
```

#### 可修改参数

- position_multiplier
- add_position_drop_list
- max_add_position_times
- up_adjust_ratio
- take_profit_ratio
- down_adjust_ratio
- strategy_type
- max_cycle_times
- stop_buy_drop_ratio
- cycle_entry_drop
- cycle_entry_callback

#### 响应

```json
{
  "success": true,
  "user_id": 123,
  "strategy_id": 456,
  "state": { ... },
  "latest_price": 94800.0,
  "message": "策略参数已修改"
}
```

---

### 8. 删除策略

**POST** `/api/strategy/delete`

删除策略，撤销挂单，持仓需用户自行处理。

#### 请求参数

```json
{
  "user_id": 123,
  "strategy_id": 456
}
```

#### 响应

```json
{
  "success": true,
  "message": "策略已删除，挂单已撤销，持仓需自行处理",
  "user_id": 123,
  "strategy_id": 456
}
```

---

### 9. 暂停补仓

**POST** `/api/strategy/pause-add`

暂停补仓操作，继续执行止盈，止盈成交后停止策略。

#### 请求参数

```json
{
  "user_id": 123,
  "strategy_id": 456
}
```

#### 响应

```json
{
  "success": true,
  "user_id": 123,
  "strategy_id": 456,
  "state": { ... },
  "latest_price": 94800.0,
  "message": "已暂停补仓，止盈操作继续执行"
}
```

---

### 10. 恢复补仓

**POST** `/api/strategy/resume-add`

恢复补仓操作。

#### 请求参数

```json
{
  "user_id": 123,
  "strategy_id": 456
}
```

#### 响应

```json
{
  "success": true,
  "user_id": 123,
  "strategy_id": 456,
  "state": { ... },
  "latest_price": 94800.0,
  "message": "已恢复补仓"
}
```

---

### 11. 一键补仓

**POST** `/api/strategy/manual-add`

立即市价补仓，按当前阶段的补仓倍数执行。

#### 请求参数

```json
{
  "user_id": 123,
  "strategy_id": 456
}
```

#### 响应

```json
{
  "success": true,
  "user_id": 123,
  "strategy_id": 456,
  "state": { ... },
  "latest_price": 94800.0,
  "message": "一键补仓成功"
}
```

#### 失败情况
- 无持仓
- 已达最大补仓次数

---

### 12. 一键平仓

**POST** `/api/strategy/manual-close`

立即市价卖出所有持仓，结束策略。

#### 请求参数

```json
{
  "user_id": 123,
  "strategy_id": 456
}
```

#### 响应

```json
{
  "success": true,
  "user_id": 123,
  "strategy_id": 456,
  "state": { ... },
  "latest_price": 94800.0,
  "message": "一键平仓成功，策略已结束"
}
```

---

### 13. 获取K线历史

**GET** `/api/strategy/klines/{user_id}/{strategy_id}?limit=100`

获取策略的K线历史数据。

#### 请求参数

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|---|---|---|---|---|
| user_id | int | 是 | - | 用户ID |
| strategy_id | int | 是 | - | 策略ID |
| limit | int | 否 | 100 | 返回数量 |

#### 响应

```json
{
  "success": true,
  "count": 100,
  "klines": [
    {
      "timestamp": 1703145600000,
      "open": 94500.0,
      "high": 94800.0,
      "low": 94400.0,
      "close": 94750.0,
      "volume": 1234.56
    }
  ]
}
```

---

### 14. 获取支持的交易所

**GET** `/api/exchanges`

#### 响应

```json
{
  "success": true,
  "exchanges": ["okx", "binance", "htx", "gate"]
}
```

---

### 15. 健康检查

**GET** `/health`

#### 响应

```json
{
  "status": "healthy",
  "active_strategies": 5
}
```

---

### 16. 查询交易所账户信息

**POST** `/api/account/info`

查询交易所账户信息，用于验证API密钥并获取账户唯一标识。确保一个用户在一个交易所只能绑定一个账号。

#### 请求参数

```json
{
  "exchange": "okx",
  "api_key": "your-api-key",
  "api_secret": "your-api-secret",
  "passphrase": "your-passphrase",
  "sandbox": false
}
```

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| exchange | string | 是 | 交易所(okx/binance/htx/gate) |
| api_key | string | 是 | 交易所API Key |
| api_secret | string | 是 | 交易所API Secret |
| passphrase | string | 否 | OKX密码(仅OKX需要) |
| sandbox | bool | 否 | 是否使用测试网，默认false |

#### 响应

```json
{
  "success": true,
  "exchange": "okx",
  "account_info": {
    "uid": "123456789",
    "main_uid": "123456789",
    "account_level": "1",
    "label": "my-api"
  }
}
```

#### 各交易所返回字段

**OKX:**
| 字段 | 说明 |
|---|---|
| uid | 用户ID |
| main_uid | 主账户ID |
| account_level | 账户等级 |
| label | API标签 |

**Binance:**
| 字段 | 说明 |
|---|---|
| uid | 用户ID |
| ip_restrict | IP限制 |
| create_time | 创建时间 |
| enable_spot_and_margin_trading | 是否启用现货交易 |

**HTX:**
| 字段 | 说明 |
|---|---|
| uid | 用户ID |

**Gate:**
| 字段 | 说明 |
|---|---|
| uid | 用户ID |
| tier | 账户等级 |

#### 错误响应

- 401: API认证失败
- 400: 交易所错误或无法获取账户信息
- 500: 服务器内部错误

---

## 错误响应

所有接口在出错时返回：

```json
{
  "detail": "错误信息"
}
```

常见错误码：
- 400: 请求参数错误或操作失败
- 404: 策略不存在

---

## 策略自动暂停场景

以下情况策略会自动暂停并通知后端：

1. **积分不足**: 止盈挂单前检查用户积分，如果积分 < 预期利润 × profit_points_ratio，暂停策略
2. **跌幅过大**: 持仓跌幅达到 stop_buy_drop_ratio 时暂停策略
3. **K线获取失败**: 连续5次获取K线失败，暂停策略

自动暂停时会：
- 撤销所有挂单
- 调用后端 `/api/v1/user/strategy/update_position_data` 接口同步状态

---

## 配置文件

后端API地址在 `config.yaml` 中配置：

```yaml
backend:
  base_url: "https://backend-production-49e7.up.railway.app"
  get_points_endpoint: "api/v1/user/assets/points"
  update_position_endpoint: "api/v1/user/strategy/update_position_data"
  timeout: 10
  sync_interval: 60
```

---

## 后端回调接口

交易系统会在以下时机调用后端接口同步数据：

### 调用时机

1. **订单成交时** - 建仓/补仓/止盈成交后立即同步
2. **定时同步** - 每60秒同步一次运行状态
3. **策略暂停时** - 积分不足/跌幅过大/K线失败等导致暂停
4. **策略停止时** - 手动停止或策略结束

### 接口: POST `/api/v1/user/strategy/update_position_data`

#### 请求体

```json
{
  "user_id": 123,
  "strategy_id": 456,
  "strategy_status": 1,
  "status": "waiting_profit",
  "is_paused": false,
  "is_add_paused": false,
  "profit_loss": 10.5,
  "change_percent": 0.012,
  "profit_loss_percent": 0.0105,
  "initial_price": 20000.0,
  "current_cycle": 1,
  "current_add_position_times": 2,
  "current_order_count": 3,
  "avg_position_price": 20010.0,
  "total_position_amount": 0.5,
  "total_position_cost": 1000.5,
  "last_position_amount": 0.2,
  "highest_price": 20500.0,
  "lowest_price": 19800.0,
  "pending_order_id": "order123456",
  "detail_order_id": "order-123456",
  "detail_trade_type": 0,
  "detail_amount": 500.0,
  "detail_quantity": 0.25,
  "detail_average_price": 20000.0,
  "detail_trade_status": 0,
  "detail_profit_loss": 5.2
}
```

#### 参数说明

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| user_id | int | 是 | 用户ID |
| strategy_id | int | 是 | 策略ID |
| strategy_status | int | 否 | 策略状态: 0->暂停中; 1->已启用; 2->已结束 |
| status | string | 否 | 当前状态(AI服务内部状态) |
| is_paused | boolean | 否 | 是否暂停 |
| is_add_paused | boolean | 否 | 是否暂停补仓 |
| profit_loss | float | 否 | 当前持仓浮动盈亏(USDT)，每次循环后重置 |
| change_percent | float | 否 | 行情24h涨跌幅(小数形式，如0.012表示1.2%) |
| profit_loss_percent | float | 否 | 持仓盈亏幅度(小数形式) = (当前价-均价)/均价 |
| initial_price | float | 否 | 初始建仓价格 |
| current_cycle | int | 否 | 当前循环次数 |
| current_add_position_times | int | 否 | 当前补仓次数 |
| current_order_count | int | 否 | 做单次数(已建仓则为补仓次数+1，未建仓则为0) |
| avg_position_price | float | 否 | 持仓均价 |
| total_position_amount | float | 否 | 总持仓数量 |
| total_position_cost | float | 否 | 总持仓成本 |
| last_position_amount | float | 否 | 上次仓位数量 |
| highest_price | float | 否 | 最高价格 |
| lowest_price | float | 否 | 最低价格 |
| pending_order_id | string | 否 | 挂单ID |
| detail_order_id | string | 否 | 订单ID（有订单成交时传入） |
| detail_trade_type | int | 否 | 交易类型: 0->买入; 1->卖出 |
| detail_amount | float | 否 | 交易总额 |
| detail_quantity | float | 否 | 交易总量 |
| detail_average_price | float | 否 | 交易均价 |
| detail_trade_status | int | 否 | 交易状态: 0->交易完成; 1->订单异常 |
| detail_profit_loss | float | 否 | 本次卖单的实际盈利金额(仅卖出时传入) |
| msg | string | 否 | 消息（如挂单失败时的交易所返回信息） |

#### 响应

```json
{
  "code": 200,
  "message": "持仓数据更新成功",
  "data": ""
}
```


---

## 系统重启恢复流程

交易系统启动时会自动从后端恢复之前运行中/暂停中的策略：

1. 系统启动时调用 `GET /api/v1/user/strategy/ai/strategies` 获取所有待恢复策略
2. 对每个策略，使用 `config` 创建 TradingEngine，使用 `state` 恢复状态
3. 后台启动所有策略，继续之前的交易逻辑
4. 运行中每60秒调用 `POST /api/v1/user/strategy/update_position_data` 同步状态
5. 系统关闭前，同步所有策略状态到后端
