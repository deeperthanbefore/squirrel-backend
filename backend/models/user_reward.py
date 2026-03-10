"""
用户奖励模型模块
"""
from decimal import Decimal

from sqlalchemy import (
    DECIMAL,
    Integer,
)
from sqlalchemy.orm import Mapped, mapped_column

from models.base import BaseModel


class UserReward(BaseModel):
    """
    用户奖励模型
    
    字段:
        user_id: 用户 ID（外键）
        balance: 奖励余额
        frozen_balance: 冻结奖励余额（因提现等操作暂时锁定）
    """
    
    __tablename__ = "user_rewards"
    
    # 用户ID字段
    user_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        unique=True,
        comment="用户ID"
    )
    
    balance: Mapped[Decimal] = mapped_column(
        DECIMAL(36, 18),
        nullable=False,
        default=Decimal("0"),
        comment="奖励余额"
    )
    
    frozen_balance: Mapped[Decimal] = mapped_column(
        DECIMAL(36, 18),
        nullable=False,
        default=Decimal("0"),
        comment="冻结奖励余额"
    )
    
    __table_args__ = (
        {"comment": "用户奖励表"},
    )
