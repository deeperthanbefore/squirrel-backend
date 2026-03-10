from pydantic import BaseModel, Field
from typing import List, Optional


class AdminUserItem(BaseModel):
    id: int = Field(...)
    email: str = Field(...)
    nickname: Optional[str] = Field(default=None)
    referrer_code: Optional[str] = Field(default=None)
    referrer_email: Optional[str] = Field(default=None)
    wallet_address: Optional[str] = Field(default=None)
    rebate_ratio: float = Field(...)
    rebate_ratio_type: int = Field(...)
    enable_status: int = Field(...)
    created_at: int = Field(...)
    balance: str = Field(...)
    frozen_balance: str = Field(...)
    available_balance: str = Field(...)


class AdminUserUpdate(BaseModel):
    rebate_ratio: Optional[float] = Field(default=None, description="返佣比例")
    rebate_ratio_type: Optional[int] = Field(default=None, description="返佣比例类型")
    enable_status: Optional[int] = Field(default=None, description="启用状态: 0->禁用; 1->启用")


class AdminUserListResponse(BaseModel):
    items: List[AdminUserItem] = Field(default_factory=list)
    total: int = Field(...)
    page: int = Field(...)
    limit: int = Field(...)


class AdminUserBalanceItem(BaseModel):
    balance: str = Field(...)
    frozen_balance: str = Field(...)
    available_balance: str = Field(...)


class AdminUserBalanceListResponse(BaseModel):
    items: List[AdminUserBalanceItem] = Field(default_factory=list)


class TeamDetailItem(BaseModel):
    level: int = Field(..., description="团队层级")
    email: str = Field(..., description="用户邮箱")
    total_recharge: str = Field(..., description="充值总额")


class TeamDetailListResponse(BaseModel):
    items: List[TeamDetailItem] = Field(default_factory=list)
    total: int = Field(...)
    page: int = Field(...)
    limit: int = Field(...)

class AdminUserBalanceAdjustment(BaseModel):
    operation_type: int = Field(..., description="操作类型: 0->增加; 1->减少")
    amount: str = Field(..., description="金额")
    remark: Optional[str] = Field(default=None, description="备注")
