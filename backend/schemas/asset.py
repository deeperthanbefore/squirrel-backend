"""资产相关的 Pydantic Schema 定义"""

from pydantic import BaseModel, Field, computed_field
from decimal import Decimal
from typing import List
from datetime import datetime


class UserBalanceLogItem(BaseModel):
    """用户余额日志项"""
    trade_type: int = Field(..., description="交易类型: 0->收入; 1->支出")
    trade_item: int = Field(..., description="交易项目")
    value: str = Field(..., description="交易金额")
    title: str = Field(..., description="交易标题")
    created_at: datetime = Field(..., description="创建时间")


class UserBalanceLogListResponse(BaseModel):
    """用户余额日志列表响应"""
    items: List[UserBalanceLogItem] = Field(..., description="日志列表")
    total: int = Field(..., description="总记录数")
    page: int = Field(..., description="当前页码")
    limit: int = Field(..., description="每页数量")


class UserBalanceResponse(BaseModel):
    """用户余额响应模型"""
    balance: str = Field(..., description="总余额")
    frozen_balance: str = Field(..., description="冻结余额")
    available_balance: str = Field(..., description="可用余额")
    reward_balance: str = Field(..., description="奖励总余额")
    reward_frozen_balance: str = Field(..., description="奖励冻结余额")
    reward_available_balance: str = Field(..., description="奖励可用余额")

    class Config:
        from_attributes = True



class WithdrawApplyRequest(BaseModel):
    quantity: str = Field(..., description="提现数量，字符串以保持精度")
    code: str = Field(..., min_length=4, max_length=10, description="邮箱验证码")

    @computed_field
    def quantity_decimal(self) -> Decimal:  # type: ignore[override]
        return Decimal(self.quantity)

class RechargeCallbackRequest(BaseModel):
    user_id: str = Field(..., description="用户 ID")
    hash: str = Field(..., description="充值交易哈希")
    amount: str = Field(..., description="充值数量，字符串以保持精度")
    from_address: str = Field(..., description="充值来源地址")
    to_address: str = Field(..., description="充值目标地址")
    token_symbol: str = Field(..., description="充值代币符号")
    password: str = Field(..., description="密码，用于验证交易")

    @computed_field
    def amount_decimal(self) -> Decimal:  # type: ignore[override]
        return Decimal(self.amount)


class FlashSwapRequest(BaseModel):
    quantity: str = Field(..., description="数量，字符串以保持精度")
    swap_type: int = Field(..., description="0: USDT->平台币, 1: 平台币->USDT")

    @computed_field
    def quantity_decimal(self) -> Decimal:  # type: ignore[override]
        return Decimal(self.quantity)


class ExchangeBalanceItem(BaseModel):
    currency: str = Field(..., description="币种")
    balance: str = Field(..., description="余额")
    available: str = Field(..., description="可用余额")
    frozen: str = Field(..., description="冻结余额")

class ExchangePlatformBalance(BaseModel):
    platform_type: int = Field(..., description="交易所类型: 0->欧易; 1->火币; 2->Gate.io; 3->币安")
    items: List[ExchangeBalanceItem] = Field(..., description="资产列表")
