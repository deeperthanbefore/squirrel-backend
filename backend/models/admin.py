"""
管理员模型模块

定义后台管理系统的管理员数据模型
"""
import secrets
from typing import Optional

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from models.base import BaseModel


class Admin(BaseModel):
    """
    管理员模型
    
    表示后台管理系统的管理员，通过用户名和密码进行身份验证
    
    字段:
        username: 管理员用户名（唯一标识符）
        password: 管理员密码（加密存储）
        is_active: 是否活跃（用于禁用管理员）
    """
    
    __tablename__ = "admins"
    
    # 用户名字段（唯一）
    username: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
        comment="管理员用户名（唯一标识符）"
    )
    
    # 密码字段（加密存储）
    password: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment="管理员密码（加密存储）"
    )
    
    # 是否活跃
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        index=True,
        comment="是否活跃"
    )
    
    @classmethod
    def normalize_wallet_address(cls, wallet_address: str) -> str:
        """
        标准化钱包地址（转为小写）
        
        Args:
            wallet_address: 原始钱包地址
            
        Returns:
            str: 小写的钱包地址
        """
        return wallet_address.lower()
    
    def regenerate_nonce(self) -> str:
        """
        重新生成 nonce
        
        Returns:
            str: 新的 nonce 值
        """
        self.nonce = secrets.token_hex(32)
        return self.nonce
    
    def __repr__(self) -> str:
        """
        字符串表示
        
        Returns:
            str: 管理员的字符串表示
        """
        return (
            f"Admin(id={self.id!r}, "
            f"wallet_address={self.wallet_address!r}, "
            f"is_active={self.is_active!r})"
        )
