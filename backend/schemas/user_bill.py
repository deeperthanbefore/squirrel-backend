from decimal import Decimal
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, Field

class UserBillResponse(BaseModel):
    """用户账单响应模型"""
    id: int = Field(..., description="ID")
    trade_type: int = Field(..., description="交易类型: 0->买入; 1->卖出")
    amount: float = Field(..., description="总额")
    quantity: float = Field(..., description="总量")
    average_price: float = Field(..., description="均价")
    trade_status: int = Field(..., description="交易状态: 0->交易完成; 1->订单异常")
    trade_time: datetime = Field(..., description="交易时间")
    profit_loss: float = Field(..., description="盈亏")
    platform_type: int = Field(..., description="平台类型: 0->欧易; 1->火币; 2->Gate.io; 3->币安")
    symbol: str = Field(..., description="币种符号")
    icon_url: Optional[str] = Field(None, description="币种图标URL")

    class Config:
        from_attributes = True

class UserBillListResponse(BaseModel):
    """用户账单列表响应模型"""
    total: int = Field(..., description="总记录数")
    page: int = Field(..., description="当前页码")
    page_size: int = Field(..., description="每页数量")
    items: List[UserBillResponse] = Field(..., description="账单列表")

class UserProfitResponse(BaseModel):
    """用户收益响应模型"""
    today_profit: float = Field(..., description="今日收益")
    total_profit: float = Field(..., description="累计收益")

class UserDailyProfitResponse(BaseModel):
    """用户每日收益详情响应模型"""
    # UserPosition 字段
    profit_loss: float = Field(..., description="盈亏")
    
    # UserStrategy 字段
    updated_at: datetime = Field(..., description="策略更新时间(结算时间)")

    class Config:
        from_attributes = True

class UserDailyProfitListResponse(BaseModel):
    """用户每日收益列表响应模型"""
    total: int = Field(..., description="总记录数")
    page: int = Field(..., description="当前页码")
    page_size: int = Field(..., description="每页数量")
    items: List[UserDailyProfitResponse] = Field(..., description="每日收益列表")


class UserProfitBillItem(BaseModel):
    """用户收益账单项"""
    id: int = Field(..., description="持仓ID（user_position.id）")
    profit_loss: float = Field(..., description="盈亏")
    symbol: str = Field(..., description="交易对/币种符号")
    icon_url: str = Field(..., description="币种图标URL")


class UserProfitBillListResponse(BaseModel):
    """用户收益账单列表响应"""
    total: int = Field(..., description="总记录数")
    page: int = Field(..., description="当前页码")
    page_size: int = Field(..., description="每页数量")
    items: List[UserProfitBillItem] = Field(..., description="收益账单列表")


class UserBillDetailItem(BaseModel):
    """用户账单详情项"""
    trade_type: int = Field(..., description="交易类型: 0->买入; 1->卖出")
    quantity: float = Field(..., description="数量")
    average_price: float = Field(..., description="均价")
    created_at: datetime = Field(..., description="创建时间")


class UserBillDetailListResponse(BaseModel):
    """用户账单详情列表响应"""
    items: List[UserBillDetailItem] = Field(..., description="账单详情列表")


class YieldStatItem(BaseModel):
    """收益统计项"""
    symbol: str = Field(..., description="币种符号")
    icon_url: str = Field(..., description="币种图标URL")
    updated_at: datetime = Field(..., description="更新时间")
    annual_yield_percent: float = Field(..., description="年化收益(%)")
    weekly_yield_percent: float = Field(..., description="周化收益(%)")
    daily_yield_percent: float = Field(..., description="日化收益(%)")


class YieldStatListResponse(BaseModel):
    """收益统计列表响应"""
    items: List[YieldStatItem] = Field(..., description="收益统计列表")
