from datetime import datetime, timezone, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from api.deps import get_db, get_current_admin
from models.admin import Admin
from models.user import User
from models.recharge_record import RechargeRecord
from models.withdraw_record import WithdrawRecord
from models.user_balance_log import UserBalanceLog
from schemas.response import SuccessResponse, ErrorCode
from schemas.admin_overview import AdminOverviewResponse


from utils.timezone import to_beijing_time, SHANGHAI_TZ

router = APIRouter(prefix="/admin/overview", tags=["管理员-概览"])


def fmt2(v: Decimal | None) -> str:
    if v is None:
        return "0.00"
    return f"{Decimal(v):.2f}"


@router.get(
    "",
    response_model=SuccessResponse[AdminOverviewResponse],
    status_code=status.HTTP_200_OK,
)
async def get_overview(
    session: AsyncSession = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    try:
        now = datetime.now(SHANGHAI_TZ)
        # 获取北京时间当天的起始时间，保持时区信息
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)

        total_users = await session.scalar(select(func.count(User.id)))
        today_users = await session.scalar(
            select(func.count(User.id)).where(User.created_at >= start, User.created_at < end)
        )

        total_recharge_val = await session.scalar(select(func.sum(RechargeRecord.value)))
        today_recharge_val = await session.scalar(
            select(func.sum(RechargeRecord.value)).where(
                RechargeRecord.created_at >= start, RechargeRecord.created_at < end
            )
        )

        total_withdraw_val = await session.scalar(
            select(func.sum(WithdrawRecord.value)).where(WithdrawRecord.audit_status == 1)
        )
        today_withdraw_val = await session.scalar(
            select(func.sum(WithdrawRecord.value)).where(
                WithdrawRecord.audit_status == 1,
                WithdrawRecord.created_at >= start,
                WithdrawRecord.created_at < end,
            )
        )

        # 盈利统计（trade_item = 3）
        total_profit_val = await session.scalar(
            select(func.sum(UserBalanceLog.value)).where(UserBalanceLog.trade_item == 3)
        )
        today_profit_val = await session.scalar(
            select(func.sum(UserBalanceLog.value)).where(
                UserBalanceLog.trade_item == 3,
                UserBalanceLog.updated_at >= start,
                UserBalanceLog.updated_at < end,
            )
        )

        data = AdminOverviewResponse(
            total_users=int(total_users or 0),
            today_users=int(today_users or 0),
            total_recharge=fmt2(total_recharge_val),
            today_recharge=fmt2(today_recharge_val),
            total_withdraw=fmt2(total_withdraw_val),
            today_withdraw=fmt2(today_withdraw_val),
            total_profit=fmt2(total_profit_val),
            today_profit=fmt2(today_profit_val),
        )

        return SuccessResponse(data=data)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": ErrorCode.INTERNAL_ERROR,
                "message": "获取概览数据失败",
                "data": str(e),
            },
        )

