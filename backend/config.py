"""Application configuration management."""

from pydantic_settings import BaseSettings
from typing import List, Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Database configuration
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/squirrel"
    SQL_ECHO: bool = True
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    
    # JWT configuration
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_HOURS: int = 168
    JWT_REFRESH_WINDOW_HOURS: int = 168
    
    # Application configuration
    APP_NAME: str = "squirrel API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    
    # CORS configuration
    CORS_ORIGINS: List[str] = ["http://localhost:3000"]
    
    # Frontend URL
    FRONTEND_URL: str = "http://localhost:3000"
    
    # Rate limiting
    RATE_LIMIT_PER_MINUTE: int = 60
    
    # Celery configuration
    CELERY_BROKER_URL: str = "redis://redis:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://redis:6379/0"

    # Redis 缓存配置
    REDIS_CACHE_URL: str = "redis://redis:6379/1"
    REDIS_CACHE_TTL: int = 86400  # 24 小时（CoinGecko 数据缓存）
    REDIS_EXCHANGE_RATE_TTL: int = 3600  # 1 小时（汇率缓存）
    REDIS_CONNECTION_TIMEOUT: int = 5  # 连接超时（秒）
    REDIS_OPERATION_TIMEOUT: int = 2  # 操作超时（秒）
    
    # 价格引擎 Redis 配置（与价格引擎使用相同的数据库）
    PRICE_ENGINE_REDIS_URL: str = "redis://redis:6379/2"
    
    # 价格缓存配置（需求：2.3）
    PRICE_CACHE_MAX_AGE: float = 2.0  # 缓存价格最大有效期（秒）


    # Environment
    ENVIRONMENT: str = "development"

    # Chain service
    CHAIN_SERVICE_URL: str = "http://172.18.0.1:8083/api/chain"
    # AI 策略执行URL
    AI_STRATEGY_URL: str = "http://172.18.0.1:8006/api/"

    # 币安 API 配置
    BINANCE_API_BASE_URL: str = "https://fapi.binance.com"  # U本位永续合约API
    BINANCE_WS_URL: str = "wss://fstream.binance.com/stream"  # U本位永续合约WebSocket

    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    AWS_S3_REGION: str = "ap-east-1"
    AWS_S3_BUCKET_NAME: str = "axi-contract-bucket"
    AWS_S3_BASE_URL: Optional[str] = None
    AWS_S3_ACL: str = "public-read"

    class Config:
        env_file = ".env"
        case_sensitive = True


# Global settings instance
settings = Settings()
