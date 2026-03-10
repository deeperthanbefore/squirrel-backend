"""
错误处理中间件

提供统一的异常处理和错误响应格式化
"""
import logging
import traceback

from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from sqlalchemy.exc import SQLAlchemyError

from schemas.response import ErrorCode, ErrorResponse

# 配置日志
logger = logging.getLogger(__name__)


class ErrorHandlerMiddleware(BaseHTTPMiddleware):
    """
    错误处理中间件
    
    捕获应用中的所有异常，转换为统一的错误响应格式
    """
    
    async def dispatch(self, request: Request, call_next):
        """
        处理请求并捕获异常
        
        Args:
            request: HTTP 请求
            call_next: 下一个中间件或路由处理器
        
        Returns:
            Response: HTTP 响应
        """
        try:
            # 调用下一个处理器
            response = await call_next(request)
            return response
            



        except SQLAlchemyError as e:
            # 数据库错误
            logger.error(
                f"Database error: {str(e)}",
                extra={
                    "path": request.url.path,
                    "method": request.method,
                    "error_type": "SQLAlchemyError",
                    "traceback": traceback.format_exc()
                }
            )
            return self._create_error_response(
                code=ErrorCode.DATABASE_ERROR,
                message="数据库操作失败",
                details=None,  # 不暴露数据库错误详情
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        except ValueError as e:
            # 参数验证错误
            error_message = str(e) if e.args else "参数验证失败"
            logger.warning(
                f"Validation error: {error_message}",
                extra={
                    "path": request.url.path,
                    "method": request.method,
                    "error_type": "ValueError"
                }
            )
            return self._create_error_response(
                code=ErrorCode.INVALID_AMOUNT,
                message="参数验证失败",
                details={"error": error_message},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        
        except Exception as e:
            # 未预期的错误
            logger.error(
                f"Unexpected error: {str(e)}",
                extra={
                    "path": request.url.path,
                    "method": request.method,
                    "error_type": type(e).__name__,
                    "traceback": traceback.format_exc()
                }
            )
            return self._create_error_response(
                code=ErrorCode.INTERNAL_ERROR,
                message="内部服务器错误",
                details=None,  # 不暴露内部错误详情
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @staticmethod
    def _create_error_response(
        code: int,
        message: str,
        details: dict = None,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    ) -> JSONResponse:
        """
        创建统一格式的错误响应
        
        Args:
            code: 错误代码 (整数)
            message: 错误消息
            details: 错误详情（可选）
            status_code: HTTP 状态码
        
        Returns:
            JSONResponse: JSON 格式的错误响应
        """
        import json
        
        data_str = ""
        if details:
            try:
                data_str = json.dumps(details, ensure_ascii=False)
            except Exception:
                data_str = str(details)

        return JSONResponse(
            status_code=status_code,
            content={
                "code": code,
                "message": message,
                "data": data_str
            }
        )
