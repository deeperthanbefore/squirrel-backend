from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from api.deps import get_db, get_current_admin
from models.admin import Admin
from models.user_statistics import UserStatistics
from models.user import User
from models.recharge_record import RechargeRecord
from models.withdraw_record import WithdrawRecord
from schemas.response import SuccessResponse, ErrorCode
from schemas.user_statistics import AdminUserStatisticsItem, AdminUserStatisticsListResponse


router = APIRouter(prefix="/admin/user-statistics", tags=["管理员-用户统计"])


@router.get(
    "",
    response_model=SuccessResponse[AdminUserStatisticsListResponse],
    status_code=status.HTTP_200_OK,
)
async def list_user_statistics(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    email: Optional[str] = Query(None, description="用户邮箱"),
    session: AsyncSession = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    try:
        # 构建查询语句
        query = select(UserStatistics, User.email, User.nickname).join(
            User, User.id == UserStatistics.user_id, isouter=True
        )

        # 过滤条件
        if email:
            em = email.strip().lower()
            query = query.where(func.lower(User.email).like(f"%{em}%"))

        # 计算总数
        count_query = select(func.count(UserStatistics.id)).join(
            User, User.id == UserStatistics.user_id, isouter=True
        )
        if email:
            em = email.strip().lower()
            count_query = count_query.where(func.lower(User.email).like(f"%{em}%"))
        
        total = await session.scalar(count_query)

        # 列表查询
        result = await session.execute(
            query.order_by(UserStatistics.updated_at.desc(), UserStatistics.id.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
        rows = result.all()
        user_ids = [us.user_id for us, _, _ in rows]

        recharge_map = {}
        if user_ids:
            r_result = await session.execute(
                select(
                    RechargeRecord.user_id,
                    func.count(RechargeRecord.id),
                    func.sum(RechargeRecord.value),
                ).where(RechargeRecord.user_id.in_(user_ids)).group_by(RechargeRecord.user_id)
            )
            for uid, cnt, total_value in r_result.all():
                recharge_map[uid] = (int(cnt or 0), str(total_value or 0))

        withdraw_map = {}
        if user_ids:
            w_result = await session.execute(
                select(
                    WithdrawRecord.user_id,
                    func.count(WithdrawRecord.id),
                    func.sum(WithdrawRecord.value),
                ).where(
                    WithdrawRecord.user_id.in_(user_ids),
                    WithdrawRecord.audit_status == 1,
                ).group_by(WithdrawRecord.user_id)
            )
            for uid, cnt, total_value in w_result.all():
                withdraw_map[uid] = (int(cnt or 0), str(total_value or 0))

        items = []
        for us, email_val, nickname_val in rows:
            r_cnt, r_sum = recharge_map.get(us.user_id, (0, '0'))
            w_cnt, w_sum = withdraw_map.get(us.user_id, (0, '0'))
            items.append(
                AdminUserStatisticsItem(
                    id=us.id,
                    user_id=us.user_id,
                    user_email=email_val,
                    user_nickname=nickname_val,
                    direct_count=us.direct_count,
                    indirect_count=us.indirect_count,
                    team_count=us.team_count,
                    recharge_count=r_cnt,
                    recharge_total_value=r_sum,
                    withdraw_count=w_cnt,
                    withdraw_total_value=w_sum,
                )
            )

        return SuccessResponse(
            data=AdminUserStatisticsListResponse(items=items, total=int(total or 0), page=page, limit=limit)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": ErrorCode.INTERNAL_ERROR,
                "message": "获取团队统计失败",
                "data": str(e),
            },
        )
