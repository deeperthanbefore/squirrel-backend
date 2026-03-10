from fastapi import APIRouter, Depends, Query, HTTPException, status
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from datetime import datetime, timezone, timedelta

from api.deps import get_db, get_current_admin
from models.admin import Admin
from models.recharge_record import RechargeRecord
from models.user import User
from schemas.response import SuccessResponse, ErrorCode
from schemas.recharge_record import AdminRechargeRecordItem, AdminRechargeRecordListResponse, AdminRechargeStatistics
from utils.timezone import to_beijing_time


router = APIRouter(prefix="/admin/recharge-records", tags=["管理员-充值记录管理"])


@router.get(
    "",
    response_model=SuccessResponse[AdminRechargeRecordListResponse],
    status_code=status.HTTP_200_OK,
)
async def list_recharge_records(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    email: Optional[str] = Query(None, description="用户邮箱"),
    start_time: Optional[str] = Query(None, description="开始时间"),
    end_time: Optional[str] = Query(None, description="结束时间"),
    session: AsyncSession = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    try:
        conditions = []
        if email and email.strip():
            em = email.strip().lower()
            conditions.append(func.lower(User.email).like(f"%{em}%"))
        
        if start_time:
            try:
                # 尝试解析 ISO 格式
                st = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
                # 确保是带时区的东八区时间
                shanghai_tz = timezone(timedelta(hours=8))
                if st.tzinfo is None:
                    st = st.replace(tzinfo=shanghai_tz)
                else:
                    st = st.astimezone(shanghai_tz)
                conditions.append(RechargeRecord.created_at >= st)
            except ValueError:
                pass

        if end_time:
            try:
                et = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
                shanghai_tz = timezone(timedelta(hours=8))
                if et.tzinfo is None:
                    et = et.replace(tzinfo=shanghai_tz)
                else:
                    et = et.astimezone(shanghai_tz)
                conditions.append(RechargeRecord.created_at <= et)
            except ValueError:
                pass

        total = await session.scalar(
            select(func.count(RechargeRecord.id))
            .join(User, User.id == RechargeRecord.user_id, isouter=True)
            .where(*conditions)
        )

        result = await session.execute(
            select(RechargeRecord, User.wallet_address, User.email)
            .join(User, User.id == RechargeRecord.user_id, isouter=True)
            .where(*conditions)
            .order_by(RechargeRecord.created_at.desc(), RechargeRecord.id.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
        rows = result.all()

        items = []
        for rr, wallet, email in rows:
            items.append(
                AdminRechargeRecordItem(
                    id=rr.id,
                    user_id=rr.user_id,
                    user_wallet_address=wallet,
                    user_email=email,
                    from_address=rr.from_address,
                    to_address=rr.to_address,
                    token_symbol=rr.token_symbol,
                    value=str(rr.value),
                    hash=rr.hash,
                    created_at=int(to_beijing_time(rr.created_at).timestamp() * 1000) if rr.created_at else 0,
                )
            )

        # 统计数据
        shanghai_tz = timezone(timedelta(hours=8))
        now = datetime.now(shanghai_tz)
        # 使用带时区的 datetime 进行查询
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        base_stat_query = (
            select(func.count(RechargeRecord.id), func.sum(RechargeRecord.value))
            .join(User, User.id == RechargeRecord.user_id, isouter=True)
        )

        async def get_stats(extra_conds):
            final_conds = conditions + extra_conds
            stmt = base_stat_query.where(*final_conds)
            res = await session.execute(stmt)
            return res.first()
        
        today_cnt, today_sum = await get_stats([RechargeRecord.created_at >= today_start])
        month_cnt, month_sum = await get_stats([RechargeRecord.created_at >= month_start])
        total_cnt, total_sum = await get_stats([])

        stats = AdminRechargeStatistics(
            today_amount=str(today_sum or 0),
            today_count=int(today_cnt or 0),
            month_amount=str(month_sum or 0),
            month_count=int(month_cnt or 0),
            total_amount=str(total_sum or 0),
            total_count=int(total_cnt or 0)
        )

        return SuccessResponse(
            data=AdminRechargeRecordListResponse(
                items=items, 
                total=int(total or 0), 
                page=page, 
                limit=limit,
                statistics=stats
            )
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": ErrorCode.INTERNAL_ERROR,
                "message": "获取充值记录失败",
                "data": str(e),
            },
        )
