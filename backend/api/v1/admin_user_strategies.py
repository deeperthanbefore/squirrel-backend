from typing import Optional
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc, text, and_
from sqlalchemy.orm import aliased

from api.deps import get_db, get_current_admin
from models.admin import Admin
from models.user import User
from models.user_strategy import UserStrategy
from models.user_position import UserPosition
from models.user_position_detail import UserPositionDetail
from schemas.response import SuccessResponse, ErrorCode
from schemas.admin_user_strategy import AdminUserStrategyListResponse, AdminUserStrategyItem, AdminUserStrategyStats
from models.user_balance_log import UserBalanceLog
from utils.constants import Constants

from utils.timezone import to_beijing_time

router = APIRouter(prefix="/admin/user-strategies", tags=["管理员-用户策略"])

@router.get(
    "",
    response_model=SuccessResponse[AdminUserStrategyListResponse],
    summary="获取用户策略列表",
    description="支持通过用户邮箱、补仓状态、策略状态、删除状态筛选"
)
async def get_user_strategies(
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(10, ge=1, le=100, description="每页条数"),
    email: Optional[str] = Query(None, description="用户邮箱"),
    averaging_down_status: Optional[int] = Query(None, description="补仓状态"),
    strategy_status: Optional[int] = Query(None, description="策略状态"),
    delete_status: Optional[int] = Query(None, description="删除状态"),
    start_time: Optional[str] = Query(None, description="开始时间(ISO8601)"),
    end_time: Optional[str] = Query(None, description="结束时间(ISO8601)"),
    session: AsyncSession = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    try:
        # 构建查询条件
        conditions = []
        if email:
            conditions.append(User.email.ilike(f"%{email}%"))
        if averaging_down_status is not None:
            conditions.append(UserStrategy.averaging_down_status == averaging_down_status)
        if strategy_status is not None:
            conditions.append(UserStrategy.strategy_status == strategy_status)
        if delete_status is not None:
            conditions.append(UserStrategy.delete_status == delete_status)
        # 时间范围过滤（按策略创建时间）
        shanghai_tz = timezone(timedelta(hours=8))
        if start_time:
            try:
                st = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
                if st.tzinfo is None:
                    st = st.replace(tzinfo=shanghai_tz)
                else:
                    st = st.astimezone(shanghai_tz)
                conditions.append(UserStrategy.updated_at >= st)
            except ValueError:
                pass
        if end_time:
            try:
                et = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
                if et.tzinfo is None:
                    et = et.replace(tzinfo=shanghai_tz)
                else:
                    et = et.astimezone(shanghai_tz)
                conditions.append(UserStrategy.updated_at <= et)
            except ValueError:
                pass

        # 计算总数
        count_stmt = (
            select(func.count())
            .select_from(UserStrategy)
            .join(User, UserStrategy.user_id == User.id)
            .where(*conditions)
        )
        total = await session.scalar(count_stmt) or 0

        # 盈利佣金子查询
        commission_subq = (
            select(
                UserBalanceLog.source_id,
                UserBalanceLog.user_id,
                func.sum(UserBalanceLog.value).label("total_commission")
            )
            .where(
                UserBalanceLog.trade_item == 3  # Constants.TRADE_ITEM["PROFIT_COMMISSION"]
            )
            .group_by(UserBalanceLog.source_id, UserBalanceLog.user_id)
            .subquery()
        )
        
        # 盈亏子查询
        profit_loss_subq = (
            select(
                UserPositionDetail.user_strategy_id,
                func.sum(UserPositionDetail.profit_loss).label("total_profit_loss")
            )
            .group_by(UserPositionDetail.user_strategy_id)
            .subquery()
        )

        # 策略佣金汇总子查询
        strategy_commission_subq = (
             select(
                 UserPositionDetail.user_strategy_id,
                 func.sum(commission_subq.c.total_commission).label("strategy_total_commission")
             )
             .join(commission_subq, and_(
                 UserPositionDetail.id == commission_subq.c.source_id,
                 UserPositionDetail.user_id == commission_subq.c.user_id
             ))
             .group_by(UserPositionDetail.user_strategy_id)
             .subquery()
        )

        # 查询列表
        stmt = (
            select(
                UserStrategy,
                User.email,
                func.coalesce(profit_loss_subq.c.total_profit_loss, 0).label("profit_loss"),
                func.coalesce(strategy_commission_subq.c.strategy_total_commission, 0).label("profit_commission")
            )
            .join(User, UserStrategy.user_id == User.id)
            .outerjoin(profit_loss_subq, UserStrategy.id == profit_loss_subq.c.user_strategy_id)
            .outerjoin(strategy_commission_subq, UserStrategy.id == strategy_commission_subq.c.user_strategy_id)
            .where(*conditions)
            .order_by(desc(UserStrategy.updated_at))
            .offset((page - 1) * limit)
            .limit(limit)
        )
        
        result = await session.execute(stmt)
        rows = result.all()
        
        items = []
        for row in rows:
            strategy, user_email, profit_loss, profit_commission = row
            items.append(
                AdminUserStrategyItem(
                    id=strategy.id,
                    email=user_email,
                    platform_type=strategy.platform_type,
                    symbol=strategy.symbol,
                    profit_loss=str(profit_loss),
                    profit_commission=str(profit_commission),
                    averaging_down_status=strategy.averaging_down_status,
                    strategy_status=strategy.strategy_status,
                    delete_status=strategy.delete_status,
                    created_at=int(to_beijing_time(strategy.created_at).timestamp()) if strategy.created_at else 0,
                    updated_at=int(to_beijing_time(strategy.updated_at).timestamp()) if strategy.updated_at else 0
                )
            )
        
        # 盈利佣金统计（仅 strategy_status=2 且 delete_status=0）
        shanghai_tz = timezone(timedelta(hours=8))
        now = datetime.now(shanghai_tz)
        start_of_today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        commission_item = Constants.TRADE_ITEM["PROFIT_COMMISSION"]
        expense_type = Constants.TRADE_TYPE["EXPENSE"]
        # 通用统计查询构建
        def build_stats_stmt(start_dt: Optional[datetime] = None):
            base = (
                select(
                    func.coalesce(func.sum(UserBalanceLog.value), 0).label("sum_value"),
                    func.count(UserBalanceLog.id).label("cnt")
                )
                .where(
                    UserBalanceLog.trade_item == commission_item,
                    UserBalanceLog.trade_type == expense_type
                )
            )
            if start_dt:
                base = base.where(UserBalanceLog.created_at >= start_dt)
            return base
        today_res = await session.execute(build_stats_stmt(start_of_today))
        month_res = await session.execute(build_stats_stmt(start_of_month))
        total_res = await session.execute(build_stats_stmt(None))
        today_row = today_res.first()
        month_row = month_res.first()
        total_row = total_res.first()
        
        def format_commission(val):
            if val is None:
                return "0.000000"
            return "{:.6f}".format(float(val))

        stats = AdminUserStrategyStats(
            today_commission=format_commission(today_row.sum_value if today_row else 0),
            today_count=int((today_row.cnt if today_row and today_row.cnt is not None else 0)),
            month_commission=format_commission(month_row.sum_value if month_row else 0),
            month_count=int((month_row.cnt if month_row and month_row.cnt is not None else 0)),
            total_commission=format_commission(total_row.sum_value if total_row else 0),
            total_count=int((total_row.cnt if total_row and total_row.cnt is not None else 0)),
        )
        
        return SuccessResponse(
            data=AdminUserStrategyListResponse(
                items=items,
                total=total,
                page=page,
                limit=limit,
                stats=stats
            )
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": ErrorCode.INTERNAL_ERROR,
                "message": "获取用户策略列表失败",
                "data": str(e),
            },
        )
