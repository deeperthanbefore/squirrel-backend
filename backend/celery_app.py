"""
Celery 应用配置

配置 Celery 用于异步任务处理，包括：
- 定时扫描待结算持仓的兜底任务
"""

import os
from celery import Celery
from celery.schedules import crontab
from kombu import Exchange, Queue
from utils.logging_config import setup_logging

# 配置日志
setup_logging(log_file=os.getenv("LOG_FILE", "logs/celery.log"))

# 从环境变量获取配置
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://redis:6379/0")
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://redis:6379/0")

# 创建 Celery 应用实例
celery_app = Celery(
    "instant_contract_tasks",
    broker=CELERY_BROKER_URL,
    backend=CELERY_RESULT_BACKEND,
    include=["tasks.distribution_handle_task", "tasks.profit_yield_task", "tasks.coin_info_sync_task"]
)

# Celery 配置
celery_app.conf.update(
    # 任务序列化
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=False,
    
    # 任务结果配置
    result_expires=3600,  # 结果保留 1 小时
    result_backend_transport_options={
        "master_name": "mymaster",
        "visibility_timeout": 3600,
    },
    
    # 任务执行配置
    task_acks_late=True,  # 任务完成后才确认
    task_reject_on_worker_lost=True,  # Worker 丢失时拒绝任务
    task_track_started=True,  # 跟踪任务开始状态
    
    # 任务重试配置
    task_default_retry_delay=60,  # 默认重试延迟 60 秒
    task_max_retries=3,  # 最多重试 3 次
    
    # 任务超时配置
    task_soft_time_limit=300,  # 软超时 5 分钟（发送异常）
    task_time_limit=360,  # 硬超时 6 分钟（强制终止）
    
    # Worker 配置
    worker_prefetch_multiplier=4,  # 每个 worker 预取 4 个任务
    worker_max_tasks_per_child=1000,  # 每个 worker 子进程最多执行 1000 个任务后重启
    worker_disable_rate_limits=False,
    
    # 队列配置
    task_default_queue="default",
    task_default_exchange="default",
    task_default_routing_key="default",
    
    # 定义队列
    task_queues=(
        Queue(
            "default",
            Exchange("default"),
            routing_key="default",
        ),
        Queue(
            "distribution",
            Exchange("distribution"),
            routing_key="distribution.#",
            queue_arguments={"x-max-priority": 10},  # 支持优先级
        ),
    ),
    
    # 任务路由
    task_routes={
        "tasks.distribution_handle_task.distribution_handle_task": {
            "queue": "distribution",
            "routing_key": "distribution.handle",
        },
    },
    
    # Beat 定时任务配置
    beat_schedule={
        # 每 10 秒处理一次分销队列
        "distribution-handle": {
            "task": "tasks.distribution_handle_task.distribution_handle_task",
            "schedule": 10.0,  # 每 10 秒执行一次
            "options": {
                "queue": "distribution",
                "priority": 5,  # 中等优先级
            },
        },
        # 每天 00:10 执行全网收益统计任务
        "daily-global-yield-statistics": {
            "task": "tasks.profit_yield_task.daily_global_yield_statistics",
            "schedule": crontab(hour=0, minute=10),
            "options": {
                "queue": "default",
                "priority": 5,
            },
        },
        # Sync coin prices every 10 seconds
        "sync-coin-prices": {
            "task": "tasks.coin_info_sync_task.sync_coin_prices",
            "schedule": 10.0,
            "options": {
                "queue": "default",
                "priority": 5,
            },
        },
    },
    
    # 监控配置
    worker_send_task_events=True,
    task_send_sent_event=True,
)

# 配置日志
celery_app.conf.update(
    worker_log_format="[%(asctime)s: %(levelname)s/%(processName)s] %(message)s",
    worker_task_log_format="[%(asctime)s: %(levelname)s/%(processName)s] [%(task_name)s(%(task_id)s)] %(message)s",
)


# Celery 信号处理（可选，用于监控和日志）
from celery.signals import task_prerun, task_postrun, task_failure
import logging

logger = logging.getLogger(__name__)


@task_prerun.connect
def task_prerun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, **extra):
    """任务开始前的处理"""
    logger.info(f"Task {task.name}[{task_id}] starting with args={args}, kwargs={kwargs}")


@task_postrun.connect
def task_postrun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, retval=None, **extra):
    """任务完成后的处理"""
    logger.info(f"Task {task.name}[{task_id}] completed successfully")


@task_failure.connect
def task_failure_handler(sender=None, task_id=None, exception=None, args=None, kwargs=None, traceback=None, einfo=None, **extra):
    """任务失败时的处理"""
    logger.error(
        f"Task {sender.name}[{task_id}] failed with exception: {exception}",
        exc_info=einfo,
        extra={
            "task_id": task_id,
            "task_name": sender.name,
            "args": args,
            "kwargs": kwargs,
        }
    )


if __name__ == "__main__":
    celery_app.start()
