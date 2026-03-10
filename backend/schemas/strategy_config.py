from typing import Optional
from decimal import Decimal
from datetime import datetime
from pydantic import BaseModel, Field

class StrategyConfigBase(BaseModel):
    platform_type: Optional[int] = Field(None, description="平台类型: 0->欧易; 1->火币; 2->Gate.io; 3->币安")
    first_position: Optional[Decimal] = Field(None, description="首单仓位")
    name: Optional[str] = Field(None, description="名称")
    symbol: Optional[str] = Field(None, description="币种符号")
    initial_position_decline: Optional[Decimal] = Field(None, description="初始建仓跌幅(%)")
    averaging_down_ratio: Optional[Decimal] = Field(None, description="补仓比例(%)")
    averaging_down_multiple: Optional[int] = Field(None, description="补仓金额倍数")
    upside_ratio: Optional[Decimal] = Field(None, description="上调比例(%)")
    profit_taking_ratio: Optional[Decimal] = Field(None, description="止盈比例(%)")
    downside_ratio: Optional[Decimal] = Field(None, description="下调比例(%)")
    decline_type: Optional[int] = Field(None, description="跌幅类型: 0->循环; 1->单次")
    max_cycle: Optional[int] = Field(None, description="最大循环次数")
    stop_buy_decline: Optional[Decimal] = Field(None, description="停止买入跌幅")
    cycle_entry_decline: Optional[Decimal] = Field(None, description="循环入单跌幅(%)")
    cycle_entry_callback: Optional[Decimal] = Field(None, description="循环入单回调(%)")
    max_order: Optional[int] = Field(None, description="最大做单数")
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

class StrategyConfigUpdate(StrategyConfigBase):
    """策略配置更新模型"""
    pass

class StrategyConfigResponse(StrategyConfigBase):
    """策略配置响应模型"""
    id: int = Field(..., description="ID")
    max_cycle: Optional[int] = Field(None, description="最大循环次数", serialization_alias="max_cycle_count")
    max_order: Optional[int] = Field(None, description="最大做单数", serialization_alias="max_order_count")
    
    class Config:
        from_attributes = True
