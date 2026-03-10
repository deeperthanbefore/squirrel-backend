from pydantic import BaseModel, Field
from typing import List, Optional


class AdminRechargeStatistics(BaseModel):
    today_amount: str = Field(..., description="今日充值金额")
    today_count: int = Field(..., description="今日充值笔数")
    month_amount: str = Field(..., description="本月充值金额")
    month_count: int = Field(..., description="本月充值笔数")
    total_amount: str = Field(..., description="总充值金额")
    total_count: int = Field(..., description="总充值笔数")


class AdminRechargeRecordItem(BaseModel):
    id: int = Field(...)
    user_id: int = Field(...)
    user_wallet_address: str | None = Field(default=None)
    user_email: str | None = Field(default=None)
    from_address: str | None = Field(default=None)
    to_address: str | None = Field(default=None)
    token_symbol: str | None = Field(default=None)
    value: str = Field(...)
    hash: str | None = Field(default=None)
    created_at: int = Field(...)


class AdminRechargeRecordListResponse(BaseModel):
    items: List[AdminRechargeRecordItem] = Field(default_factory=list)
    total: int = Field(...)
    page: int = Field(...)
    limit: int = Field(...)
    statistics: Optional[AdminRechargeStatistics] = Field(default=None)
