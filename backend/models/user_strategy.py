from typing import Optional
from decimal import Decimal

from sqlalchemy import String, Integer, DECIMAL
from sqlalchemy.orm import Mapped, mapped_column

from models.base import BaseModel


class UserStrategy(BaseModel):
    """
    用户策略表
    """
    __tablename__ = "user_strategy"

    # 用户ID字段
    user_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        comment="用户ID"
    )

    platform_type: Mapped[int] = mapped_column(
        Integer,
        nullable=True,
        default=0,
        comment="平台类型: 0->欧易; 1->火币; 2->Gate.io; 3->币安",
    )

    first_position: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="首单仓位",
    )

    name: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="名称",
    )

    symbol: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="币种符号",
    )

    initial_position_decline: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="初始建仓跌幅(%)",
    )

    averaging_down_ratio: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="补仓比例(%)",
    )

    averaging_down_multiple: Mapped[int] = mapped_column(
        Integer,
        nullable=True,
        default=0,
        comment="补仓金额倍数",
    )

    upside_ratio: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="上调比例(%)",
    )

    profit_taking_ratio: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="止盈比例(%)",
    )

    downside_ratio: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="下调比例(%)",
    )

    decline_type: Mapped[int] = mapped_column(
        Integer,
        nullable=True,
        default=0,
        comment="跌幅类型: 0->循环; 1->单次",
    )

    max_cycle_count: Mapped[int] = mapped_column(
        Integer,
        nullable=True,
        default=0,
        comment="最大循环次数",
    )

    stop_buy_decline: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="停止买入跌幅",
    )

    cycle_entry_decline: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="循环入单跌幅(%)",
    )

    cycle_entry_callback: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="循环入单回调(%)",
    )

    max_order_count: Mapped[int] = mapped_column(
        Integer,
        nullable=True,
        default=0,
        comment="最大做单数",
    )

    one_averaging_down: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="第1次补仓(%)",
    )

    two_averaging_down: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="第2次补仓(%)",
    )

    three_averaging_down: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="第3次补仓(%)",
    )

    four_averaging_down: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="第4次补仓(%)",
    )

    five_averaging_down: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="第5次补仓(%)",
    )

    six_averaging_down: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="第6次补仓(%)",
    )

    seven_averaging_down: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="第7次补仓(%)",
    )

    eight_averaging_down: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="第8次补仓(%)",
    )

    nine_averaging_down: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="第9次补仓(%)",
    )

    ten_averaging_down: Mapped[Decimal] = mapped_column(
        DECIMAL(15, 2),
        nullable=True,
        default=0,
        comment="第10次补仓(%)",
    )

    averaging_down_status: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        comment="补仓状态: 0->暂停中; 1->已启用"
    )

    strategy_status: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="策略状态: 0->暂停中; 1->已启用; 2->已结束"
    )

    ai_strategy_status: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="AI策略状态(stopped,paused,waiting_entry,pending_entry,waiting_profit,pending_profit,pending_add)",
    )

    msg: Mapped[Optional[str]] = mapped_column(
        String(2000),
        nullable=True,
        comment="消息",
    )

    delete_status: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="删除状态: 0->未删除; 1->已删除"
    )

    __table_args__ = (
        {"comment": "用户策略表"},
    )
