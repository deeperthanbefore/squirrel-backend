from pydantic import BaseModel, Field
from typing import List, Optional


class AdminWithdrawRecordItem(BaseModel):
    id: int = Field(...)
    user_id: int = Field(...)
    user_wallet_address: Optional[str] = Field(default=None)
    user_email: Optional[str] = Field(default=None)
    address: str = Field(..., description="提现地址")
    value: str = Field(...)
    poundage: str = Field(...)
    actual_value: str = Field(...)
    audit_status: int | None = Field(default=None)
    failed_reason: Optional[str] = Field(default=None)
    arrived_time: Optional[int] = Field(default=None)
    created_at: int = Field(...)


class AdminWithdrawRecordListResponse(BaseModel):
    items: List[AdminWithdrawRecordItem] = Field(default_factory=list)
    total: int = Field(...)
    page: int = Field(...)
    limit: int = Field(...)
