from decimal import Decimal
from typing import Optional

from sqlalchemy import Integer, DECIMAL, String
from sqlalchemy.orm import Mapped, mapped_column

from models.base import BaseModel


class UserPosition(BaseModel):
    """
    用户仓位表
    """
    __tablename__ = "user_position"

    # 用户ID字段
    user_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        comment="用户ID"
    )

    user_strategy_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        comment="用户策略id",
    )

    total_amount: Mapped[Decimal] = mapped_column(
        DECIMAL(36, 18),
        nullable=True,
        default=0,
        comment="持仓总额",
    )

    total_quantity: Mapped[Decimal] = mapped_column(
        DECIMAL(36, 18),
        nullable=True,
        default=0,
        comment="持仓总量",
    )

    profit_loss: Mapped[Decimal] = mapped_column(
        DECIMAL(36, 18),
        nullable=True,
        default=0,
        comment="盈亏",
    )

    change_percent: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="涨跌幅度",
    )

    profit_loss_percent: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="盈亏幅度",
    )

    average_price: Mapped[Decimal] = mapped_column(
        DECIMAL(36, 18),
        nullable=True,
        default=0,
        comment="持仓均价",
    )

    current_order_count: Mapped[int] = mapped_column(
        Integer,
        nullable=True,
        default=0,
        comment="当前做单次数",
    )

    current_cycle_count: Mapped[int] = mapped_column(
        Integer,
        nullable=True,
        default=0,
        comment="当前循环次数",
    )

    initial_price: Mapped[Decimal] = mapped_column(
        DECIMAL(36, 18),
        nullable=True,
        default=0,
        comment="初始建仓价格",
    )

    last_position_quantity: Mapped[Decimal] = mapped_column(
        DECIMAL(36, 18),
        nullable=True,
        default=0,
        comment="上一次仓位数量",
    )

    highest_price: Mapped[Decimal] = mapped_column(
        DECIMAL(36, 18),
        nullable=True,
        default=0,
        comment="最高价格",
    )

    lowest_price: Mapped[Decimal] = mapped_column(
        DECIMAL(36, 18),
        nullable=True,
        default=0,
        comment="最低价格",
    )

    pending_order_id: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        default=None,
        comment="挂单id"
    )

    current_add_position_times: Mapped[int] = mapped_column(
        Integer,
        nullable=True,
        default=0,
        comment="当前补仓次数",
    )

    __table_args__ = (
        {"comment": "用户仓位表"},
    )
