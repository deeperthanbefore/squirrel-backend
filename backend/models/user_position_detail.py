from decimal import Decimal

from sqlalchemy import String, Integer, DECIMAL, func
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime

from models.base import BaseModel, get_beijing_now, ChinaDateTime


class UserPositionDetail(BaseModel):
    """
    用户仓位明细表
    """
    __tablename__ = "user_position_detail"

    # 用户ID字段
    user_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        comment="用户ID"
    )

    user_position_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        comment="用户仓位id",
    )

    user_strategy_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        comment="用户策略id",
    )

    order_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="订单id",
    )

    trade_type: Mapped[int] = mapped_column(
        Integer,
        nullable=True,
        default=0,
        comment="交易类型: 0->买入; 1->卖出",
    )

    amount: Mapped[Decimal] = mapped_column(
        DECIMAL(36, 18),
        nullable=True,
        default=0,
        comment="总额",
    )

    quantity: Mapped[Decimal] = mapped_column(
        DECIMAL(36, 18),
        nullable=True,
        default=0,
        comment="总量",
    )

    average_price: Mapped[Decimal] = mapped_column(
        DECIMAL(36, 18),
        nullable=True,
        default=0,
        comment="均价",
    )

    trade_status: Mapped[int] = mapped_column(
        Integer,
        nullable=True,
        default=0,
        comment="交易状态: 0->交易完成; 1->订单异常",
    )

    trade_time: Mapped[datetime] = mapped_column(
        ChinaDateTime(),
        nullable=False,
        default=get_beijing_now,
        server_default=func.now(),
        comment="交易时间"
    )

    profit_loss: Mapped[Decimal] = mapped_column(
        DECIMAL(36, 18),
        nullable=True,
        default=0,
        comment="盈亏",
    )

    current_cycle_count: Mapped[int] = mapped_column(
        Integer,
        nullable=True,
        default=0,
        comment="当前循环次数",
    )

    __table_args__ = (
        {"comment": "用户仓位明细表"},
    )
