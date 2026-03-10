"""
资产相关的 API 端点

提供用户资产查询接口
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
import json
from decimal import Decimal, ROUND_DOWN
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
import logging

from api.deps import get_db, get_current_user, get_redis_client
from redis_client import RedisClient
from schemas.asset import WithdrawApplyRequest, RechargeCallbackRequest, UserBalanceLogListResponse, UserBalanceLogItem, UserBalanceResponse, ExchangeBalanceItem
from services.balance_service import BalanceService
from models.distribution_handle_queue import DistributionHandleQueue
from services.data_dictionary_service import DataDictionaryService
from models.withdraw_record import WithdrawRecord
from models.user import User
from models.user_balance import UserBalance
from models.recharge_record import RechargeRecord
from models.user_balance_log import UserBalanceLog
from models.user_reward import UserReward
from models.user_reward_log import UserRewardLog
from models.user_exchange_api import UserExchangeApi
from config import settings
from utils.constants import Constants
from utils.aes_encryption import decrypt
from services.user_service import UserService
import httpx

# 配置日志
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/users", tags=["资产"])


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
    raise HTTPException(
        status_code=status_code_override or code,
        detail={"code": code, "message": message, "data": ""},
    )



@router.post(
    "/withdraw/apply",
    status_code=status.HTTP_200_OK,
    summary="提现申请",
    description="用户申请提现，仅支持USDT提现，提现金额需要扣除相应的手续费",
)
async def withdraw_apply(
    req: WithdrawApplyRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    redis_client: RedisClient = Depends(get_redis_client)
):
    user_service = UserService()
    data_dictionary_service = DataDictionaryService()

    lock_key = f"lock:withdraw_apply:{current_user.id}"
    try:
        if not current_user.email:
            api_err(400, "当前会员未绑定邮箱", status.HTTP_400_BAD_REQUEST)
        # 验证邮箱验证码
        """
        code_key = f"withdraw_code:{current_user.email.lower()}"
        cached_code = await redis_client.get(code_key)
        if not cached_code or cached_code != req.code:
            api_err(400, "验证码无效", status.HTTP_400_BAD_REQUEST)
        """   
        acquired = await redis_client.acquire_lock(lock_key, ttl_seconds=30)
        if not acquired:
            api_err(429, "重复提交，请稍后再试", status.HTTP_429_TOO_MANY_REQUESTS)

        quantity = req.quantity_decimal
        if quantity <= 0:
            api_err(400, "数量必须大于 0", status.HTTP_400_BAD_REQUEST)

        usdt_symbol = "USDT"

        # 校验可用奖励余额（user_reward）
        result_reward = await session.execute(
            select(UserReward).where(UserReward.user_id == current_user.id)
        )
        user_reward = result_reward.scalar_one_or_none()
        if not user_reward:
            api_err(400, "余额不足，无法提现", status.HTTP_400_BAD_REQUEST)

        available = user_reward.balance - user_reward.frozen_balance
        if available < quantity:
            api_err(400, "余额不足，无法提现", status.HTTP_400_BAD_REQUEST)

        # 冻结奖励余额
        user_reward.frozen_balance = user_reward.frozen_balance + quantity
        await session.flush()
        await session.refresh(user_reward)

        # 计算手续费
        poundage_quantity = await data_dictionary_service.get_data_dictionary_value(
            session=session,
            name="WITHDRAW_POUNDAGE_QUANTITY",
            default=Decimal("5"),
        )

        user = await user_service.get_user_by_id(
            user_id=current_user.id,
            session=session,
        )

        # 写入提现记录
        record = WithdrawRecord(
            user_id=current_user.id,
            address=user.wallet_address,
            token_symbol=usdt_symbol,
            value=quantity,
            poundage=poundage_quantity,
            actual_value=quantity - poundage_quantity,
            hash=None,
            audit_status=0,
            hash_status=0,
        )
        session.add(record)
        await session.flush()
        await session.refresh(record)
        await session.commit()
        await redis_client.release_lock(lock_key)

        return api_ok({"record_id": record.id})

    except HTTPException as http_exc:
        # 业务错误时释放锁（429 重复提交除外）
        if getattr(http_exc, "status_code", None) != status.HTTP_429_TOO_MANY_REQUESTS:
            await redis_client.release_lock(lock_key)
        raise
    except Exception as e:
        await session.rollback()
        await redis_client.release_lock(lock_key)
        api_err(500, "提现申请失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

@router.post(
    "/recharge/callback",
    status_code=status.HTTP_200_OK,
    summary="充值回调方法",
    description="用户充值成功后，会回调该接口，通知用户充值成功",
)
async def recharge_callback(
    req: RechargeCallbackRequest,
    session: AsyncSession = Depends(get_db)
):
    balance_service = BalanceService()
    data_dictionary_service = DataDictionaryService()

    try:

        # 获取接口密码信息
        password = await data_dictionary_service.get_data_dictionary_string(
            session=session,
            name="INTERFACE_PASSWORD",
        )

        # 校验密码
        if decrypt(req.password) != password:
            api_err(400, "密码错误", status.HTTP_400_BAD_REQUEST)

        # 判断hash是否在RechargeRecord中存在
        # 如果不存在写入记录
        # 如果存在，返回记录ID
        record = await session.scalar(
            select(RechargeRecord).where(RechargeRecord.hash == req.hash)
        )

        if record:
            return api_ok({"record_id": record.id})
        
        # 使用user_id查询用户是否存在
        user = await session.scalar(
            select(User).where(User.id == int(req.user_id))
        )
        if not user:
            api_err(400, "用户不存在", status.HTTP_400_BAD_REQUEST)

        if not record:
            record = RechargeRecord(
                user_id=user.id,
                hash=req.hash,
                from_address=req.from_address,
                to_address=req.to_address,
                token_symbol=req.token_symbol,
                value=req.amount_decimal
            )
            session.add(record)
            await session.flush()
            await session.refresh(record)

        # 增加用户余额
        await balance_service.add_user_balance(
            user_id=user.id,
            trade_item=Constants.TRADE_ITEM["DEPOSIT"],
            title=f"Recharge",
            amount=req.amount_decimal,
            source_id=record.id,
            session=session
        )

        distribution_handle_queue = DistributionHandleQueue(
            source_id=record.id,
            type=Constants.HANDLE_TYPE["RECHARGE"],
            handle_status=Constants.HANDLE_STATUS["UNPROCESSED"]
        )
        session.add(distribution_handle_queue)

        session.commit()

        return api_ok({"record_id": record.id})

    except HTTPException:
        raise
    except Exception as e:
        await session.rollback()
        api_err(500, "充值回调失败", status.HTTP_500_INTERNAL_SERVER_ERROR)


@router.get(
    "/balance",
    status_code=status.HTTP_200_OK,
    summary="获取用户余额",
    description="获取当前用户的余额信息",
)
async def get_user_balance(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db)
):
    balance_service = BalanceService()
    
    try:
        balance = await balance_service.get_or_create_balance(
            user_id=current_user.id,
            session=session
        )

        result_reward = await session.execute(
            select(UserReward).where(UserReward.user_id == current_user.id)
        )
        user_reward = result_reward.scalar_one_or_none()

        if user_reward:
            reward_balance = user_reward.balance
            reward_frozen = user_reward.frozen_balance
        else:
            reward_balance = Decimal("0")
            reward_frozen = Decimal("0")

        return api_ok(UserBalanceResponse(
            balance=str(balance.balance),
            frozen_balance=str(balance.frozen_balance),
            available_balance=str(balance.balance - balance.frozen_balance),
            reward_balance=str(reward_balance),
            reward_frozen_balance=str(reward_frozen),
            reward_available_balance=str(reward_balance - reward_frozen),
        ))
        
    except Exception as e:
        logger.error(f"获取用户余额失败: {str(e)}")
        api_err(500, "获取用户余额失败", status.HTTP_500_INTERNAL_SERVER_ERROR)


@router.get(
    "/balance/logs",
    status_code=status.HTTP_200_OK,
    summary="获取用户余额日志",
    description="获取当前用户的余额变动日志",
)
async def get_user_balance_logs(
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(20, ge=1, le=100, description="每页数量"),
    trade_item: Optional[int] = Query(None, description="交易项目"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db)
):
    try:
        # trade_item 为空或为 -1 时，查询两张日志表并合并
        if trade_item is None or trade_item == -1:
            balance_result = await session.execute(
                select(UserBalanceLog).where(UserBalanceLog.user_id == current_user.id)
            )
            reward_result = await session.execute(
                select(UserRewardLog).where(UserRewardLog.user_id == current_user.id)
            )
            balance_logs = list(balance_result.scalars().all())
            reward_logs = list(reward_result.scalars().all())

            all_logs = balance_logs + reward_logs
            all_logs.sort(key=lambda log: log.created_at, reverse=True)

            total = len(all_logs)
            start = (page - 1) * limit
            end = start + limit
            page_logs = all_logs[start:end]

            items = []
            for log in page_logs:
                items.append(UserBalanceLogItem(
                    trade_type=log.trade_type,
                    trade_item=log.trade_item,
                    value=str(log.value.quantize(Decimal("0.000001"), rounding=ROUND_DOWN)),
                    title=log.title,
                    created_at=log.created_at
                ))

            return api_ok(UserBalanceLogListResponse(
                items=items,
                total=total,
                page=page,
                limit=limit
            ))

        # trade_item 为 1 或 2 时，只查 user_reward_log
        if trade_item in (1, 2):
            conditions = [UserRewardLog.user_id == current_user.id]
            conditions.append(UserRewardLog.trade_item == trade_item)

            total = await session.scalar(
                select(func.count(UserRewardLog.id)).where(*conditions)
            )

            result = await session.execute(
                select(UserRewardLog)
                .where(*conditions)
                .order_by(UserRewardLog.created_at.desc())
                .offset((page - 1) * limit)
                .limit(limit)
            )
            logs = result.scalars().all()

            items = []
            for log in logs:
                items.append(UserBalanceLogItem(
                    trade_type=log.trade_type,
                    trade_item=log.trade_item,
                    value=str(log.value.quantize(Decimal("0.000001"), rounding=ROUND_DOWN)),
                    title=log.title,
                    created_at=log.created_at
                ))

            return api_ok(UserBalanceLogListResponse(
                items=items,
                total=total or 0,
                page=page,
                limit=limit
            ))

        # 其他 trade_item，只查 user_balance_log
        conditions = [UserBalanceLog.user_id == current_user.id]
        conditions.append(UserBalanceLog.trade_item == trade_item)
        
        total = await session.scalar(
            select(func.count(UserBalanceLog.id)).where(*conditions)
        )
        
        result = await session.execute(
            select(UserBalanceLog)
            .where(*conditions)
            .order_by(UserBalanceLog.created_at.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
        logs = result.scalars().all()
        
        items = []
        for log in logs:
            items.append(UserBalanceLogItem(
                trade_type=log.trade_type,
                trade_item=log.trade_item,
                value=str(log.value.quantize(Decimal("0.000001"), rounding=ROUND_DOWN)),
                title=log.title,
                created_at=log.created_at
            ))
            
        return api_ok(UserBalanceLogListResponse(
            items=items,
            total=total or 0,
            page=page,
            limit=limit
        ))
        
    except Exception as e:
        logger.error(f"获取用户余额日志失败: {str(e)}")
        api_err(500, "获取用户余额日志失败", status.HTTP_500_INTERNAL_SERVER_ERROR)


@router.get(
    "/points",
    status_code=status.HTTP_200_OK,
    summary="获取用户积分-供AI策略调用",
    description="获取指定用户的积分(余额)"
)
async def get_user_points(
    user_id: int = Query(..., description="用户ID"),
    session: AsyncSession = Depends(get_db)
):
    """
    根据用户ID获取用户积分(余额)
    """
    try:
        stmt = select(UserBalance).where(UserBalance.user_id == user_id)
        result = await session.execute(stmt)
        balance = result.scalar_one_or_none()
        
        points = 0.0
        if balance:
            points = float(balance.balance - balance.frozen_balance)
            
        return {"points": points}
    except Exception as e:
        logger.error(f"获取用户积分失败: {str(e)}")
        api_err(500, "获取用户积分失败", status.HTTP_500_INTERNAL_SERVER_ERROR)


@router.get(
    "/exchange/balance",
    status_code=status.HTTP_200_OK,
    summary="获取交易所余额",
    description="获取用户绑定交易所的账户余额"
)
async def get_exchange_balance(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db)
):
    try:
        # 获取用户绑定的所有交易所API信息
        stmt = select(UserExchangeApi).where(
            UserExchangeApi.user_id == current_user.id
        )
        result = await session.execute(stmt)
        exchange_apis = result.scalars().all()
        
        if not exchange_apis:
            return api_ok([], "未绑定任何交易所API")
            
        response_list = []
        
        # 交易所类型映射
        exchange_type_map = {
            0: "okx",
            1: "htx",
            2: "gate",
            3: "binance"
        }
        
        base_url = settings.AI_STRATEGY_URL
        if not base_url.endswith('/'):
            base_url += '/'
        url = f"{base_url}account/balance"

        async with httpx.AsyncClient() as client:
            for exchange_api in exchange_apis:
                platform_type = exchange_api.type
                exchange_name = exchange_type_map.get(platform_type, "unknown")
                
                try:
                    payload = {
                        "exchange": exchange_name,
                        "api_key": exchange_api.api_key,
                        "api_secret": exchange_api.secret_key,
                        "passphrase": exchange_api.password or "",
                        "sandbox": False
                    }
                    
                    response = await client.post(url, json=payload, timeout=10.0)
                    
                    if response.status_code != 200:
                        logger.error(f"调用策略接口获取余额失败: {response.text}")
                        response_list.append({
                            "platform_type": platform_type,
                            "currency": "USDT"
                        })
                        continue

                    data = response.json()
                    if data.get("success") and data.get("data"):
                        usdt_data = data["data"].get("USDT")
                        if usdt_data:
                            entry = {
                                "platform_type": platform_type,
                                "currency": "USDT",
                                "balance": str(usdt_data.get("total", 0)),
                                "available": str(usdt_data.get("free", 0)),
                                "frozen": str(usdt_data.get("used", 0))
                            }
                            response_list.append(entry)

                except Exception as e:
                    logger.error(f"获取交易所({exchange_api.type})余额失败: {str(e)}")
                    response_list.append({
                        "platform_type": exchange_api.type,
                        "items": []
                    })
            
        return api_ok(response_list)
        
    except Exception as e:
        logger.error(f"获取交易所余额系统错误: {str(e)}")
        api_err(500, "获取交易所余额失败", status.HTTP_500_INTERNAL_SERVER_ERROR)


