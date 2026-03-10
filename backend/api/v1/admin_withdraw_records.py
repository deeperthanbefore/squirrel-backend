from fastapi import APIRouter, Depends, Query, HTTPException, status
from typing import Optional
from datetime import datetime, timezone, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from api.deps import get_db, get_current_admin
from models.admin import Admin
from models.withdraw_record import WithdrawRecord
from models.user import User
from schemas.response import SuccessResponse, ErrorCode
from schemas.withdraw_record import AdminWithdrawRecordItem, AdminWithdrawRecordListResponse
from utils.timezone import to_beijing_time


router = APIRouter(prefix="/admin/withdraw-records", tags=["管理员-提现记录管理"])


@router.get(
    "",
    response_model=SuccessResponse[AdminWithdrawRecordListResponse],
    status_code=status.HTTP_200_OK,
)
async def list_withdraw_records(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    email: Optional[str] = Query(None, description="用户邮箱"),
    audit_status: Optional[int] = Query(None),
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
        if audit_status is not None:
            conditions.append(WithdrawRecord.audit_status == audit_status)
        shanghai_tz = timezone(timedelta(hours=8))
        if start_time:
            try:
                st = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
                if st.tzinfo is None:
                    st = st.replace(tzinfo=shanghai_tz)
                else:
                    st = st.astimezone(shanghai_tz)
                conditions.append(WithdrawRecord.created_at >= st)
            except ValueError:
                pass
        if end_time:
            try:
                et = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
                if et.tzinfo is None:
                    et = et.replace(tzinfo=shanghai_tz)
                else:
                    et = et.astimezone(shanghai_tz)
                conditions.append(WithdrawRecord.created_at <= et)
            except ValueError:
                pass

        total = await session.scalar(
            select(func.count(WithdrawRecord.id))
            .join(User, User.id == WithdrawRecord.user_id, isouter=True)
            .where(*conditions)
        )

        result = await session.execute(
            select(WithdrawRecord, User.wallet_address, User.email)
            .join(User, User.id == WithdrawRecord.user_id, isouter=True)
            .where(*conditions)
            .order_by(WithdrawRecord.created_at.desc(), WithdrawRecord.id.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
        rows = result.all()

        items = []
        for wr, wallet, user_email in rows:
            items.append(
                AdminWithdrawRecordItem(
                    id=wr.id,
                    user_id=wr.user_id,
                    user_wallet_address=wallet,
                    user_email=user_email,
                    address=wr.address,
                    value=str(wr.value),
                    poundage=str(wr.poundage),
                    actual_value=str(wr.actual_value),
                    audit_status=wr.audit_status,
                    failed_reason=wr.failed_reason,
                    arrived_time=int(to_beijing_time(wr.arrived_time).timestamp() * 1000) if wr.arrived_time else None,
                    created_at=int(to_beijing_time(wr.created_at).timestamp() * 1000) if wr.created_at else 0,
                )
            )

        return SuccessResponse(
            data=AdminWithdrawRecordListResponse(items=items, total=int(total or 0), page=page, limit=limit)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": ErrorCode.INTERNAL_ERROR,
                "message": "获取提现记录失败",
                "data": str(e),
            },
        )
