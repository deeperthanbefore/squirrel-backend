import json
from decimal import Decimal
from datetime import datetime, timezone, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from api.deps import get_db, get_current_admin
from models.admin import Admin
from models.user import User
from models.user_balance import UserBalance
from models.user_balance_log import UserBalanceLog
from models.team_relation import TeamRelation
from models.recharge_record import RechargeRecord
from utils.constants import Constants
from schemas.response import SuccessResponse, ErrorCode
from schemas.admin_user import (
    AdminUserItem,
    AdminUserListResponse,
    AdminUserBalanceItem,
    AdminUserBalanceListResponse,
    AdminUserUpdate,
    TeamDetailItem,
    TeamDetailListResponse,
    AdminUserBalanceAdjustment,
)


from utils.timezone import to_beijing_time

router = APIRouter(prefix="/admin/users", tags=["管理员-用户管理"])


@router.get(
    "",
    response_model=SuccessResponse[AdminUserListResponse],
    status_code=status.HTTP_200_OK,
    summary="获取用户列表",
)
async def get_users(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    email: Optional[str] = Query(default=None, description="邮箱模糊查询"),
    referrer_email: Optional[str] = Query(default=None, description="推荐人邮箱模糊查询"),
    nickname: Optional[str] = Query(default=None, description="昵称模糊查询"),
    session: AsyncSession = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    try:
        Referrer = aliased(User)

        # 基础查询（用于 total 统计）
        base = (
            select(func.count(func.distinct(User.id)))
            .join(Referrer, Referrer.id == User.referrer_id, isouter=True)
        )

        # 条件构建
        if email:
            em = email.strip().lower()
            base = base.where(func.lower(User.email).like(f"%{em}%"))
        if referrer_email:
            rem = referrer_email.strip().lower()
            base = base.where(func.lower(Referrer.email).like(f"%{rem}%"))
        if nickname:
            nk = nickname.strip()
            base = base.where(User.nickname.like(f"%{nk}%"))

        total_scalar = await session.execute(base)
        total = total_scalar.scalar() or 0

        # 列表查询
        stmt = (
            select(
                User,
                Referrer.email.label("referrer_email"),
                UserBalance,
            )
            .join(Referrer, Referrer.id == User.referrer_id, isouter=True)
            .join(UserBalance, UserBalance.user_id == User.id, isouter=True)
        )
        if email:
            em = email.strip().lower()
            stmt = stmt.where(func.lower(User.email).like(f"%{em}%"))
        if referrer_email:
            rem = referrer_email.strip().lower()
            stmt = stmt.where(func.lower(Referrer.email).like(f"%{rem}%"))
        if nickname:
            nk = nickname.strip()
            stmt = stmt.where(User.nickname.like(f"%{nk}%"))

        stmt = stmt.order_by(User.id.desc()).offset((page - 1) * limit).limit(limit)
        result = await session.execute(stmt)
        rows = result.all()

        def to_str_decimal(val: Optional[Decimal]) -> str:
            return str(val or Decimal("0"))

        items = []
        for row in rows:
            u = row[0]
            ref_email = row[1]
            ub = row[2]
            
            balance = ub.balance if ub else Decimal("0")
            frozen = ub.frozen_balance if ub else Decimal("0")
            available = balance - frozen
            
            items.append(AdminUserItem(
                id=u.id,
                email=u.email,
                nickname=u.nickname,
                referrer_code=u.referrer_code,
                referrer_email=ref_email,
                wallet_address=u.wallet_address,
                rebate_ratio=float(u.rebate_ratio),
                rebate_ratio_type=u.rebate_ratio_type,
                enable_status=u.enable_status,
                created_at=int(to_beijing_time(u.created_at).timestamp() * 1000) if u.created_at else 0,
                balance=to_str_decimal(balance),
                frozen_balance=to_str_decimal(frozen),
                available_balance=to_str_decimal(available),
            ))
        return SuccessResponse(
            data=AdminUserListResponse(items=items, total=int(total or 0), page=page, limit=limit)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": ErrorCode.INTERNAL_ERROR,
                "message": "获取用户列表失败",
                "data": str(e),
            },
        )


@router.get(
    "/{user_id}/balances",
    response_model=SuccessResponse[AdminUserBalanceListResponse],
    status_code=status.HTTP_200_OK,
    summary="查询用户余额",
)
async def get_user_balances(
    user_id: int,
    session: AsyncSession = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    try:
        exists = await session.scalar(select(User.id).where(User.id == user_id))
        if not exists:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": ErrorCode.USER_NOT_FOUND,
                    "message": "用户不存在",
                    "data": json.dumps({"user_id": user_id}),
                },
            )

        result = await session.execute(
            select(UserBalance).where(UserBalance.user_id == user_id)
        )
        balances = result.scalars().all()

        items = []
        for b in balances:
            available = (b.balance or Decimal("0")) - (b.frozen_balance or Decimal("0"))
            items.append(
                AdminUserBalanceItem(
                    balance=str(b.balance or Decimal("0")),
                    frozen_balance=str(b.frozen_balance or Decimal("0")),
                    available_balance=str(available),
                )
            )

        return SuccessResponse(data=AdminUserBalanceListResponse(items=items))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": ErrorCode.INTERNAL_ERROR,
                "message": "查询用户余额失败",
                "data": str(e),
            },
        )


@router.put(
    "/{user_id}",
    response_model=SuccessResponse[None],
    status_code=status.HTTP_200_OK,
    summary="更新用户信息",
)
async def update_user(
    user_id: int,
    user_in: AdminUserUpdate,
    session: AsyncSession = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    try:
        user = await session.get(User, user_id)
        if not user:
             raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": ErrorCode.USER_NOT_FOUND,
                    "message": "用户不存在",
                    "data": json.dumps({"user_id": user_id}),
                },
            )

        if user_in.rebate_ratio is not None:
            user.rebate_ratio = Decimal(str(user_in.rebate_ratio))
        if user_in.rebate_ratio_type is not None:
            user.rebate_ratio_type = user_in.rebate_ratio_type
        if user_in.enable_status is not None:
            user.enable_status = user_in.enable_status

        await session.commit()
        return SuccessResponse(data=None)
    except HTTPException:
        raise
    except Exception as e:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": ErrorCode.INTERNAL_ERROR,
                "message": "更新用户信息失败",
                "data": str(e),
            },
        )


@router.get(
    "/{user_id}/team-details",
    response_model=SuccessResponse[TeamDetailListResponse],
    status_code=status.HTTP_200_OK,
    summary="获取用户团队详情",
)
async def get_team_details(
    user_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    try:
        # 计算总数
        count_stmt = select(func.count()).where(TeamRelation.user_id == user_id)
        total = await session.scalar(count_stmt) or 0

        stmt = (
            select(
                TeamRelation.level,
                User.email,
                func.coalesce(func.sum(RechargeRecord.value), 0).label("total_recharge")
            )
            .join(User, TeamRelation.subordinate_id == User.id)
            .outerjoin(RechargeRecord, TeamRelation.subordinate_id == RechargeRecord.user_id)
            .where(TeamRelation.user_id == user_id)
            .group_by(TeamRelation.level, User.email)
            .order_by(TeamRelation.level, User.email)
            .offset((page - 1) * limit)
            .limit(limit)
        )
        
        result = await session.execute(stmt)
        rows = result.all()
        
        items = []
        for row in rows:
            items.append(
                TeamDetailItem(
                    level=row.level,
                    email=row.email,
                    total_recharge=str(row.total_recharge)
                )
            )
            
        return SuccessResponse(data=TeamDetailListResponse(items=items, total=total, page=page, limit=limit))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": ErrorCode.INTERNAL_ERROR,
                "message": "获取团队详情失败",
                "data": str(e),
            },
        )

@router.post(
    "/{user_id}/balance",
    response_model=SuccessResponse[dict],
    summary="管理员调整用户余额"
)
async def adjust_user_balance(
    user_id: int,
    request: AdminUserBalanceAdjustment,
    session: AsyncSession = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    try:
        # Check user existence
        user = await session.get(User, user_id)
        if not user:
            raise HTTPException(status_code=404, detail={"code": ErrorCode.NOT_FOUND, "message": "用户不存在"})
        
        # Get balance with lock
        stmt = select(UserBalance).where(UserBalance.user_id == user_id).with_for_update()
        result = await session.execute(stmt)
        user_balance = result.scalar_one_or_none()
        
        if not user_balance:
            # Create if not exists
            user_balance = UserBalance(user_id=user_id, balance=Decimal("0"), frozen_balance=Decimal("0"))
            session.add(user_balance)
            await session.flush()
            
        amount = Decimal(request.amount)
        if amount <= 0:
             raise HTTPException(status_code=400, detail={"code": ErrorCode.PARAM_ERROR, "message": "金额必须大于0"})
             
        before_balance = user_balance.balance
        
        if request.operation_type == 0: # Add
            user_balance.balance += amount
            trade_type = Constants.TRADE_TYPE["INCOME"]
            title = "系统增加余额"
        elif request.operation_type == 1: # Subtract
            if user_balance.balance < amount:
                raise HTTPException(status_code=400, detail={"code": ErrorCode.PARAM_ERROR, "message": "余额不足"})
            user_balance.balance -= amount
            trade_type = Constants.TRADE_TYPE["EXPENSE"]
            title = "系统扣除余额"
        else:
            raise HTTPException(status_code=400, detail={"code": ErrorCode.PARAM_ERROR, "message": "无效的操作类型"})
            
        after_balance = user_balance.balance
        
        # Log
        log = UserBalanceLog(
            user_id=user_id,
            trade_type=trade_type,
            trade_item=Constants.TRADE_ITEM["SYSTEM_ADJUSTMENT"],
            value=amount,
            before_balance=before_balance,
            after_balance=after_balance,
            title=title,
            note=request.remark,
            source_id=0 
        )
        session.add(log)
        await session.commit()
        
        return SuccessResponse(data={"status": "ok"})
        
    except HTTPException:
        await session.rollback()
        raise
    except Exception as e:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": ErrorCode.INTERNAL_ERROR,
                "message": "调整余额失败",
                "data": str(e),
            },
        )
