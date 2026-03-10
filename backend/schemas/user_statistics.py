from pydantic import BaseModel, Field
from typing import List, Optional


class AdminUserStatisticsItem(BaseModel):
    id: int = Field(...)
    user_id: int = Field(...)
    user_email: Optional[str] = Field(default=None)
    user_nickname: Optional[str] = Field(default=None)
    direct_count: int = Field(...)
    indirect_count: int = Field(...)
    team_count: int = Field(...)
    recharge_count: int = Field(...)
    recharge_total_value: str = Field(...)
    withdraw_count: int = Field(...)
    withdraw_total_value: str = Field(...)


class AdminUserStatisticsListResponse(BaseModel):
    items: List[AdminUserStatisticsItem] = Field(default_factory=list)
    total: int = Field(...)
    page: int = Field(...)
    limit: int = Field(...)
