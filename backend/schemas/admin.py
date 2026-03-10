"""管理员相关的 Pydantic Schema 定义"""

from pydantic import BaseModel, ConfigDict, Field, field_validator
from datetime import datetime


class AdminLoginRequest(BaseModel):
    """管理员登录请求模型（用户名+密码）"""
    username: str = Field(..., min_length=3, max_length=64, description="管理员用户名")
    password: str = Field(..., min_length=6, max_length=128, description="管理员密码")


class AdminLoginResponse(BaseModel):
    """管理员登录响应模型"""
    access_token: str = Field(..., description="JWT Token")
    token_type: str = Field(default="bearer", description="Token 类型")
    expires_in: int = Field(..., description="过期时间（秒）")
    admin: "AdminInfo" = Field(..., description="管理员信息")


class AdminInfo(BaseModel):
    """管理员信息模型"""
    model_config = ConfigDict(from_attributes=True)
    
    id: int = Field(..., description="管理员ID")
    username: str = Field(..., description="管理员用户名")
    is_active: bool = Field(..., description="是否活跃")
    created_at: int = Field(..., description="创建时间")
    updated_at: int = Field(..., description="更新时间")


class AdminTokenRefreshRequest(BaseModel):
    """管理员 Token 刷新请求模型"""
    pass  # 使用 Authorization header 中的 token


class AdminTokenRefreshResponse(BaseModel):
    """管理员 Token 刷新响应模型"""
    access_token: str = Field(..., description="新的 JWT Token")
    token_type: str = Field(default="bearer", description="Token 类型")
    expires_in: int = Field(..., description="过期时间（秒）")

class ChangePasswordRequest(BaseModel):
    """管理员修改密码请求"""
    current_password: str = Field(..., min_length=6, max_length=128, description="当前密码")
    new_password: str = Field(..., min_length=6, max_length=128, description="新密码")


# 更新 AdminLoginResponse 的前向引用
AdminLoginResponse.model_rebuild()
