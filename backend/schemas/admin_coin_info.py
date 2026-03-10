
from typing import Optional
from pydantic import BaseModel, Field
from datetime import datetime

class AdminCoinInfoBase(BaseModel):
    platform_type: int = Field(default=0, description="平台类型: 0->欧易; 1->火币; 2->Gate.io; 3->币安")
    name: str = Field(..., description="币种名称")
    symbol: str = Field(..., description="币种符号")
    icon_url: Optional[str] = Field(None, description="币种图标URL")
    sort: Optional[int] = Field(0, description="排序")
    ranking: Optional[int] = Field(0, description="排名")

class AdminCoinInfoCreate(AdminCoinInfoBase):
    pass

class AdminCoinInfoUpdate(BaseModel):
    platform_type: Optional[int] = Field(None, description="平台类型")
    name: Optional[str] = Field(None, description="币种名称")
    symbol: Optional[str] = Field(None, description="币种符号")
    icon_url: Optional[str] = Field(None, description="币种图标URL")
    sort: Optional[int] = Field(None, description="排序")
    ranking: Optional[int] = Field(None, description="排名")

class AdminCoinInfoItem(AdminCoinInfoBase):
    id: int
    created_at: int
    updated_at: int

    class Config:
        from_attributes = True

class AdminCoinInfoListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[AdminCoinInfoItem]
