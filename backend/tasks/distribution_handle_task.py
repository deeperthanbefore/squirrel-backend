"""
分销处理相关的 Celery 任务

包含：
1. distribution_handle_task - 定时处理分销队列任务（每10秒执行）
"""

import sys
sys.path.insert(0, '/app')

import asyncio
import logging
from typing import Dict, Any

from celery import Task

from celery_app import celery_app
from database import AsyncSessionLocal
from services.distribution_handle_service import DistributionHandleService

distribution_handle_service = DistributionHandleService()
logger = logging.getLogger(__name__)


class DatabaseTask(Task):
    """
    自定义任务基类，用于管理数据库连接
    
    每个任务执行时自动创建和关闭数据库会话
    """
    
    def run_async(self, coro):
        """
        在同步任务中运行异步协程
        
        Args:
            coro: 异步协程对象
            
        Returns:
            协程的返回值
        """
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # 如果事件循环已在运行，创建新的事件循环
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        try:
            return loop.run_until_complete(coro)
        finally:
            # 不关闭事件循环，因为可能被其他任务使用
            pass


@celery_app.task(
    bind=True,
    base=DatabaseTask,
    name="tasks.distribution_handle_task.distribution_handle_task",
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
)
def distribution_handle_task(self) -> Dict[str, Any]:
    """
    定时处理分销队列任务
    
    每10秒执行一次，处理分销队列中的待处理项
    
    Returns:
        dict: 处理结果，包含：
            - status: 处理状态（"success" 或 "failed"）
            - message: 处理消息
    """
    try:
        logger.info(
            "Starting distribution handle task",
            extra={
                "task_id": self.request.id,
            }
        )
        
        # 定义异步处理函数
        async def _handle():
            async with AsyncSessionLocal() as db:
                try:
                    # 调用分销处理服务
                    await distribution_handle_service.handle(db)
                    
                    logger.info(
                        "Distribution handle task completed successfully"
                    )
                    
                    return {
                        "status": "success",
                        "message": "Distribution handle completed successfully"
                    }
                    
                except Exception as e:
                    # 回滚事务
                    await db.rollback()
                    logger.error(
                        f"Distribution handle task failed: {e}",
                        exc_info=True
                    )
                    raise
        
        # 在同步任务中运行异步代码
        return self.run_async(_handle())
        
    except Exception as exc:
        logger.error(
            f"Distribution handle task failed: {exc}",
            exc_info=True,
            extra={
                "task_id": self.request.id,
                "retries": self.request.retries,
                "max_retries": self.max_retries,
            }
        )
        
        # 如果还有重试次数，则重试
        if self.request.retries < self.max_retries:
            retry_count = self.request.retries + 1
            logger.info(
                f"Retrying distribution handle task (attempt {retry_count}/{self.max_retries})"
            )
            raise self.retry(exc=exc)
        else:
            logger.error(
                "Max retries reached for distribution handle task, giving up",
                extra={"task_id": self.request.id}
            )
            raise