"""
每日收益统计 Celery 任务
"""
import asyncio
import json
import logging
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Dict, Any, List, Tuple

from sqlalchemy import select, func, desc

from celery_app import celery_app
from database import AsyncSessionLocal
from models.user_strategy import UserStrategy
from models.user_position_detail import UserPositionDetail
from models.coin_info import CoinInfo
from redis_client import RedisClient

logger = logging.getLogger(__name__)


async def _compute_global_yield(session) -> List[Dict[str, Any]]:
    today = date.today()
    # 日范围
    day_start = datetime.combine(today, time.min)
    day_end = datetime.combine(today, time.max)
    # 周范围（周一至周日）
    weekday = today.weekday()
    monday = today if weekday == 0 else (today - timedelta(days=weekday))
    sunday = monday + timedelta(days=6)
    week_start = datetime.combine(monday, time.min)
    week_end = datetime.combine(sunday, time.max)

    sym_stmt = select(func.distinct(UserStrategy.symbol)).where(UserStrategy.delete_status == 0)
    sym_result = await session.execute(sym_stmt)
    symbols = [row[0] for row in sym_result.all()]

    items: List[Dict[str, Any]] = []
    for symbol in symbols:
        # 日收益：当日范围内 sum(profit_loss)/sum(total_amount)
        day_stmt = select(
            func.sum(UserPositionDetail.profit_loss).label("sum_profit"),
            func.sum(UserPositionDetail.amount).label("sum_amount"),
            func.max(UserStrategy.updated_at).label("updated_at"),
        ).join(
            UserStrategy, UserPositionDetail.user_strategy_id == UserStrategy.id
        ).where(
            UserStrategy.symbol == symbol,
            UserStrategy.updated_at >= day_start,
            UserStrategy.updated_at <= day_end,
            UserStrategy.delete_status == 0,
            UserStrategy.strategy_status == 2
        )
        day_res = await session.execute(day_stmt)
        day_row = day_res.one_or_none()
        day_profit = day_row.sum_profit or Decimal(0)
        day_amount = day_row.sum_amount or Decimal(0)
        day_ratio = float((day_profit / day_amount * Decimal(100)) if day_amount > 0 else Decimal(0))
        updated_at = day_row.updated_at or datetime.now(timezone.utc)

        # 周收益：本周范围内 sum(profit_loss)/sum(total_amount)
        week_stmt = select(
            func.sum(UserPositionDetail.profit_loss).label("sum_profit"),
            func.sum(UserPositionDetail.amount).label("sum_amount"),
        ).join(
            UserStrategy, UserPositionDetail.user_strategy_id == UserStrategy.id
        ).where(
            UserStrategy.symbol == symbol,
            UserStrategy.updated_at >= week_start,
            UserStrategy.updated_at <= week_end,
            UserStrategy.delete_status == 0,
            UserStrategy.strategy_status == 2
        )
        week_res = await session.execute(week_stmt)
        week_row = week_res.one_or_none()
        week_profit = week_row.sum_profit or Decimal(0)
        week_amount = week_row.sum_amount or Decimal(0)
        week_ratio = float((week_profit / week_amount * Decimal(100)) if week_amount > 0 else Decimal(0))

        # 年化收益：周化收益 * 52
        annual_ratio = round(week_ratio * 52.0, 2)

        # icon_url
        icon_stmt = select(CoinInfo.icon_url).where(CoinInfo.symbol == symbol)
        icon_res = await session.execute(icon_stmt)
        icon_url = icon_res.scalar_one_or_none() or ""

        items.append({
            "symbol": symbol,
            "icon_url": icon_url,
            "updated_at": updated_at.isoformat(),
            "annual_yield_percent": round(annual_ratio, 2),
            "weekly_yield_percent": round(week_ratio, 2),
            "daily_yield_percent": round(day_ratio, 2),
        })

    # 排序（示例：按 symbol 排序）
    items.sort(key=lambda x: x["symbol"])
    return items


@celery_app.task(
    name="tasks.profit_yield_task.daily_global_yield_statistics",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
)
def daily_global_yield_statistics() -> Dict[str, Any]:
    async def _run():
        async with AsyncSessionLocal() as session:
            redis_client = RedisClient()
            await redis_client.connect()
            try:
                items = await _compute_global_yield(session)
                key = "global:yield:list"
                await redis_client.set(key, json.dumps(items, ensure_ascii=False, default=str), expire=24 * 3600)
                logger.info(f"全网收益统计写入缓存: items={len(items)}")
            except Exception as e:
                logger.error(f"计算全网收益统计失败: {e}", exc_info=True)
            await redis_client.close()

    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        loop.run_until_complete(_run())
        return {"status": "success"}
    except Exception as e:
        logger.error(f"每日全网收益统计任务失败: {e}", exc_info=True)
        return {"status": "failed", "error": str(e)}
