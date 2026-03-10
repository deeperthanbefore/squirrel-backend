"""Pydantic schemas for request/response validation."""

from .user import (
    TokenResponse,
    UserInfo,
    LoginResponse,
)
from .user import (
    ReferralLinkResponse,
    ReferralUser,
    ReferralListResponse,
    RechargeAddressResponse,
    EmailLoginRequest,
    RegisterRequest,
    ForgotPasswordRequest,
    BindExchangeApiRequest,
)
from .email import (
    ForgotCodeRequest,
)
from .response import (
    SuccessResponse,
    ErrorResponse,
    ErrorCode,
)

__all__ = [
    # Auth-equivalent schemas
    "TokenResponse",
    "UserInfo",
    "LoginResponse",
    # User schemas
    "ReferralLinkResponse",
    "ReferralUser",
    "ReferralListResponse",
    "RechargeAddressResponse",
    "EmailLoginRequest",
    "RegisterRequest",
    "ForgotPasswordRequest",
    "BindExchangeApiRequest",
    # Email schemas
    "ForgotCodeRequest",
    # Response schemas
    "SuccessResponse",
    "ErrorResponse",
    "ErrorCode",
]
