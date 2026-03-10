from typing import List, Optional
from pydantic import BaseModel, Field

class AdminUserStrategyStats(BaseModel):
    today_commission: str = Field(default="0", description="今日盈利佣金")
    today_count: int = Field(default=0, description="今日盈利笔数")
    month_commission: str = Field(default="0", description="本月盈利佣金")
    month_count: int = Field(default=0, description="本月盈利笔数")
    total_commission: str = Field(default="0", description="总盈利佣金")
    total_count: int = Field(default=0, description="总盈利笔数")

class AdminUserStrategyItem(BaseModel):
    id: int = Field(..., description="ID")
    email: str = Field(..., description="用户邮箱")
    platform_type: int = Field(..., description="平台类型")
    symbol: Optional[str] = Field(None, description="币种符号")
    profit_loss: str = Field(..., description="盈亏")
    profit_commission: str = Field(default="0", description="盈利佣金")
    averaging_down_status: int = Field(..., description="补仓状态")
    strategy_status: int = Field(..., description="策略状态")
    delete_status: int = Field(..., description="删除状态")
    created_at: int = Field(..., description="创建时间")
    updated_at: int = Field(..., description="更新时间")

class AdminUserStrategyListResponse(BaseModel):
    items: List[AdminUserStrategyItem] = Field(default_factory=list)
    total: int = Field(..., description="总记录数")
    page: int = Field(..., description="当前页码")
    limit: int = Field(..., description="每页条数")
    stats: AdminUserStrategyStats = Field(default_factory=AdminUserStrategyStats, description="盈利统计")
