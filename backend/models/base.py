"""
基础模型类模块

定义所有 ORM 模型共享的基础字段和方法
"""
from datetime import datetime, timezone, timedelta
from typing import Any, Dict

from sqlalchemy import DateTime, Integer, TypeDecorator
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from database import Base


def get_beijing_now():
    """获取东八区带时区时间（用于写入数据库）"""
    shanghai_tz = timezone(timedelta(hours=8))
    return datetime.now(shanghai_tz)


class ChinaDateTime(TypeDecorator):
    """
    自定义 DateTime 类型，自动处理东八区时区转换
    
    读取时：将 UTC 时间转换为东八区时间
    写入时：保持原样（PostgreSQL 会自动处理时区）
    """
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_result_value(self, value, dialect):
        if value is not None:
            shanghai_tz = timezone(timedelta(hours=8))
            return value.astimezone(shanghai_tz)
        return value


class BaseModel(Base):
    """
    所有 ORM 模型的基类
    
    提供通用字段：
    - id: 主键
    - created_at: 创建时间戳
    - updated_at: 更新时间戳
    
    提供通用方法：
    - to_dict(): 将模型实例转换为字典
    - __repr__(): 字符串表示
    """
    
    __abstract__ = True  # 标记为抽象类，不会创建对应的数据库表
    
    # 主键字段
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
        comment="主键ID"
    )
    
    # 创建时间戳
    created_at: Mapped[datetime] = mapped_column(
        ChinaDateTime(),
        nullable=False,
        default=get_beijing_now,
        server_default=func.now(),
        comment="创建时间"
    )
    
    # 更新时间戳
    updated_at: Mapped[datetime] = mapped_column(
        ChinaDateTime(),
        nullable=False,
        default=get_beijing_now,
        server_default=func.now(),
        onupdate=get_beijing_now,
        comment="更新时间"
    )
    
    def to_dict(self) -> Dict[str, Any]:
        """
        将模型实例转换为字典
        
        Returns:
            Dict[str, Any]: 包含所有字段的字典
        """
        result = {}
        # 定义东八区时区
        shanghai_tz = timezone(timedelta(hours=8))
        
        for column in self.__table__.columns:
            value = getattr(self, column.name)
            # 处理 datetime 类型，转换为 ISO 格式字符串
            if isinstance(value, datetime):
                # 如果是 naive datetime（无时区），则认为是东八区时间（因为数据库存的是无时区时间）
                if value.tzinfo is None:
                    value = value.replace(tzinfo=shanghai_tz)
                # 如果是 aware datetime，转换为东八区时间
                else:
                    value = value.astimezone(shanghai_tz)
                result[column.name] = value.isoformat()
            else:
                result[column.name] = value
        return result
    
    def __repr__(self) -> str:
        """
        字符串表示，用于调试输出
        
        Returns:
            str: 模型的字符串表示
        """
        class_name = self.__class__.__name__
        # 获取所有列的键值对
        attrs = []
        for column in self.__table__.columns:
            value = getattr(self, column.name, None)
            attrs.append(f"{column.name}={value!r}")
        
        return f"{class_name}({', '.join(attrs)})"
