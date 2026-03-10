from pydantic import BaseModel, Field


class AdminOverviewResponse(BaseModel):
    total_users: int = Field(...)
    today_users: int = Field(...)
    total_recharge: str = Field(...)
    today_recharge: str = Field(...)
    total_withdraw: str = Field(...)
    today_withdraw: str = Field(...)
    total_profit: str = Field(...)
    today_profit: str = Field(...)
