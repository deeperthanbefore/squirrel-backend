"""
FastAPI 应用主入口

初始化 FastAPI 应用，配置中间件、异常处理器和路由
"""
import sys, os
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException
from jose import JWTError

from config import settings
from middleware.cors import setup_cors
from middleware.rate_limit import RateLimitMiddleware
from middleware.error_handler import ErrorHandlerMiddleware
from schemas.response import ErrorResponse, ErrorCode
from api.v1 import admin_auth, admin_data_dictionary, admin_messages, admin_users, admin_recharge_records, admin_withdraw_records, admin_user_statistics, admin_overview, admin_strategy_config, admin_coin_info, admin_user_strategies
from api.v1 import users, assets, coin_info, data_dictionary, exchange_rate, messages, user_strategy, user_bill
from api.v1 import email as email_api
import os
from utils.logging_config import setup_logging
from redis_client import redis_client

# 配置日志
setup_logging(log_file="logs/backend.log")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理
    
    启动时连接 Redis，关闭时断开连接
    """
    # 启动时
    logger.info("应用启动中...")
    # 连接 Redis
    await redis_client.connect()
    
    yield

    # 关闭时
    logger.info("应用关闭中...")
    await redis_client.close()



# 创建 FastAPI 应用实例
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="squirrel 后端 API 服务",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan
)


# ==================== 全局异常处理器 ====================

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """
    处理 HTTP 异常
    
    如果是我们自定义的格式（detail是dict且包含code），直接返回
    否则包装成统一格式
    """
    if isinstance(exc.detail, dict) and "code" in exc.detail:
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.detail
        )
        
    return ErrorHandlerMiddleware._create_error_response(
        code=exc.status_code * 100 if exc.status_code < 600 else ErrorCode.INTERNAL_ERROR,
        message=str(exc.detail),
        details=None,
        status_code=exc.status_code
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """
    处理请求验证错误（400）
    
    当请求参数不符合 Pydantic 模型定义时触发
    
    Args:
        request: 请求对象
        exc: 验证异常
    
    Returns:
        JSONResponse: 统一格式的错误响应
    """
    # 将错误转换为可序列化的格式
    errors = []
    for error in exc.errors():
        # 复制错误字典，确保所有值都是可序列化的
        serializable_error = {
            "loc": error.get("loc", []),
            "msg": str(error.get("msg", "")),
            "type": str(error.get("type", ""))
        }
        # 如果有 ctx，也转换为字符串
        if "ctx" in error:
            ctx = error["ctx"]
            serializable_error["ctx"] = {
                k: str(v) for k, v in ctx.items()
            } if isinstance(ctx, dict) else str(ctx)
        errors.append(serializable_error)
    
    return ErrorHandlerMiddleware._create_error_response(
        code=ErrorCode.VALIDATION_ERROR,
        message="请求参数验证失败",
        details={"errors": errors},
        status_code=status.HTTP_400_BAD_REQUEST
    )


@app.exception_handler(SQLAlchemyError)
async def database_exception_handler(request: Request, exc: SQLAlchemyError):
    """
    处理数据库错误（500）
    
    捕获所有 SQLAlchemy 相关的数据库异常
    
    Args:
        request: 请求对象
        exc: 数据库异常
    
    Returns:
        JSONResponse: 统一格式的错误响应（不泄露敏感信息）
    """
    # 记录详细错误日志（生产环境应使用专业日志系统）
    if settings.DEBUG:
        print(f"Database error: {str(exc)}")

    return ErrorHandlerMiddleware._create_error_response(
        code=ErrorCode.DATABASE_ERROR,
        message="数据库操作失败，请稍后重试",
        details=None,  # 不泄露数据库错误详情
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
    )


@app.exception_handler(JWTError)
async def jwt_exception_handler(request: Request, exc: JWTError):
    """
    处理 JWT 相关错误（401）
    
    捕获 JWT Token 解析、验证失败的异常
    
    Args:
        request: 请求对象
        exc: JWT 异常
    
    Returns:
        JSONResponse: 统一格式的错误响应
    """
    return ErrorHandlerMiddleware._create_error_response(
        code=ErrorCode.INVALID_TOKEN,
        message="Token 无效或已过期",
        details=None,
        status_code=status.HTTP_401_UNAUTHORIZED
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """
    全局异常处理器（500）
    
    捕获所有未被其他处理器捕获的异常
    
    Args:
        request: 请求对象
        exc: 异常对象
    
    Returns:
        JSONResponse: 统一格式的错误响应（不泄露敏感信息）
    """
    # 记录详细错误日志（生产环境应使用专业日志系统）
    if settings.DEBUG:
        print(f"Unhandled exception: {type(exc).__name__}: {str(exc)}")
        import traceback
        traceback.print_exc()

    return ErrorHandlerMiddleware._create_error_response(
        code=ErrorCode.INTERNAL_ERROR,
        message="服务器内部错误，请稍后重试",
        details=None,  # 不泄露异常详情
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
    )


# ==================== 中间件配置 ====================

# 配置 CORS 中间件
setup_cors(app)

# 配置频率限制中间件
app.add_middleware(RateLimitMiddleware)

# 配置错误处理中间件
app.add_middleware(ErrorHandlerMiddleware)

# ==================== 路由注册 ====================

# 注册 API v1 路由
app.include_router(admin_auth.router, prefix="/api/v1")
app.include_router(admin_data_dictionary.router, prefix="/api/v1")
app.include_router(admin_messages.router, prefix="/api/v1")
app.include_router(admin_users.router, prefix="/api/v1")
app.include_router(admin_recharge_records.router, prefix="/api/v1")
app.include_router(admin_withdraw_records.router, prefix="/api/v1")
app.include_router(admin_user_statistics.router, prefix="/api/v1")
app.include_router(admin_overview.router, prefix="/api/v1")
app.include_router(admin_strategy_config.router, prefix="/api/v1")
app.include_router(admin_coin_info.router, prefix="/api/v1")
app.include_router(admin_user_strategies.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(assets.router, prefix="/api/v1")
app.include_router(coin_info.router, prefix="/api/v1")
app.include_router(data_dictionary.router, prefix="/api/v1")
app.include_router(exchange_rate.router, prefix="/api/v1")
app.include_router(messages.router, prefix="/api/v1")
app.include_router(email_api.router, prefix="/api/v1")
app.include_router(user_strategy.router, prefix="/api/v1")
app.include_router(user_bill.router, prefix="/api/v1")


# ==================== 健康检查端点 ====================

@app.get("/health", tags=["健康检查"])
async def health_check():
    """
    健康检查端点
    
    用于容器编排系统（如 Docker、Kubernetes）检查服务状态
    
    Returns:
        dict: 服务状态信息
    """
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION
    }


@app.get("/", tags=["根路径"])
async def root():
    """
    根路径端点
    
    返回 API 基本信息
    
    Returns:
        dict: API 信息
    """
    return {
        "message": "Welcome to squirrel API",
        "version": settings.APP_VERSION,
        "docs": "/api/docs"
    }


