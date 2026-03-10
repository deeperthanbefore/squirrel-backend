"""
用户余额模型模块
"""
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DECIMAL,
    ForeignKey,
    Integer,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import BaseModel


class UserBalance(BaseModel):
    """
    用户余额模型
    
    字段:
        user_id: 用户 ID（外键）
        balance: 总余额
        frozen_balance: 冻结余额（因提现、交易等操作暂时锁定）
    
    关系:
        user: 所属用户
    
    约束:
        - 唯一约束：(user_id)
        - 检查约束：balance >= 0
        - 检查约束：frozen_balance >= 0
        - 检查约束：frozen_balance <= balance
    """
    
    __tablename__ = "user_balances"
    
    # 用户关联
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="用户 ID"
    )
    
    # 余额信息
    balance: Mapped[Decimal] = mapped_column(
        DECIMAL(36, 18),
        nullable=False,
        default=Decimal("0"),
        comment="总余额"
    )
    
    frozen_balance: Mapped[Decimal] = mapped_column(
        DECIMAL(36, 18),
        nullable=False,
        default=Decimal("0"),
        comment="冻结余额"
    )
    
    # 关系
    user: Mapped["User"] = relationship("User", back_populates="balance")
    
    # 表级约束和索引
    __table_args__ = (
        # 唯一约束：每个用户在每条链上的每种代币只能有一条记录
        UniqueConstraint(
            "user_id",
            name="uq_user_balance"
        ),
        # 检查约束：余额必须非负
        CheckConstraint("balance >= 0", name="ck_balance_non_negative"),
        # 检查约束：冻结余额必须非负
        CheckConstraint("frozen_balance >= 0", name="ck_frozen_balance_non_negative"),
        # 检查约束：冻结余额不能超过总余额
        CheckConstraint("frozen_balance <= balance", name="ck_frozen_not_exceed_balance"),
    )
    
    def __repr__(self) -> str:
        """
        字符串表示
        
        Returns:
            str: 余额记录的字符串表示
        """
        return (
            f"UserBalance(id={self.id!r}, "
            f"user_id={self.user_id!r}, "
            f"balance={self.balance!r}, "
            f"frozen_balance={self.frozen_balance!r})"
        )
