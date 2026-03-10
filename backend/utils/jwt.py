"""
JWT Token 处理工具模块

提供 JWT Token 的创建、解码和验证功能
"""

from jose import jwt, JWTError
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
from config import settings


def create_jwt_token(
    user_id: int,
    wallet_address: str,
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    创建 JWT Token
    
    Args:
        user_id: 用户 ID
        wallet_address: 钱包地址
        expires_delta: 过期时间增量
    
    Returns:
        str: JWT Token
    """
    shanghai_tz = timezone(timedelta(hours=8))
    if expires_delta:
        expire = datetime.now(shanghai_tz) + expires_delta
    else:
        expire = datetime.now(shanghai_tz) + timedelta(hours=settings.JWT_ACCESS_TOKEN_EXPIRE_HOURS)
    
    to_encode = {
        "sub": str(user_id),
        "wallet_address": wallet_address,
        "exp": expire,
        "iat": datetime.now(shanghai_tz)
    }
    
    encoded_jwt = jwt.encode(
        to_encode,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM
    )
    return encoded_jwt


def decode_jwt_token(token: str) -> Dict[str, Any]:
    """
    解码 JWT Token
    
    Args:
        token: JWT Token
    
    Returns:
        dict: Token 载荷
    
    Raises:
        JWTError: Token 无效或过期
    """
    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM]
    )
    return payload


def is_token_expired(token: str) -> bool:
    """
    检查 Token 是否过期
    
    Args:
        token: JWT Token
    
    Returns:
        bool: 是否过期
    """
    try:
        payload = decode_jwt_token(token)
        exp = payload.get("exp")
        if exp:
            return datetime.now(timezone.utc) > datetime.fromtimestamp(exp, tz=timezone.utc)
        return True
    except JWTError:
        return True
