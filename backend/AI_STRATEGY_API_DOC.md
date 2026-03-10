# AI 策略服务回调接口文档

## 基本信息

- 基础URL: `http://localhost:8006` (根据实际部署地址调整)
- 数据格式: JSON
- 字符编码: UTF-8

## 接口列表

### 1. 更新持仓数据

**POST** `/api/v1/user/strategy/update_position_data`

更新用户策略的持仓数据，包括仓位信息和交易明细，以及策略状态。此接口供 AI 策略服务回调使用，用于同步策略运行时的实时数据。

#### 请求参数

```json
{
  "user_id": 123,
  "strategy_id": 456,
  "strategy_status": 1,
  "status": "waiting_profit",
  "is_paused": false,
  "is_add_paused": false,
  "profit_loss": 10.5,
  "change_percent": 1.2,
  "profit_loss_percent": 1.05,
  "initial_price": 20000.0,
  "current_cycle": 1,
  "current_add_position_times": 2,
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
  "detail_trade_status": 0
}
```

#### 参数说明

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| user_id | int | 是 | 用户ID |
| strategy_id | int | 是 | 策略ID |
| strategy_status | int | 否 | 策略状态: 0->暂停中; 1->已启用; 2->已结束 |
| status | string | 否 | 当前状态(AI服务内部状态) |
| is_paused | boolean | 否 | 是否暂停 (true=暂停, false=运行) |
| is_add_paused | boolean | 否 | 是否暂停补仓 (true=暂停补仓, false=开启补仓) |
| profit_loss | float | 否 | 盈亏(USDT) |
| change_percent | float | 否 | 涨跌幅度(%) |
| profit_loss_percent | float | 否 | 盈亏幅度(%) |
| initial_price | float | 否 | 初始建仓价格 |
| current_cycle | int | 否 | 当前循环次数 |
| current_add_position_times | int | 否 | 当前补仓次数 |
| avg_position_price | float | 否 | 持仓均价 |
| total_position_amount | float | 否 | 总持仓数量 |
| total_position_cost | float | 否 | 总持仓成本 |
| last_position_amount | float | 否 | 上次仓位数量 |
| highest_price | float | 否 | 最高价格 |
| lowest_price | float | 否 | 最低价格 |
| pending_order_id | string | 否 | 挂单id |
| detail_order_id | string | 否 | 订单ID（为空则不写入明细） |
| detail_trade_type | int | 否 | 交易类型: 0->买入; 1->卖出 |
| detail_amount | float | 否 | 交易总额 |
| detail_quantity | float | 否 | 交易总量 |
| detail_average_price | float | 否 | 交易均价 |
| detail_trade_status | int | 否 | 交易状态: 0->交易完成; 1->订单异常 |

#### 响应示例

```json
{
  "code": 200,
  "message": "持仓数据更新成功",
  "data": ""
}
```

### 2. 获取策略配置与状态

**GET** `/api/v1/user/strategy/ai/strategies`

供 AI 策略服务调用，查询运行中或暂停中的策略，返回每条策略的 `config` 与 `state`。

#### 请求参数

无

#### 响应示例

```json
{
  "code": 200,
  "message": "",
  "data": [
    {
      "config": {
        "user_id": 26,
        "strategy_id": 40,
        "exchange": "okx",
        "symbol": "BTC/USDT",
        "first_position": 10.0,
        "initial_drop_ratio": 0.03,
        "position_multiplier": 2.0,
        "max_add_position_times": 10,
        "add_position_drop_list": [0.03, 0.06, 0.09, 0.12, 0.15, 0.18, 0.21, 0.24, 0.27, 0.3],
        "up_adjust_ratio": 0.005,
        "take_profit_ratio": 0.015,
        "down_adjust_ratio": 0.001,
        "max_cycle_times": 10,
        "strategy_type": "cycle",
        "stop_buy_drop_ratio": 0.3,
        "cycle_entry_drop": 0.04,
        "cycle_entry_callback": 0.005,
        "api_key": "xxx",
        "api_secret": "xxx",
        "passphrase": "xxx",
        "sandbox": false,
        "profit_points_ratio": 0.3
      },
      "state": {
        "status": "waiting_profit",
        "is_paused": false,
        "is_add_paused": false,
        "current_cycle": 1,
        "current_add_position_times": 2,
        "initial_price": 92000.0,
        "avg_position_price": 91500.0,
        "total_position_amount": 0.005,
        "total_position_cost": 457.5,
        "last_position_amount": 0.002,
        "highest_price": 92500.0,
        "lowest_price": 91000.0,
        "pending_order_id": "order123456"
      }
    }
  ]
}
```

### 3. 获取用户积分

**GET** `/api/v1/user/assets/points`

供 AI 策略服务调用，用于获取指定用户的当前可用积分（余额），通常用于判断是否满足扣费条件。

#### 请求参数

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| user_id | int | 是 | 用户ID (Query Parameter) |

#### 响应示例

```json
{
  "points": 100.5
}
```
