"""
用户账单相关的 API 端点
"""
import logging
import json
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc, case, Date, cast
from typing import Optional

from api.deps import get_db, get_current_user
from models.user import User
from models.user_position_detail import UserPositionDetail
from models.user_position import UserPosition
from models.user_strategy import UserStrategy
from models.coin_info import CoinInfo
from schemas.user_bill import UserBillListResponse, UserBillResponse, UserProfitResponse, UserDailyProfitResponse, UserDailyProfitListResponse, UserProfitBillItem, UserProfitBillListResponse, UserBillDetailItem, UserBillDetailListResponse, YieldStatItem, YieldStatListResponse
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from redis_client import RedisClient
from api.deps import get_redis_client

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/user-bill", tags=["用户账单"])

def api_ok(data=None, message: str = ""):
    if data is None:
        s = ""
    elif isinstance(data, str):
        s = data
    else:
        payload = data if isinstance(data, (dict, list)) else (data.model_dump() if hasattr(data, "model_dump") else data)
        s = json.dumps(payload, ensure_ascii=False, default=str)
    return {"code": 200, "message": message, "data": s}

def api_err(code: int, message: str, status_code_override: int | None = None):
    raise HTTPException(status_code=status_code_override or code, detail={"code": code, "message": message, "data": ""})

@router.get(
    "/trade-list",
    status_code=status.HTTP_200_OK,
    summary="获取用户交易账单",
    description="查询用户的交易账单，支持按交易类型筛选和分页"
)
async def get_user_trade_bill(
    page: int = Query(default=1, ge=1, description="页码（从1开始）"),
    page_size: int = Query(default=20, ge=1, le=100, description="每页数量（1-100）"),
    trade_type: Optional[int] = Query(default=None, description="交易类型: -1->全部; 0->买入; 1->卖出"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db)
):
    """
    获取用户交易账单接口
    """
    try:
        # 构建查询
        # 关联 UserPosition 和 UserStrategy 表以获取所需字段
        stmt = select(
            UserPositionDetail.id,
            UserPositionDetail.trade_type,
            UserPositionDetail.amount,
            UserPositionDetail.quantity,
            UserPositionDetail.average_price,
            UserPositionDetail.trade_status,
            UserPositionDetail.trade_time,
            UserPositionDetail.profit_loss,
            UserStrategy.platform_type,
            UserStrategy.symbol,
            CoinInfo.icon_url
        ).join(
            UserStrategy, UserPositionDetail.user_strategy_id == UserStrategy.id
        ).outerjoin(
            CoinInfo, (CoinInfo.platform_type == UserStrategy.platform_type) & (CoinInfo.symbol == func.replace(UserStrategy.symbol, '/', '')) & ((CoinInfo.delete_status == 0) | (CoinInfo.delete_status == None))
        ).where(
            UserPositionDetail.user_id == current_user.id
        )

        # 筛选 trade_type
        if trade_type in [0, 1]:
            stmt = stmt.where(UserPositionDetail.trade_type == trade_type)

        # 获取总数
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total_result = await session.execute(count_stmt)
        total = total_result.scalar() or 0

        # 分页排序
        stmt = stmt.order_by(desc(UserPositionDetail.trade_time))
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)

        # 执行查询
        result = await session.execute(stmt)
        rows = result.all()

        # 构建响应列表
        items = []
        for row in rows:
            items.append(UserBillResponse(
                id=row.id,
                trade_type=row.trade_type,
                amount=float(row.amount or 0),
                quantity=float(row.quantity or 0),
                average_price=float(row.average_price or 0),
                trade_status=row.trade_status,
                trade_time=row.trade_time,
                profit_loss=float(row.profit_loss or 0),
                platform_type=row.platform_type or 0,
                symbol=row.symbol or "",
                icon_url=row.icon_url
            ))

        return api_ok(UserBillListResponse(
            total=total,
            page=page,
            page_size=page_size,
            items=items
        ))

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取用户交易账单失败: {str(e)}")
        api_err(500, "获取用户交易账单失败", status.HTTP_500_INTERNAL_SERVER_ERROR)


@router.get(
    "/profit",
    status_code=status.HTTP_200_OK,
    summary="获取用户收益",
    description="获取用户今日收益和累计收益"
)
async def get_user_profit(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db)
):
    """
    获取用户收益接口
    
    1. 今日收益：user_position_detail.updated_at 为当天，trade_type=1 的 profit_loss 求和
    2. 累计收益：trade_type=1 的 profit_loss 求和
    """
    try:
        # 获取当天日期范围
        shanghai_tz = timezone(timedelta(hours=8))
        now = datetime.now(shanghai_tz)
        today = now.date()
        today_start = datetime.combine(today, time.min).replace(tzinfo=shanghai_tz)
        today_end = datetime.combine(today, time.max).replace(tzinfo=shanghai_tz)
        
        # 1. 计算今日收益
        today_profit_stmt = select(func.sum(UserPositionDetail.profit_loss)).where(
            UserPositionDetail.user_id == current_user.id,
            UserPositionDetail.updated_at >= today_start,
            UserPositionDetail.updated_at <= today_end,
            UserPositionDetail.trade_type == 1
        )
        today_profit_result = await session.execute(today_profit_stmt)
        today_profit = today_profit_result.scalar() or 0
        
        # 2. 计算累计收益
        total_profit_stmt = select(func.sum(UserPositionDetail.profit_loss)).where(
            UserPositionDetail.user_id == current_user.id,
            UserPositionDetail.trade_type == 1
        )
        total_profit_result = await session.execute(total_profit_stmt)
        total_profit = total_profit_result.scalar() or 0
        
        return api_ok(UserProfitResponse(
            today_profit=float(today_profit),
            total_profit=float(total_profit)
        ))
        
    except Exception as e:
        logger.error(f"获取用户收益失败: {str(e)}")
        api_err(500, "获取用户收益失败", status.HTTP_500_INTERNAL_SERVER_ERROR)


@router.get(
    "/daily-profit-list",
    status_code=status.HTTP_200_OK,
    summary="获取用户每日收益列表",
    description="获取用户当天的策略收益列表"
)
async def get_daily_profit_list(
    page: int = Query(default=1, ge=1, description="页码（从1开始）"),
    page_size: int = Query(default=20, ge=1, le=100, description="每页数量（1-100）"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db)
):
    """
    获取用户每日收益列表接口
    
    查询 user_position_detail 表
    条件:
    1. trade_type 为 1 (卖出/结算)
    2. 按 updated_at 的日期分组统计每日收益
    
    返回: 每日总收益 和 日期
    """
    try:
        # 1. 提取日期部分用于分组
        # 使用 cast(xxx, Date) 提取日期，这在大多数数据库中通用
        date_group = cast(UserPositionDetail.updated_at, Date).label("date_group")
        
        # 2. 构建查询
        stmt = select(
            func.sum(UserPositionDetail.profit_loss),
            date_group
        ).where(
            UserPositionDetail.user_id == current_user.id,
            UserPositionDetail.trade_type == 1  # 仅查询卖出（结算）记录
        ).group_by(
            date_group
        )
        
        # 3. 获取总数 (针对分组后的结果)
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total_result = await session.execute(count_stmt)
        total = total_result.scalar() or 0
        
        # 4. 分页排序 (按日期倒序)
        stmt = stmt.order_by(desc(date_group))
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        
        # 5. 执行查询
        result = await session.execute(stmt)
        rows = result.all()
        
        # 6. 构建响应列表
        items = []
        for row in rows:
            # row[0] 是 sum(profit_loss), row[1] 是 date
            # 将 date 转换为 datetime (时间设为 00:00:00) 以符合 UserDailyProfitResponse 定义
            profit_loss = row[0]
            trade_date = row[1]
            shanghai_tz = timezone(timedelta(hours=8))
            updated_at = datetime.combine(trade_date, time.min).replace(tzinfo=shanghai_tz) if trade_date else None
            
            items.append(UserDailyProfitResponse(
                profit_loss=float(profit_loss or 0),
                updated_at=updated_at
            ))
            
        return api_ok(UserDailyProfitListResponse(
            total=total,
            page=page,
            page_size=page_size,
            items=items
        ))
        
    except Exception as e:
        logger.error(f"获取每日收益列表失败: {str(e)}")
        api_err(500, "获取每日收益列表失败", status.HTTP_500_INTERNAL_SERVER_ERROR)


@router.get(
    "/profit-bill-list",
    status_code=status.HTTP_200_OK,
    summary="获取用户收益账单列表",
    description="根据查询类型（日/周/月/年）返回用户的收益账单列表"
)
async def get_user_profit_bill_list(
    queryType: Optional[int] = Query(default=None, description="查询类型: -1->全部; 0->日; 1->周; 2->月; 3->年"),
    page: int = Query(default=1, ge=1, description="页码（从1开始）"),
    page_size: int = Query(default=20, ge=1, le=100, description="每页数量（1-100）"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db)
):
    """
    获取用户收益账单列表
    
    1. 接收 queryType 参数:
       - 0: 日账单（当天）
       - 1: 周账单（本周周一至周日）
       - 2: 月账单（本月1日至末日）
       - 3: 年账单（本年1月1日至12月31日）
       - None: 查询全部数据（不限制日期）
    2. 返回字段:
       - user_position.id
       - user_position.profit_loss
       - user_strategy.symbol
       - coin_info.icon_url
    3. 过滤条件:
       - user_position_detail.updated_at 按 queryType 范围
       - user_position_detail.trade_type == 1（卖出/结算）
    """
    try:
        date_start = None
        date_end = None
        if queryType in [0, 1, 2, 3]:
            shanghai_tz = timezone(timedelta(hours=8))
            today = datetime.now(shanghai_tz).date()
            if queryType == 0:
                today_start = datetime.combine(today, time.min).replace(tzinfo=shanghai_tz)
                today_end = datetime.combine(today, time.max).replace(tzinfo=shanghai_tz)
                date_start = today_start
                date_end = today_end
            elif queryType == 1:
                weekday = today.weekday()
                # 计算本周范围（周一至周日）
                monday = today if weekday == 0 else (today - timedelta(days=weekday))
                sunday = monday + timedelta(days=6)
                date_start = datetime.combine(monday, time.min).replace(tzinfo=shanghai_tz)
                date_end = datetime.combine(sunday, time.max).replace(tzinfo=shanghai_tz)
            elif queryType == 2:
                first_day = today.replace(day=1)
                # 计算本月最后一天
                if first_day.month == 12:
                    next_month = first_day.replace(year=first_day.year + 1, month=1, day=1)
                else:
                    next_month = first_day.replace(month=first_day.month + 1, day=1)
                last_day = (next_month - timedelta(days=1))
                date_start = datetime.combine(first_day, time.min).replace(tzinfo=shanghai_tz)
                date_end = datetime.combine(last_day, time.max).replace(tzinfo=shanghai_tz)
            elif queryType == 3:
                first_day = today.replace(month=1, day=1)
                last_day = today.replace(month=12, day=31)
                date_start = datetime.combine(first_day, time.min).replace(tzinfo=shanghai_tz)
                date_end = datetime.combine(last_day, time.max).replace(tzinfo=shanghai_tz)
        
        base_stmt = select(
            UserPosition.id.label("id"),
            func.sum(UserPositionDetail.profit_loss).label("profit_loss"),
            UserStrategy.symbol.label("symbol"),
            CoinInfo.icon_url.label("icon_url"),
        ).join(
            UserPositionDetail, UserPositionDetail.user_position_id == UserPosition.id
        ).join(
            UserStrategy, UserPosition.user_strategy_id == UserStrategy.id
        ).outerjoin(
            CoinInfo, (CoinInfo.platform_type == UserStrategy.platform_type) & (CoinInfo.symbol == func.replace(UserStrategy.symbol, '/', '')) & ((CoinInfo.delete_status == 0) | (CoinInfo.delete_status == None))
        ).where(
            UserPositionDetail.user_id == current_user.id,
            UserPositionDetail.trade_type == 1
        ).group_by(UserPosition.id, UserStrategy.symbol, CoinInfo.icon_url, UserPositionDetail.updated_at)
        
        if date_start and date_end:
            base_stmt = base_stmt.where(
                UserPositionDetail.updated_at >= date_start,
                UserPositionDetail.updated_at <= date_end
            )
        
        count_stmt = select(func.count()).select_from(base_stmt.subquery())
        total_result = await session.execute(count_stmt)
        total = total_result.scalar() or 0
        
        stmt = base_stmt.order_by(desc(UserPositionDetail.updated_at)).offset((page - 1) * page_size).limit(page_size)
        
        result = await session.execute(stmt)
        rows = result.all()
        
        items = []
        for row in rows:
            items.append(UserProfitBillItem(
                id=row.id,
                profit_loss=float(row.profit_loss or 0),
                symbol=row.symbol or "",
                icon_url=(row.icon_url or "")
            ))
        
        return api_ok(UserProfitBillListResponse(
            total=total,
            page=page,
            page_size=page_size,
            items=items
        ))
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取用户收益账单列表失败: {str(e)}")
        api_err(500, "获取用户收益账单列表失败", status.HTTP_500_INTERNAL_SERVER_ERROR)


@router.get(
    "/trade-detail",
    status_code=status.HTTP_200_OK,
    summary="获取用户账单详情",
    description="根据 user_position_id 查询交易明细"
)
async def get_user_trade_detail(
    user_position_id: int = Query(..., ge=1, description="持仓ID（user_position.id）"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db)
):
    """
    获取用户账单详情接口
    
    1. 接收 user_position_id 参数
    2. 使用 user_position_id 查询 user_position_detail 表
    3. 返回字段: trade_type、quantity、average_price、created_at
    """
    try:
        stmt = select(
            UserPositionDetail.trade_type,
            UserPositionDetail.quantity,
            UserPositionDetail.average_price,
            UserPositionDetail.created_at
        ).join(
            UserPosition, UserPositionDetail.user_position_id == UserPosition.id
        ).where(
            UserPositionDetail.user_id == current_user.id,
            UserPositionDetail.user_position_id == user_position_id,
            UserPositionDetail.current_cycle_count == UserPosition.current_cycle_count
        ).order_by(desc(UserPositionDetail.created_at))
        
        result = await session.execute(stmt)
        rows = result.all()
        
        items = []
        for row in rows:
            items.append(UserBillDetailItem(
                trade_type=row.trade_type,
                quantity=float(row.quantity or 0),
                average_price=float(row.average_price or 0),
                created_at=row.created_at
            ))
        
        return api_ok(UserBillDetailListResponse(items=items))
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取用户账单详情失败: {str(e)}")
        api_err(500, "获取用户账单详情失败", status.HTTP_500_INTERNAL_SERVER_ERROR)


@router.get(
    "/yield-list",
    status_code=status.HTTP_200_OK,
    summary="获取收益统计列表",
    description="获取用户的收益统计列表（年化/周化/日化）"
)
async def get_user_yield_list(
    session: AsyncSession = Depends(get_db),
    redis_client: RedisClient = Depends(get_redis_client)
):
    """
    获取用户的收益统计列表
    优先从 Redis 缓存读取；未命中时动态计算并返回
    """
    try:
        key = "global:yield:list"
        cached = None
        if getattr(redis_client, "is_connected", False):
            cached_str = await redis_client.get(key)
            if cached_str:
                try:
                    cached = json.loads(cached_str)
                except Exception:
                    cached = None
        
        if cached is None:
            shanghai_tz = timezone(timedelta(hours=8))
            today = datetime.now(shanghai_tz).date()
            day_start = datetime.combine(today, time.min).replace(tzinfo=shanghai_tz)
            day_end = datetime.combine(today, time.max).replace(tzinfo=shanghai_tz)
            weekday = today.weekday()
            monday = today if weekday == 0 else (today - timedelta(days=weekday))
            sunday = monday + timedelta(days=6)
            week_start = datetime.combine(monday, time.min).replace(tzinfo=shanghai_tz)
            week_end = datetime.combine(sunday, time.max).replace(tzinfo=shanghai_tz)
            
            sym_stmt = select(func.distinct(UserStrategy.symbol)).where(UserStrategy.delete_status == 0)
            sym_res = await session.execute(sym_stmt)
            symbols = [row[0] for row in sym_res.all()]
            
            items = []
            for symbol in symbols:
                normalized_symbol = (symbol or "").replace("/", "")
                day_stmt = select(
                    func.sum(UserPosition.profit_loss).label("sum_profit"),
                    func.sum(UserPosition.total_amount).label("sum_amount"),
                    func.max(UserStrategy.updated_at).label("updated_at"),
                ).join(
                    UserStrategy, UserPosition.user_strategy_id == UserStrategy.id
                ).where(
                    UserStrategy.symbol == symbol,
                    UserStrategy.updated_at >= day_start,
                    UserStrategy.updated_at <= day_end,
                    UserStrategy.delete_status == 0,
                    UserStrategy.strategy_status == 2
                )
                day_res = await session.execute(day_stmt)
                day_row = day_res.one_or_none()
                day_profit = day_row.sum_profit or 0
                day_amount = day_row.sum_amount or 0
                day_ratio = float((Decimal(day_profit) / Decimal(day_amount) * Decimal(100)) if day_amount else Decimal(0))
                shanghai_tz = timezone(timedelta(hours=8))
                updated_at = day_row.updated_at or datetime.now(shanghai_tz)
                
                week_stmt = select(
                    func.sum(UserPosition.profit_loss).label("sum_profit"),
                    func.sum(UserPosition.total_amount).label("sum_amount"),
                ).join(
                    UserStrategy, UserPosition.user_strategy_id == UserStrategy.id
                ).where(
                    UserStrategy.symbol == symbol,
                    UserStrategy.updated_at >= week_start,
                    UserStrategy.updated_at <= week_end,
                    UserStrategy.delete_status == 0,
                    UserStrategy.strategy_status == 2
                )
                week_res = await session.execute(week_stmt)
                week_row = week_res.one_or_none()
                week_profit = week_row.sum_profit or 0
                week_amount = week_row.sum_amount or 0
                week_ratio = float((Decimal(week_profit) / Decimal(week_amount) * Decimal(100)) if week_amount else Decimal(0))
                annual_ratio = round(week_ratio * 52.0, 2)
                
                icon_stmt = select(CoinInfo.icon_url).where(CoinInfo.symbol == normalized_symbol)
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
            
            items.sort(key=lambda x: x["symbol"])
            if getattr(redis_client, "is_connected", False):
                try:
                    await redis_client.set(key, json.dumps(items, ensure_ascii=False), expire=24 * 3600)
                except Exception:
                    pass
            cached = items
        
        resp_items = [
            YieldStatItem(
                symbol=i["symbol"],
                icon_url=i["icon_url"],
                updated_at=datetime.fromisoformat(i["updated_at"]) if isinstance(i["updated_at"], str) else i["updated_at"],
                annual_yield_percent=float(i["annual_yield_percent"]),
                weekly_yield_percent=float(i["weekly_yield_percent"]),
                daily_yield_percent=float(i["daily_yield_percent"]),
            ) for i in cached
        ]
        return api_ok(YieldStatListResponse(items=resp_items))
    except Exception as e:
        logger.error(f"获取收益统计列表失败: {str(e)}")
        api_err(500, "获取收益统计列表失败", status.HTTP_500_INTERNAL_SERVER_ERROR)
