from typing import Optional

from sqlalchemy import String, Integer
from sqlalchemy.orm import Mapped, mapped_column

from models.base import BaseModel


class CoinInfo(BaseModel):
    __tablename__ = "coin_info"

    platform_type: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="平台类型: 0->欧易; 1->火币; 2->Gate.io; 3->币安",
    )

    name: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="币种名称",
    )

    symbol: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="币种符号",
    )

    icon_url: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="币种图标URL",
    )

    price: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="币种当前价格",
    )

    change_percent: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="币种价格变化百分比",
    )

    high_price: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="币种24小时最高价",
    )

    low_price: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="币种24小时最低价",
    )

    volume: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="币种24小时成交量",
    )

    quote_volume: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="币种24小时成交额",
    )

    sort: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="排序",
    )

    ranking: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="排名",
    )

    delete_status: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="删除状态: 0->未删除; 1->已删除",
    )

    __table_args__ = ({"comment": "币种信息表"},)

