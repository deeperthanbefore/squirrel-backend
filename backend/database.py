"""
数据库引擎和会话配置模块

提供异步数据库引擎、会话工厂和声明式基类
"""
import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

# 加载环境变量
load_dotenv()

# 从环境变量获取数据库 URL
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/squirrel"
)

# 创建异步数据库引擎
async_engine: AsyncEngine = create_async_engine(
    DATABASE_URL,
    echo=os.getenv("SQL_ECHO", "true").lower() == "true",  # SQL 日志输出
    pool_size=int(os.getenv("DB_POOL_SIZE", "5")),  # 连接池大小
    max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "10")),  # 最大溢出连接数
    pool_pre_ping=True,  # 连接健康检查
    connect_args={
        "server_settings": {
            "timezone": "Asia/Shanghai"
        }
    }
)

# 创建异步会话工厂
AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,  # 提交后不过期对象
    autocommit=False,
    autoflush=False,
)


# 声明式基类
class Base(DeclarativeBase):
    """所有 ORM 模型的基类"""
    pass


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    异步上下文管理器,用于获取数据库会话
    
    使用示例:
        async with get_session() as session:
            result = await session.execute(select(User))
            users = result.scalars().all()
    
    Yields:
        AsyncSession: 数据库会话对象
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
