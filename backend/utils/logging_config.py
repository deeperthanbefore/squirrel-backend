"""
日志配置模块

提供统一的日志配置和格式化
"""
import logging
import sys
import os
from logging.handlers import TimedRotatingFileHandler
from datetime import datetime, timezone, timedelta
from typing import Optional

from config import settings


class ShanghaiFormatter(logging.Formatter):
    """
    东八区时间格式化器
    
    将日志时间戳转换为东八区时区
    """
    
    def formatTime(self, record, datefmt=None):
        """
        格式化时间为东八区
        
        Args:
            record: 日志记录
            datefmt: 日期格式（可选）
        
        Returns:
            str: 格式化后的时间字符串
        """
        shanghai_tz = timezone(timedelta(hours=8))
        dt = datetime.fromtimestamp(record.created, tz=shanghai_tz)
        if datefmt:
            return dt.strftime(datefmt)
        else:
            return dt.isoformat()


def setup_logging(
    level: Optional[str] = None,
    log_file: Optional[str] = None
) -> None:
    """
    配置应用日志
    
    Args:
        level: 日志级别（DEBUG, INFO, WARNING, ERROR, CRITICAL）
        log_file: 日志文件路径（可选，如果提供则同时输出到文件）
    
    Note:
        - 默认日志级别：DEBUG（开发环境）或 INFO（生产环境）
        - 日志格式：时间戳（UTC）| 级别 | 模块 | 消息
        - 同时输出到控制台和文件（如果指定）
    """
    # 确定日志级别
    if level is None:
        level = "DEBUG" if settings.DEBUG else "INFO"
    
    # 转换为 logging 级别常量
    log_level = getattr(logging, level.upper(), logging.INFO)
    
    # 创建根日志记录器
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    
    # 清除现有的处理器
    root_logger.handlers.clear()
    
    # 创建日志格式化器
    formatter = ShanghaiFormatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    
    # 添加控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    # 添加文件处理器（如果指定）
    if log_file:
        # 确保日志目录存在
        log_dir = os.path.dirname(log_file)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir)
            
        # 使用 TimedRotatingFileHandler 按天轮转日志
        file_handler = TimedRotatingFileHandler(
            filename=log_file,
            when="midnight",
            interval=1,
            backupCount=30,  # 保留30天
            encoding="utf-8"
        )
        file_handler.setLevel(log_level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    
    # 配置第三方库的日志级别
    logging.getLogger("uvicorn").setLevel(logging.INFO)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    
    # 记录日志配置完成
    root_logger.info(
        f"Logging configured: level={level}, "
        f"debug={settings.DEBUG}, "
        f"log_file={log_file or 'None'}"
    )


def get_logger(name: str) -> logging.Logger:
    """
    获取指定名称的日志记录器
    
    Args:
        name: 日志记录器名称（通常使用 __name__）
    
    Returns:
        logging.Logger: 日志记录器实例
    
    Example:
        >>> logger = get_logger(__name__)
        >>> logger.info("This is an info message")
    """
    return logging.getLogger(name)


# 在模块导入时自动配置日志
setup_logging()
