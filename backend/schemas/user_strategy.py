from typing import Optional, List
from decimal import Decimal
from pydantic import BaseModel, Field, field_validator
from datetime import datetime
class UserStrategyCreateRequest(BaseModel):
    """创建用户策略请求模型"""
    platform_type: int = Field(..., description="平台类型: 0->欧易; 1->火币; 2->Gate.io; 3->币安")
    first_position: Decimal = Field(..., description="首单仓位")
    symbol: str = Field(..., description="币种符号")
    initial_position_decline: Optional[Decimal] = Field(None, description="初始建仓跌幅(%)")
    averaging_down_ratio: Decimal = Field(..., description="补仓比例(%)")
    averaging_down_multiple: int = Field(..., description="补仓金额倍数")
    upside_ratio: Decimal = Field(..., description="上调比例(%)")
    profit_taking_ratio: Decimal = Field(..., description="止盈比例(%)")
    downside_ratio: Decimal = Field(..., description="下调比例(%)")
    decline_type: int = Field(..., description="跌幅类型: 0->循环; 1->单次")
    
    # 循环模式下必填字段，单次模式下可选
    max_cycle_count: Optional[int] = Field(None, description="最大循环次数")
    stop_buy_decline: Optional[Decimal] = Field(None, description="停止买入跌幅")
    cycle_entry_decline: Optional[Decimal] = Field(None, description="循环入单跌幅(%)")
    cycle_entry_callback: Optional[Decimal] = Field(None, description="循环入单回调(%)")
    
    max_order_count: int = Field(..., description="最大做单数")
    
    one_averaging_down: Decimal = Field(..., description="第1次补仓(%)")
    two_averaging_down: Decimal = Field(..., description="第2次补仓(%)")
    three_averaging_down: Decimal = Field(..., description="第3次补仓(%)")
    four_averaging_down: Decimal = Field(..., description="第4次补仓(%)")
    five_averaging_down: Decimal = Field(..., description="第5次补仓(%)")
    six_averaging_down: Decimal = Field(..., description="第6次补仓(%)")
    seven_averaging_down: Decimal = Field(..., description="第7次补仓(%)")
    eight_averaging_down: Decimal = Field(..., description="第8次补仓(%)")
    nine_averaging_down: Decimal = Field(..., description="第9次补仓(%)")
    ten_averaging_down: Decimal = Field(..., description="第10次补仓(%)")

    @field_validator('max_cycle_count', 'stop_buy_decline', 'cycle_entry_decline', 'cycle_entry_callback')
    def validate_cycle_fields(cls, v, info):
        if 'decline_type' in info.data and info.data['decline_type'] == 0:
            if v is None:
                raise ValueError(f'当跌幅类型为循环(0)时，字段 {info.field_name} 不能为空')
        return v


class UserStrategyIdRequest(BaseModel):
    """用户策略ID请求模型"""
    strategy_id: int = Field(..., description="策略ID")

class UserStrategyModifyRequest(BaseModel):
    """修改用户策略请求模型"""
    strategy_id: int = Field(..., description="策略ID")
    initial_position_decline: Optional[Decimal] = Field(None, description="初始建仓跌幅(%)")
    averaging_down_ratio: Optional[Decimal] = Field(None, description="补仓比例(%)")
    averaging_down_multiple: Optional[int] = Field(None, description="补仓金额倍数")
    upside_ratio: Optional[Decimal] = Field(None, description="上调比例(%)")
    profit_taking_ratio: Optional[Decimal] = Field(None, description="止盈比例(%)")
    downside_ratio: Optional[Decimal] = Field(None, description="下调比例(%)")
    decline_type: Optional[int] = Field(None, description="跌幅类型: 0->循环; 1->单次")
    max_cycle_count: Optional[int] = Field(None, description="最大循环次数")
    stop_buy_decline: Optional[Decimal] = Field(None, description="停止买入跌幅")
    cycle_entry_decline: Optional[Decimal] = Field(None, description="循环入单跌幅(%)")
    cycle_entry_callback: Optional[Decimal] = Field(None, description="循环入单回调(%)")
    max_order_count: Optional[int] = Field(None, description="最大做单数")
    one_averaging_down: Optional[Decimal] = Field(None, description="第1次补仓(%)")
    two_averaging_down: Optional[Decimal] = Field(None, description="第2次补仓(%)")
    three_averaging_down: Optional[Decimal] = Field(None, description="第3次补仓(%)")
    four_averaging_down: Optional[Decimal] = Field(None, description="第4次补仓(%)")
    five_averaging_down: Optional[Decimal] = Field(None, description="第5次补仓(%)")
    six_averaging_down: Optional[Decimal] = Field(None, description="第6次补仓(%)")
    seven_averaging_down: Optional[Decimal] = Field(None, description="第7次补仓(%)")
    eight_averaging_down: Optional[Decimal] = Field(None, description="第8次补仓(%)")
    nine_averaging_down: Optional[Decimal] = Field(None, description="第9次补仓(%)")
    ten_averaging_down: Optional[Decimal] = Field(None, description="第10次补仓(%)")

class UpdatePositionDataRequest(BaseModel):
    """更新持仓数据请求模型"""
    user_id: int = Field(..., description="用户ID")
    strategy_id: int = Field(..., description="策略ID")
    strategy_status: Optional[int] = Field(None, description="策略状态: 0->暂停中; 1->已启用; 2->已结束")
    status: Optional[str] = Field(None, description="当前状态")
    is_paused: Optional[bool] = Field(None, description="是否暂停")
    is_add_paused: Optional[bool] = Field(None, description="是否暂停补仓")
    msg: Optional[str] = Field(None, description="消息")

    # UserPosition 数据
    profit_loss: Optional[float] = Field(None, description="盈亏")
    change_percent: Optional[float] = Field(None, description="涨跌幅度")
    profit_loss_percent: Optional[float] = Field(None, description="盈亏幅度")
    initial_price: Optional[float] = Field(None, description="初始建仓价格")
    current_cycle: Optional[int] = Field(None, description="当前循环次数")
    current_order_count: Optional[int] = Field(None, description="当前做单次数")
    avg_position_price: Optional[float] = Field(None, description="持仓均价")
    total_position_amount: Optional[float] = Field(None, description="总持仓数量")
    total_position_cost: Optional[float] = Field(None, description="总持仓成本")
    last_position_amount: Optional[float] = Field(None, description="上次仓位数量")
    highest_price: Optional[float] = Field(None, description="最高价格")
    lowest_price: Optional[float] = Field(None, description="最低价格")
    pending_order_id: Optional[str] = Field(None, description="挂单id")
    current_add_position_times: Optional[int] = Field(None, description="当前补仓次数")

    # UserPositionDetail 数据 (单条)
    detail_order_id: Optional[str] = Field(None, description="订单id")
    detail_trade_type: Optional[int] = Field(None, description="交易类型: 0->买入; 1->卖出")
    detail_amount: Optional[float] = Field(None, description="总额")
    detail_quantity: Optional[float] = Field(None, description="总量")
    detail_average_price: Optional[float] = Field(None, description="均价")
    detail_trade_status: Optional[int] = Field(None, description="交易状态: 0->交易完成; 1->订单异常")
    detail_profit_loss: Optional[float] = Field(None, description="盈亏")

class UserStrategyListResponse(BaseModel):
    """用户策略列表响应模型"""
    strategy_id: int = Field(..., description="用户策略id")
    platform_type: int = Field(..., description="平台类型: 0->欧易; 1->火币; 2->Gate.io; 3->币安")
    symbol: str = Field(..., description="交易对")
    total_amount: float = Field(..., description="持仓总额")
    total_quantity: float = Field(..., description="持仓总量")
    profit_loss: float = Field(..., description="盈亏")
    profit_loss_percent: float = Field(..., description="盈亏幅度")
    change_percent: float = Field(..., description="涨跌幅度")
    average_price: float = Field(..., description="持仓均价")
    current_order_count: int = Field(..., description="当前做单次数")
    current_cycle_count: int = Field(..., description="当前循环次数")
    current_price: float = Field(..., description="当前价格")
    strategy_status: int = Field(..., description="策略状态: 0->暂停中; 1->已启用; 2->已结束")
    averaging_down_status: int = Field(..., description="补仓状态: 0->暂停中; 1->已启用")
    updated_time: datetime = Field(..., description="更新时间")
    decline_type: int = Field(..., description="跌幅类型: 0->循环; 1->单次")

class UserStrategyListResponseWrapper(BaseModel):
    strategies: List[UserStrategyListResponse]


class UserStrategyDetailResponse(BaseModel):
    """用户策略详情响应模型"""
    # 基础字段
    strategy_id: int = Field(..., description="主键ID")
    
    # 策略配置字段
    platform_type: int = Field(..., description="平台类型: 0->欧易; 1->火币; 2->Gate.io; 3->币安")
    first_position: float = Field(..., description="首单仓位")
    symbol: str = Field(..., description="币种符号")
    name: Optional[str] = Field(None, description="币种名称")
    initial_position_decline: float = Field(..., description="初始建仓跌幅(%)")
    averaging_down_ratio: float = Field(..., description="补仓比例(%)")
    averaging_down_multiple: int = Field(..., description="补仓金额倍数")
    upside_ratio: float = Field(..., description="上调比例(%)")
    profit_taking_ratio: float = Field(..., description="止盈比例(%)")
    downside_ratio: float = Field(..., description="下调比例(%)")
    decline_type: int = Field(..., description="跌幅类型: 0->循环; 1->单次")
    max_cycle_count: int = Field(..., description="最大循环次数")
    stop_buy_decline: float = Field(..., description="停止买入跌幅")
    cycle_entry_decline: float = Field(..., description="循环入单跌幅(%)")
    cycle_entry_callback: float = Field(..., description="循环入单回调(%)")
    max_order_count: int = Field(..., description="最大做单数")
    
    # 补仓配置
    one_averaging_down: float = Field(..., description="第1次补仓(%)")
    two_averaging_down: float = Field(..., description="第2次补仓(%)")
    three_averaging_down: float = Field(..., description="第3次补仓(%)")
    four_averaging_down: float = Field(..., description="第4次补仓(%)")
    five_averaging_down: float = Field(..., description="第5次补仓(%)")
    six_averaging_down: float = Field(..., description="第6次补仓(%)")
    seven_averaging_down: float = Field(..., description="第7次补仓(%)")
    eight_averaging_down: float = Field(..., description="第8次补仓(%)")
    nine_averaging_down: float = Field(..., description="第9次补仓(%)")
    ten_averaging_down: float = Field(..., description="第10次补仓(%)")
    
    # 状态字段
    averaging_down_status: int = Field(..., description="补仓状态: 0->暂停中; 1->已启用")
    strategy_status: int = Field(..., description="策略状态: 0->暂停中; 1->已启用; 2->已结束")
