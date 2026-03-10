"""用户相关的 Pydantic Schema 定义"""

import email
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional
from pydantic import conint
from datetime import datetime
from decimal import Decimal

class ReferralLinkResponse(BaseModel):
    """邀请链接响应模型"""
    user_id: int = Field(..., description="用户ID")
    referral_code: str = Field(..., description="邀请码（即用户ID）")
    invite_link: str = Field(..., description="邀请链接")



class ReferralUser(BaseModel):
    """被邀请用户信息模型"""
    id: int = Field(..., description="用户ID")
    email: EmailStr = Field(..., description="用户邮箱")
    nickname: str = Field(..., description="用户昵称")
    user_level: int = Field(..., description="用户等级")
    rebate_ratio: Decimal = Field(..., description="返佣比例")
    created_at: datetime = Field(..., description="创建时间")
    
    class Config:
        from_attributes = True


class ReferralListResponse(BaseModel):
    """邀请列表响应模型（包含分页信息）"""
    total: int = Field(..., description="总数")
    page: int = Field(..., description="当前页码")
    page_size: int = Field(..., description="每页数量")
    items: List[ReferralUser] = Field(..., description="邀请用户列表")

class RechargeAddressResponse(BaseModel):
    """充值地址响应模型"""
    recharge_address: str = Field(..., description="充值地址")

class EmailLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    nickname: str = Field(min_length=1, max_length=64)
    referrer_code: str = Field(..., max_length=10, description="邀请码")
    code: str = Field(..., min_length=4, max_length=10, description="验证码")

class ForgotPasswordRequest(BaseModel):
    email: EmailStr
    code: str = Field(min_length=4, max_length=10)
    new_password: str = Field(min_length=6, max_length=128)

class UserInfo(BaseModel):
    id: int = Field(..., description="用户ID")
    email: EmailStr = Field(..., description="用户邮箱")
    nickname: str = Field(..., description="用户昵称")
    wallet_address: Optional[str] = Field(None, description="钱包地址")
    user_level: int = Field(..., description="用户等级")
    referrer_id: Optional[int] = Field(None, description="邀请人ID")
    referrer_code: Optional[str] = Field(None, description="邀请码")
    rebate_ratio: Decimal = Field(..., description="返佣比例")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")
    class Config:
        from_attributes = True

class TokenResponse(BaseModel):
    access_token: str = Field(..., description="JWT Token")
    token_type: str = Field(default="bearer", description="Token 类型")
    expires_in: int = Field(..., description="过期时间（秒）")

class LoginResponse(BaseModel):
    access_token: str = Field(..., description="JWT Token")
    token_type: str = Field(default="bearer", description="Token 类型")
    expires_in: int = Field(..., description="过期时间（秒）")
    user: UserInfo = Field(..., description="用户信息")


class BindExchangeApiRequest(BaseModel):
    type: conint(ge=0, le=3) = Field(..., description="类型: 0->欧易; 1->火币; 2->Gate.io; 3->币安")
    api_key: str = Field(min_length=1, max_length=255)
    secret_key: str = Field(min_length=1, max_length=255)
    password: Optional[str] = Field(default=None, max_length=255)


class ExchangeApiResponse(BaseModel):
    """交易所API信息响应模型"""
    type: int = Field(..., description="类型: 0->欧易; 1->火币; 2->Gate.io; 3->币安")
    api_key: str = Field(..., description="API Key")
    secret_key: str = Field(..., description="Secret Key")
    password: Optional[str] = Field(default=None, max_length=255)
    class Config:
        from_attributes = True


class UpdateRebateRatioRequest(BaseModel):
    """更新下级返佣比例请求模型"""
    user_id: int = Field(..., description="下级用户ID")
    rebate_ratio: Decimal = Field(..., ge=0, le=100, description="返佣比例(0-100)")
