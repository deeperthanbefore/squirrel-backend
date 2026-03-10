"""
API 依赖注入模块

提供 FastAPI 路由的依赖注入函数，包括数据库会话、用户认证和 Redis 客户端
"""
from typing import AsyncGenerator
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from jose import JWTError

from database import AsyncSessionLocal
from utils.jwt import decode_jwt_token
from services.user_service import UserService
from models.user import User
from redis_client import redis_client, RedisClient
from services.admin_auth_service import AdminAuthService
from models.admin import Admin


# 配置 HTTPBearer 安全方案
security = HTTPBearer()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    获取数据库会话的依赖注入函数
    
    Yields:
        AsyncSession: 数据库会话对象
    
    Note:
        自动处理会话的提交、回滚和关闭
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    session: AsyncSession = Depends(get_db)
) -> User:
    """
    获取当前认证用户的依赖注入函数
    
    从 HTTP Authorization 头部提取 JWT Token，验证其有效性，
    并返回对应的用户对象
    
    Args:
        credentials: HTTP Bearer Token 凭证
        session: 数据库会话
    
    Returns:
        User: 当前认证的用户对象
    
    Raises:
        HTTPException: 
            - 401: Token 无效、过期或用户不存在
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="无效的认证凭证",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        # 提取 Token
        token = credentials.credentials
        
        # 解码 Token
        payload = decode_jwt_token(token)
        user_id_str: str = payload.get("sub")
        
        if user_id_str is None:
            raise credentials_exception
        
        user_id = int(user_id_str)
        
    except (JWTError, ValueError, AttributeError):
        raise credentials_exception
    
    # 查询用户
    user_service = UserService()
    user = await user_service.get_user_by_id(user_id, session)
    
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在"
        )
    
    return user


async def get_current_user_from_query(
    token: str,
    session: AsyncSession = Depends(get_db)
) -> User:
    """
    从 URL 查询参数获取当前认证用户的依赖注入函数
    
    用于 SSE 等无法使用 HTTP Header 的场景
    
    Args:
        token: URL 查询参数中的 JWT Token
        session: 数据库会话
    
    Returns:
        User: 当前认证的用户对象
    
    Raises:
        HTTPException: 
            - 401: Token 无效、过期或用户不存在
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="无效的认证凭证"
    )
    
    try:
        # 解码 Token
        payload = decode_jwt_token(token)
        user_id_str: str = payload.get("sub")
        
        if user_id_str is None:
            raise credentials_exception
        
        user_id = int(user_id_str)
        
    except (JWTError, ValueError, AttributeError):
        raise credentials_exception
    
    # 查询用户
    user_service = UserService()
    user = await user_service.get_user_by_id(user_id, session)
    
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在"
        )
    
    return user


async def get_current_user_for_sse(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    token: str = None,
    session: AsyncSession = Depends(get_db)
) -> User:
    """
    为 SSE 端点获取当前认证用户的依赖注入函数
    
    支持两种认证方式：
    1. 从 HTTP Authorization 头获取 Bearer Token
    2. 从 URL 查询参数获取 Token
    
    Args:
        credentials: HTTP Bearer Token 凭证（可选）
        token: URL 查询参数中的 JWT Token（可选）
        session: 数据库会话
    
    Returns:
        User: 当前认证的用户对象
    
    Raises:
        HTTPException: 
            - 401: 未授权访问，Token 无效、过期或用户不存在
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="无效的认证凭证",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    # 1. 优先从 HTTP Authorization 头获取 Bearer Token
    if credentials and credentials.credentials:
        try:
            # 解码 Token
            payload = decode_jwt_token(credentials.credentials)
            user_id_str: str = payload.get("sub")
            
            if user_id_str is None:
                raise credentials_exception
            
            user_id = int(user_id_str)
            
            # 查询用户
            user_service = UserService()
            user = await user_service.get_user_by_id(user_id, session)
            
            if user is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="用户不存在"
                )
            
            return user
        except (JWTError, ValueError, AttributeError):
            # 如果 Bearer Token 无效，尝试从 URL 查询参数获取
            pass
    
    # 2. 从 URL 查询参数获取 Token
    if token:
        try:
            # 解码 Token
            payload = decode_jwt_token(token)
            user_id_str: str = payload.get("sub")
            
            if user_id_str is None:
                raise credentials_exception
            
            user_id = int(user_id_str)
            
            # 查询用户
            user_service = UserService()
            user = await user_service.get_user_by_id(user_id, session)
            
            if user is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="用户不存在"
                )
            
            return user
        except (JWTError, ValueError, AttributeError):
            raise credentials_exception
    
    # 3. 都没有提供 Token
    raise credentials_exception


async def get_redis_client() -> RedisClient:
    """
    获取 Redis 客户端的依赖注入函数
    
    Returns:
        RedisClient: 全局 Redis 客户端实例
    
    Note:
        Redis 客户端在应用启动时初始化，在应用关闭时清理
        如果 Redis 不可用，客户端会优雅降级，不影响核心功能
    """
    return redis_client


async def get_current_admin(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    session: AsyncSession = Depends(get_db)
) -> Admin:
    """
    获取当前认证管理员的依赖注入函数
    
    从 HTTP Authorization 头部提取 JWT Token，验证其有效性，
    验证 role 字段为 "admin"，并返回对应的管理员对象
    
    Args:
        credentials: HTTP Bearer Token 凭证
        session: 数据库会话
    
    Returns:
        Admin: 当前认证的管理员对象
    
    Raises:
        HTTPException: 
            - 401: Token 无效、过期或管理员不存在
            - 403: Token 有效但没有管理员角色
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="无效的认证凭证",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    forbidden_exception = HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="无管理员权限"
    )
    
    try:
        # 提取 Token
        token = credentials.credentials
        
        # 使用管理员认证服务解码 Token
        admin_auth_service = AdminAuthService()
        payload = admin_auth_service.decode_admin_token(token)
        
        # 获取管理员 ID
        admin_id_str: str = payload.get("sub")
        
        if admin_id_str is None:
            raise credentials_exception
        
        admin_id = int(admin_id_str)
        
    except ValueError as e:
        # Token 不是管理员 Token（role != "admin"）
        if "不是管理员 Token" in str(e):
            raise forbidden_exception
        raise credentials_exception
    except (JWTError, AttributeError):
        raise credentials_exception
    
    # 查询管理员（仅活跃的），使用 user_name 字段
    username = payload.get("username")
    # 兼容旧 Token
    if not username:
        username = payload.get("wallet_address")
        
    admin = await admin_auth_service.get_admin_by_username(
        username,
        session,
        active_only=True
    )
    
    if admin is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="管理员不存在或已被禁用"
        )
    
    # 验证 ID 匹配
    if admin.id != admin_id:
        raise credentials_exception
    
    return admin
