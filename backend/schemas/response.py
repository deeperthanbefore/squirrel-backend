"""统一响应格式的 Pydantic Schema 定义"""

from pydantic import BaseModel, Field
from typing import Generic, TypeVar, Optional


T = TypeVar('T')


class SuccessResponse(BaseModel, Generic[T]):
    code: int = Field(default=200, description="业务状态码")
    message: str = Field(default="", description="提示信息")
    data: Optional[T] = Field(default=None, description="响应数据")


class ErrorResponse(BaseModel):
    code: int = Field(..., description="错误代码")
    message: str = Field(..., description="错误消息")
    data: str = Field(default="", description="错误详情(JSON字符串)")


class ErrorCode:
    """错误代码常量定义"""
    
    # 认证相关错误
    INVALID_SIGNATURE = 40101
    INVALID_TOKEN = 40102
    TOKEN_EXPIRED = 40103
    INVALID_WALLET_ADDRESS = 40104
    
    # 用户相关错误
    USER_NOT_FOUND = 40401
    INVALID_REFERRER = 40002
    VALIDATION_ERROR = 40001
    INVALID_AMOUNT = 40003
    
    # 系统相关错误
    DATABASE_ERROR = 500
    RATE_LIMIT_EXCEEDED = 429
    INTERNAL_ERROR = 500
