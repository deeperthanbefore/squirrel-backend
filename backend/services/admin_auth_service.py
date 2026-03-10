"""
管理员认证服务模块

提供管理员认证相关的业务逻辑处理
"""
import secrets
from typing import Optional
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from jose import jwt, JWTError
from passlib.context import CryptContext

from models.admin import Admin
from config import settings


class AdminAuthService:
    """管理员认证服务类，处理管理员认证相关的业务逻辑"""
    
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    
    async def get_admin_by_username(
        self,
        username: str,
        session: AsyncSession,
        active_only: bool = True
    ) -> Optional[Admin]:
        """
        根据用户名获取管理员
        
        Args:
            username: 管理员用户名
            session: 数据库会话
            active_only: 是否只返回活跃的管理员
        
        Returns:
            Admin | None: 管理员对象或 None
        """
        query = select(Admin).where(Admin.username == username)
        
        if active_only:
            query = query.where(Admin.is_active == True)
        
        result = await session.execute(query)
        return result.scalar_one_or_none()
    
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """验证密码"""
        return self.pwd_context.verify(plain_password, hashed_password)

    def get_password_hash(self, password: str) -> str:
        """获取密码哈希"""
        return self.pwd_context.hash(password)

    def _create_admin_token(
        self,
        admin_id: int,
        username: str,
        expires_delta: Optional[timedelta] = None
    ) -> str:
        """
        创建管理员 JWT Token（包含 role=admin）
        
        Args:
            admin_id: 管理员 ID
            username: 管理员用户名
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
            "sub": str(admin_id),
            "username": username,
            "role": "admin",
            "exp": expire,
            "iat": datetime.now(shanghai_tz)
        }
        
        encoded_jwt = jwt.encode(
            to_encode,
            settings.JWT_SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM
        )
        return encoded_jwt
    
    async def authenticate_by_username(
        self,
        username: str,
        password: str,
        session: AsyncSession
    ) -> Optional[Admin]:
        """
        管理员账号密码认证
        """
        admin = await self.get_admin_by_username(username, session)
        if not admin:
            return None
        if not self.verify_password(password, admin.password):
            return None
        return admin

    def decode_admin_token(
        self,
        token: str
    ) -> dict:
        """
        解码管理员 JWT Token
        
        Args:
            token: JWT Token
        
        Returns:
            dict: Token 载荷
        
        Raises:
            JWTError: Token 无效或过期
            ValueError: Token 不是管理员 Token
        """
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM]
        )
        
        # 验证是否为管理员 Token
        if payload.get("role") != "admin":
            raise ValueError("Token 不是管理员 Token")
        
        return payload
    
    def refresh_admin_token(
        self,
        old_token: str
    ) -> str:
        """
        刷新管理员 Token
        
        Args:
            old_token: 旧的 JWT Token
        
        Returns:
            str: 新的 JWT Token
        
        Raises:
            JWTError: Token 无效
            ValueError: Token 已过期超过刷新窗口期或不是管理员 Token
        """
        # 解码旧 Token
        payload = self.decode_admin_token(old_token)
        
        # 检查过期时间
        exp = payload.get("exp")
        if exp:
            shanghai_tz = timezone(timedelta(hours=8))
            exp_datetime = datetime.fromtimestamp(exp, tz=shanghai_tz)
            now = datetime.now(shanghai_tz)
            
            # 如果已过期超过刷新窗口期，拒绝刷新
            refresh_window = timedelta(hours=settings.JWT_REFRESH_WINDOW_HOURS)
            if now > exp_datetime + refresh_window:
                raise ValueError("Token 已过期超过刷新窗口期，请重新登录")
        
        # 提取管理员信息
        admin_id = int(payload.get("sub"))
        username = payload.get("username")
        
        # 兼容旧 Token（使用 wallet_address）
        if not username:
            username = payload.get("wallet_address")

        # 生成新 Token
        new_token = self._create_admin_token(admin_id, username)
        return new_token
    
    async def change_password(
        self,
        admin: Admin,
        current_password: str,
        new_password: str,
        session: AsyncSession
    ) -> None:
        """修改管理员密码"""
        if not self.verify_password(current_password, admin.password):
            raise ValueError("当前密码错误")
        admin.password = self.get_password_hash(new_password)
        await session.flush()
        await session.commit()


# 创建服务实例
admin_auth_service = AdminAuthService()
