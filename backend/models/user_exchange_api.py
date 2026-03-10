"""
用户交易所API模型模块
"""
from typing import Optional
from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from models.base import BaseModel

class UserExchangeApi(BaseModel):
    """
    用户交易所API表
    """
    __tablename__ = "user_exchange_api"

    # 用户ID
    user_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        comment="用户ID"
    )
    
    type: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="类型: 0->欧易; 1->火币; 2->Gate.io; 3->币安"
    )

    exchange_uid: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="交易所用户ID"
    )

    api_key: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="API_KEY"
    )

    secret_key: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="SECRET_KEY"
    )

    password: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="密码"
    )

    __table_args__ = (
        {"comment": "用户交易所API表"},
    )
