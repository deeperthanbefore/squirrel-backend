"""
用户策略相关的 API 端点
"""
import logging
import json
import httpx
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from decimal import Decimal

from api.deps import get_db, get_current_user, get_redis_client
from config import settings
from models.strategy_config import StrategyConfig
from models.coin_info import CoinInfo
from models.user_strategy import UserStrategy
from models.user import User
from models.user_position import UserPosition
from models.user_exchange_api import UserExchangeApi
from redis_client import RedisClient
from schemas.strategy_config import StrategyConfigResponse
from schemas.user_strategy import (
    UserStrategyCreateRequest,
    UserStrategyIdRequest,
    UserStrategyModifyRequest,
    UpdatePositionDataRequest,
    UserStrategyListResponseWrapper,
    UserStrategyListResponse,
    UserStrategyDetailResponse
)
from schemas.response import SuccessResponse
from typing import List
from models.user_position_detail import UserPositionDetail
from services.balance_service import BalanceService
from services.data_dictionary_service import DataDictionaryService
from utils.constants import Constants

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/user/strategy", tags=["用户策略"])

def api_ok(data=None, message: str = ""):
    if data is None:
        s = ""
    elif isinstance(data, str):
        s = data
    else:
        payload = data if isinstance(data, (dict, list)) else (data.model_dump(by_alias=True) if hasattr(data, "model_dump") else data)
        s = json.dumps(payload, ensure_ascii=False, default=str)
    return {"code": 200, "message": message, "data": s}

def api_err(code: int, message: str, status_code_override: int | None = None):
    raise HTTPException(
        status_code=status_code_override or code,
        detail={"code": code, "message": message, "data": ""},
    )

@router.get(
    "/default-config",
    summary="获取默认策略配置",
    description="获取默认策略配置信息，只返回一条数据"
)
async def get_strategy_config(session: AsyncSession = Depends(get_db)):
    """
    获取默认策略配置
    """
    try:
        result = await session.execute(select(StrategyConfig).limit(1))
        config = result.scalar_one_or_none()
        
        if not config:
            return api_ok(None, "暂无策略配置")
            
        # Convert to Pydantic model
        response_data = StrategyConfigResponse.model_validate(config)
        return api_ok(response_data)
        
    except Exception as e:
        logger.error(f"获取策略配置失败: {str(e)}")
        api_err(500, "获取策略配置失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

@router.get(
    "/platform-options",
    summary="获取交易平台选项",
    description="获取支持的交易平台列表"
)
async def get_platform_options():
    """
    获取交易平台选项
    """
    options = [
        {"value": 0, "label": "欧易"},
        {"value": 1, "label": "火币"},
        {"value": 2, "label": "Gate.io"},
        {"value": 3, "label": "币安"},
    ]
    return api_ok(options)

@router.get(
    "/trading-pairs",
    summary="获取交易对列表",
    description="获取所有支持的交易对，按名称分组，包含支持的平台列表"
)
async def get_trading_pairs(session: AsyncSession = Depends(get_db)):
    """
    获取交易对列表
    """
    try:
        # 查询所有未删除的币种信息
        stmt = select(CoinInfo).where(
            (CoinInfo.delete_status == 0) | (CoinInfo.delete_status.is_(None))
        )
        result = await session.execute(stmt)
        coins = result.scalars().all()
        
        # 分组处理
        grouped_coins = {}
        for coin in coins:
            if coin.name not in grouped_coins:
                grouped_coins[coin.name] = {
                    "name": coin.name,
                    "symbol": coin.symbol,
                    "icon_url": coin.icon_url,
                    "ranking": coin.ranking,
                    "platform_types": []
                }
            
            # 添加平台类型
            if coin.platform_type is not None:
                grouped_coins[coin.name]["platform_types"].append(coin.platform_type)
        
        # 转换为列表并去重平台类型
        data_items = []
        for item in grouped_coins.values():
            item["platform_types"] = sorted(list(set(item["platform_types"])))
            data_items.append(item)
            
        # 按 ranking 排序，ranking 为空的排在最后
        data_items.sort(key=lambda x: (x.get("ranking") if x.get("ranking") is not None else 999999))
        
        return api_ok(data_items)
        
    except Exception as e:
        logger.error(f"获取交易对列表失败: {str(e)}")
        api_err(500, "获取交易对列表失败", status.HTTP_500_INTERNAL_SERVER_ERROR)


@router.post(
    "/update_position_data",
    status_code=status.HTTP_200_OK,
    summary="更新持仓数据-供AI策略调用",
    description="更新用户策略的持仓数据，包括仓位信息和交易明细，以及策略状态"
)
async def update_position_data(
    request: UpdatePositionDataRequest,
    session: AsyncSession = Depends(get_db)
):
    """
    更新持仓数据
    1. 验证策略是否存在且属于当前用户
    2. 更新或创建 UserPosition
    3. 创建 UserPositionDetail
    4. 更新 UserStrategy 的 strategy_status
    """
    logger.info(f"Update Position Data Request: {request.model_dump_json()}")
    
    # 1. 验证策略
    stmt = select(UserStrategy).where(UserStrategy.id == request.strategy_id)
    result = await session.execute(stmt)
    strategy = result.scalar_one_or_none()
    
    if not strategy:
        api_err(404, "策略不存在", status.HTTP_404_NOT_FOUND)
        
    if strategy.user_id != request.user_id:
        api_err(403, "无权操作此策略", status.HTTP_403_FORBIDDEN)
        
    try:
        # 2. 更新或创建 UserPosition
        pos_stmt = select(UserPosition).where(
            UserPosition.user_id == request.user_id,
            UserPosition.user_strategy_id == strategy.id
        )
        pos_result = await session.execute(pos_stmt)
        user_position = pos_result.scalar_one_or_none()
        
        if not user_position:
            user_position = UserPosition(
                user_id=request.user_id,
                user_strategy_id=strategy.id
            )
            session.add(user_position)
            
        # 更新 UserPosition 字段
        if request.total_position_cost is not None:
            user_position.total_amount = request.total_position_cost
        if request.total_position_amount is not None:
            user_position.total_quantity = request.total_position_amount
        if request.profit_loss is not None:
            user_position.profit_loss = request.profit_loss
        if request.change_percent is not None:
            user_position.change_percent = request.change_percent
        if request.profit_loss_percent is not None:
            user_position.profit_loss_percent = request.profit_loss_percent
        if request.avg_position_price is not None:
            user_position.average_price = request.avg_position_price
        if request.current_add_position_times is not None:
            user_position.current_add_position_times = request.current_add_position_times
        if request.current_order_count is not None:
            user_position.current_order_count = request.current_order_count
        if request.current_cycle is not None:
            user_position.current_cycle_count = request.current_cycle
        if request.initial_price is not None:
            user_position.initial_price = request.initial_price
        if request.last_position_amount is not None:
            user_position.last_position_quantity = request.last_position_amount
        if request.highest_price is not None:
            user_position.highest_price = request.highest_price
        if request.lowest_price is not None:
            user_position.lowest_price = request.lowest_price
        if request.pending_order_id is not None:
            user_position.pending_order_id = request.pending_order_id
            
        await session.flush() # 确保 user_position.id 可用

        if request.status is not None:
            strategy.ai_strategy_status = request.status
        if request.is_add_paused is not None:
            strategy.averaging_down_status = 0 if request.is_add_paused else 1
        if request.strategy_status is not None:
            strategy.strategy_status = request.strategy_status
        if request.is_paused is not None and request.strategy_status != 2:
            strategy.strategy_status = 0 if request.is_paused else 1
        if request.msg is not None:
            strategy.msg = request.msg 
        
        # 3. 创建 UserPositionDetail (如果有明细数据)
        if request.detail_order_id and str(request.detail_order_id).strip():
            position_detail = UserPositionDetail(
                user_id=request.user_id,
                user_position_id=user_position.id,
                user_strategy_id=strategy.id,
                order_id=request.detail_order_id,
                trade_type=request.detail_trade_type if request.detail_trade_type is not None else 0,
                amount=request.detail_amount if request.detail_amount is not None else 0,
                quantity=request.detail_quantity if request.detail_quantity is not None else 0,
                average_price=request.detail_average_price if request.detail_average_price is not None else 0,
                trade_status=request.detail_trade_status if request.detail_trade_status is not None else 0,
                profit_loss=request.detail_profit_loss if request.detail_profit_loss is not None else 0,
                current_cycle_count=request.current_cycle if request.current_cycle is not None else 0,
            )
            session.add(position_detail)
            await session.flush() # 确保 position_detail.id 可用

            if position_detail.trade_type == 1 and position_detail.profit_loss is not None and position_detail.profit_loss > 0:
                # 有卖出订单时，计算平台佣金
                balance_service = BalanceService()
                data_dictionary_service = DataDictionaryService()
                commission_ratio = await data_dictionary_service.get_data_dictionary_value(
                    session=session,
                    name="PLATFORM_COMMISSION_RATIO",
                    default=Decimal("0.3"),
                )
                commission = (Decimal(str(position_detail.profit_loss)) * commission_ratio).quantize(Decimal("0.000000"))
                if commission > 0:
                    await balance_service.deduct_user_balance(
                        user_id=request.user_id,
                        trade_item=Constants.TRADE_ITEM["PROFIT_COMMISSION"],
                        title="平台佣金",
                        amount=commission,
                        source_id=position_detail.id,
                        session=session
                    )
                        

        await session.commit()
        return api_ok(None, "持仓数据更新成功")
        
    except Exception as e:
        logger.error(f"更新持仓数据失败: {e}")
        await session.rollback()
        api_err(500, "更新持仓数据失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

@router.get(
    "/ai/strategies",
    response_model=SuccessResponse[list],
    status_code=status.HTTP_200_OK,
    summary="获取策略配置与状态-供AI策略调用",
    description="查询运行中或暂停中的策略，返回每条策略的 config 与 state"
)
async def get_ai_strategies(
    session: AsyncSession = Depends(get_db)
):
    stmt = (
        select(UserStrategy, UserPosition)
        .outerjoin(
            UserPosition,
            and_(
                UserPosition.user_strategy_id == UserStrategy.id,
                UserPosition.user_id == UserStrategy.user_id,
            ),
        )
        .where(
            UserStrategy.delete_status == 0,
            UserStrategy.strategy_status.in_([0, 1]),
        )
    )
    result = await session.execute(stmt)
    rows = result.all()
    if not rows:
        return SuccessResponse(data=[])

    data_dictionary_service = DataDictionaryService()
    profit_points_ratio = await data_dictionary_service.get_data_dictionary_value(
        session=session,
        name="PLATFORM_COMMISSION_RATIO",
        default=Decimal("0.3"),
    )
    sandbox_value = await data_dictionary_service.get_data_dictionary_value(
        session=session,
        name="STRATEGY_SANDBOX",
        default="false",
    )
    is_sandbox = str(sandbox_value).lower() == "true"

    user_ids = {strategy.user_id for strategy, _ in rows}
    platform_types = {strategy.platform_type for strategy, _ in rows if strategy.platform_type is not None}
    api_map: dict[tuple[int, int], UserExchangeApi] = {}
    if user_ids and platform_types:
        api_stmt = select(UserExchangeApi).where(
            UserExchangeApi.user_id.in_(user_ids),
            UserExchangeApi.type.in_(platform_types),
        )
        api_result = await session.execute(api_stmt)
        for api in api_result.scalars().all():
            api_map[(api.user_id, api.type)] = api

    exchange_map = {
        0: "okx",
        1: "htx",
        2: "gate",
        3: "binance",
    }

    items = []
    for strategy, position in rows:
        exchange_code = exchange_map.get(strategy.platform_type, "okx")
        user_api = api_map.get((strategy.user_id, strategy.platform_type))

        drop_list = [
            float(strategy.one_averaging_down or 0) * 0.01,
            float(strategy.two_averaging_down or 0) * 0.01,
            float(strategy.three_averaging_down or 0) * 0.01,
            float(strategy.four_averaging_down or 0) * 0.01,
            float(strategy.five_averaging_down or 0) * 0.01,
            float(strategy.six_averaging_down or 0) * 0.01,
            float(strategy.seven_averaging_down or 0) * 0.01,
            float(strategy.eight_averaging_down or 0) * 0.01,
            float(strategy.nine_averaging_down or 0) * 0.01,
            float(strategy.ten_averaging_down or 0) * 0.01,
        ]

        config = {
            "user_id": strategy.user_id,
            "strategy_id": strategy.id,
            "exchange": exchange_code,
            "symbol": strategy.symbol or "",
            "first_position": float(strategy.first_position) if strategy.first_position else 0,
            "initial_drop_ratio": (float(strategy.initial_position_decline) * 0.01) if strategy.initial_position_decline else 0.03,
            "position_multiplier": float(strategy.averaging_down_multiple) if strategy.averaging_down_multiple else 2.0,
            "max_add_position_times": strategy.max_order_count if strategy.max_order_count else 10,
            "add_position_drop_list": drop_list,
            "up_adjust_ratio": (float(strategy.upside_ratio) * 0.01) if strategy.upside_ratio else 0.005,
            "take_profit_ratio": (float(strategy.profit_taking_ratio) * 0.01) if strategy.profit_taking_ratio else 0.015,
            "down_adjust_ratio": (float(strategy.downside_ratio) * 0.01) if strategy.downside_ratio else 0.001,
            "max_cycle_times": strategy.max_cycle_count if strategy.max_cycle_count else 10,
            "strategy_type": "single" if strategy.decline_type == 1 else "cycle",
            "stop_buy_drop_ratio": (float(strategy.stop_buy_decline) * 0.01) if strategy.stop_buy_decline else 0,
            "cycle_entry_drop": (float(strategy.cycle_entry_decline) * 0.01) if strategy.cycle_entry_decline else 0,
            "cycle_entry_callback": (float(strategy.cycle_entry_callback) * 0.01) if strategy.cycle_entry_callback else 0,
            "api_key": user_api.api_key if user_api else "",
            "api_secret": user_api.secret_key if user_api else "",
            "passphrase": user_api.password if (user_api and user_api.password) else "",
            "sandbox": is_sandbox,
            "profit_points_ratio": float(profit_points_ratio),
        }

        state = {
            "status": strategy.ai_strategy_status,
            "is_paused": (strategy.strategy_status == 0),
            "is_add_paused": (strategy.averaging_down_status == 0),
            "current_cycle": int(position.current_cycle_count) if (position and position.current_cycle_count is not None) else 0,
            "current_add_position_times": int(position.current_add_position_times) if (position and position.current_add_position_times is not None) else 0,
            "current_order_count": int(position.current_order_count) if (position and position.current_order_count is not None) else 0,
            "initial_price": float(position.initial_price or 0) if position else 0,
            "avg_position_price": float(position.average_price or 0) if position else 0,
            "total_position_amount": float(position.total_quantity or 0) if position else 0,
            "total_position_cost": float(position.total_amount or 0) if position else 0,
            "last_position_amount": float(position.last_position_quantity or 0) if position else 0,
            "highest_price": float(position.highest_price or 0) if position else 0,
            "lowest_price": float(position.lowest_price or 0) if position else 0,
            "pending_order_id": position.pending_order_id if position else None,
        }

        items.append({"config": config, "state": state})

    return SuccessResponse(data=items)


@router.get(
    "/list",
    response_model=SuccessResponse[List[UserStrategyListResponse]],
    status_code=status.HTTP_200_OK,
    summary="获取用户策略列表",
    description="获取当前用户的策略列表，需要调用外部AI服务"
)
async def get_user_strategy_list(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db)
):
    """
    获取用户策略列表
    1. 调用 AI 策略服务获取策略列表
    2. 转换状态字段
    3. 映射到 UserStrategyListResponse
    """
    try:
        # 构造请求参数
        params = {"user_id": current_user.id}
        
        # 调用 AI 策略接口
        base_url = settings.AI_STRATEGY_URL
        if not base_url.endswith('/'):
            base_url += '/'
        url = f"{base_url}strategy/list"
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(url, params=params, timeout=10.0)
            except httpx.RequestError as exc:
                logger.error(f"请求外部接口失败: {exc}")
                api_err(500, "连接策略服务失败", status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            if response.status_code != 200:
                logger.error(f"调用获取策略列表接口返回错误状态码: {response.status_code}, {response.text}")
                api_err(500, "策略服务返回错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
                
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                logger.error(f"解析响应JSON失败: {response.text}")
                api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            if not isinstance(response_data.get("success"), bool):
                api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
            if not response_data.get("success", False):
                api_err(400, response_data.get("message", "获取策略列表失败"), status.HTTP_400_BAD_REQUEST)
            if "count" not in response_data or not isinstance(response_data.get("count"), int):
                api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
            strategies_val = response_data.get("strategies")
            if not isinstance(strategies_val, list):
                api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
                
            strategies = response_data.get("strategies", [])
            if response_data.get("count") != len(strategies):
                api_err(500, "策略服务响应数据不一致", status.HTTP_500_INTERNAL_SERVER_ERROR)
            if not strategies:
                return SuccessResponse(data=[])
            
            exchange_map = {
                "okx": 0,
                "htx": 1,
                "gate": 2,
                "binance": 3
            }
            for s in strategies:
                required_keys = [
                    "user_id", "strategy_id", "exchange", "symbol", "status",
                    "total_position_cost", "total_position_amount", "profit", "profit_ratio",
                    "current_order_count", "current_cycle", "change_ratio",
                    "current_price", "avg_position_price"
                ]
                for k in required_keys:
                    if k not in s:
                        api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
                if not isinstance(s.get("user_id"), int) or not isinstance(s.get("strategy_id"), int):
                    api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
                if s.get("user_id") != current_user.id:
                    api_err(500, "策略服务响应数据不一致", status.HTTP_500_INTERNAL_SERVER_ERROR)
                if not isinstance(s.get("exchange"), str) or s.get("exchange") not in exchange_map:
                    api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
                if not isinstance(s.get("symbol"), str) or not isinstance(s.get("status"), str):
                    api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
                def _is_num(v):
                    return isinstance(v, (int, float))
                if not _is_num(s.get("total_position_cost")) or not _is_num(s.get("total_position_amount")):
                    api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
                if not _is_num(s.get("profit")) or not _is_num(s.get("profit_ratio")) or not _is_num(s.get("change_ratio")):
                    api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
                # if not isinstance(s.get("current_order_count"), int) or not isinstance(s.get("current_cycle"), int):
                #     api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
                cp = s.get("current_price")
                ap = s.get("avg_position_price")
                if cp is not None and not _is_num(cp):
                    api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
                if ap is not None and not _is_num(ap):
                    api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            # 字段映射转换
            result_strategies = []
            
            # 查询所有相关的本地策略状态
            strategy_ids = [s.get("strategy_id") for s in strategies if s.get("strategy_id")]
            local_strategies_map = {}
            if strategy_ids:
                stmt = select(UserStrategy).where(UserStrategy.id.in_(strategy_ids))
                result = await session.execute(stmt)
                local_strategies = result.scalars().all()
                local_strategies_map = {s.id: s for s in local_strategies}
            
            for strategy in strategies:
                strategy_id = strategy.get("strategy_id")
                local_strategy = local_strategies_map.get(strategy_id)
                
                if not local_strategy:
                    # 如果本地没有策略，则跳过
                    continue

                strategy_status = local_strategy.strategy_status
                averaging_down_status = local_strategy.averaging_down_status
                
                # 获取平台类型
                exchange_str = strategy.get("exchange")
                platform_type = exchange_map.get(exchange_str, 0) # 默认为0(okx)或者其他默认值，这里暂设为0
                
                # 获取更新时间
                updated_time = local_strategy.updated_at
                decline_type = local_strategy.decline_type


                # 构建返回对象
                mapped_strategy = UserStrategyListResponse(
                    strategy_id=strategy_id,
                    platform_type=platform_type,
                    symbol=strategy.get("symbol"),
                    total_amount=float(strategy.get("total_position_cost") or 0),
                    total_quantity=float(strategy.get("total_position_amount") or 0),
                    profit_loss=float(strategy.get("profit") or 0),
                    profit_loss_percent=round(float(strategy.get("profit_ratio") or 0) * 100, 4),
                    change_percent=round(float(strategy.get("change_ratio") or 0) * 100, 4),
                    average_price=float(strategy.get("avg_position_price") or 0),
                    current_order_count=strategy.get("current_order_count") if "current_order_count" in strategy else 0,
                    current_cycle_count=strategy.get("current_cycle", 0),
                    current_price=float(strategy.get("current_price") or 0),
                    strategy_status=strategy_status,
                    averaging_down_status=averaging_down_status,
                    updated_time=updated_time,
                    decline_type=decline_type,
                )
                         
                result_strategies.append(mapped_strategy)
                    
            return SuccessResponse(data=result_strategies)
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取策略列表失败: {str(e)}")
        api_err(500, "获取策略列表失败", status.HTTP_500_INTERNAL_SERVER_ERROR)


@router.post(
    "/create",
    status_code=status.HTTP_200_OK,
    summary="新建用户策略",
    description="创建新的用户交易策略"
)
async def create_strategy(
    request: UserStrategyCreateRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    redis_client: RedisClient = Depends(get_redis_client)
):
    """
    新建用户策略接口
    """
    # 防重复提交锁 (3秒)
    lock_key = f"create_strategy_lock:{current_user.id}"
    is_locked = await redis_client.set(lock_key, "1", expire=3, nx=True)
    if not is_locked:
        api_err(400, "操作太频繁，请稍后再试", status.HTTP_400_BAD_REQUEST)

    try:
        # 1. 检查用户余额
        balance_service = BalanceService()
        data_dictionary_service = DataDictionaryService()
        user_balance = await balance_service.get_or_create_balance(current_user.id, session)
        available_balance = user_balance.balance - user_balance.frozen_balance
        
        create_strategy_min_balance = await data_dictionary_service.get_data_dictionary_value(
            session=session,
            name="CREATE_STRATEGY_MIN_BALANCE",
            default=Decimal("10"),
        )
        if available_balance < create_strategy_min_balance:
            api_err(400, f"账户余额不足{create_strategy_min_balance}U，无法创建策略", status.HTTP_400_BAD_REQUEST)
            
        raw_symbol = (request.symbol or "").strip()
        normalized_symbol = raw_symbol.replace("/", "").upper()
        formatted_symbol = raw_symbol
        if ("/" not in raw_symbol) and normalized_symbol.endswith("USDT") and (len(normalized_symbol) > 4):
            formatted_symbol = normalized_symbol[:-4] + "/USDT"

        # 1.5 检查是否存在相同交易所相同币种的策略
        check_stmt = select(func.count(UserStrategy.id)).where(
            UserStrategy.user_id == current_user.id,
            UserStrategy.platform_type == request.platform_type,
            UserStrategy.symbol == formatted_symbol,
            UserStrategy.delete_status == 0,
            UserStrategy.strategy_status.in_([0, 1])
        )
        check_result = await session.execute(check_stmt)
        if (check_result.scalar_one() or 0) > 0:
            api_err(400, "该交易对已存在运行中或暂停中的策略", status.HTTP_400_BAD_REQUEST)

        # 2. 查询币种名称
        stmt = select(CoinInfo).where(
            CoinInfo.platform_type == request.platform_type,
            CoinInfo.symbol == normalized_symbol,
            (CoinInfo.delete_status == 0) | (CoinInfo.delete_status.is_(None))
        ).limit(1)
        result = await session.execute(stmt)
        coin_info = result.scalar_one_or_none()
        
        if not coin_info:
            api_err(404, "未找到对应的币种信息", status.HTTP_404_NOT_FOUND)
        
        # 2.5 检查是否绑定对应交易所API
        api_stmt = select(UserExchangeApi).where(
            UserExchangeApi.user_id == current_user.id,
            UserExchangeApi.type == request.platform_type
        )
        api_result = await session.execute(api_stmt)
        user_api = api_result.scalar_one_or_none()
        if not user_api:
            api_err(400, "未绑定交易所API，无法创建策略", status.HTTP_400_BAD_REQUEST)
            
        # 3. 创建策略
        strategy = UserStrategy(
            user_id=current_user.id,
            platform_type=request.platform_type,
            first_position=request.first_position,
            name=coin_info.name,
            symbol=formatted_symbol,
            initial_position_decline=request.initial_position_decline,
            averaging_down_ratio=request.averaging_down_ratio,
            averaging_down_multiple=request.averaging_down_multiple,
            upside_ratio=request.upside_ratio,
            profit_taking_ratio=request.profit_taking_ratio,
            downside_ratio=request.downside_ratio,
            decline_type=request.decline_type,
            max_cycle_count=request.max_cycle_count,
            stop_buy_decline=request.stop_buy_decline,
            cycle_entry_decline=request.cycle_entry_decline,
            cycle_entry_callback=request.cycle_entry_callback,
            max_order_count=request.max_order_count,
            one_averaging_down=request.one_averaging_down,
            two_averaging_down=request.two_averaging_down,
            three_averaging_down=request.three_averaging_down,
            four_averaging_down=request.four_averaging_down,
            five_averaging_down=request.five_averaging_down,
            six_averaging_down=request.six_averaging_down,
            seven_averaging_down=request.seven_averaging_down,
            eight_averaging_down=request.eight_averaging_down,
            nine_averaging_down=request.nine_averaging_down,
            ten_averaging_down=request.ten_averaging_down,
            averaging_down_status=1,  # 默认 1
            strategy_status=1,        # 默认 1
            delete_status=0           # 默认 0
        )
        
        session.add(strategy)
        await session.flush()
        
        # 4. 调用AI策略接口

        # 构造补仓跌幅列表
        drop_list = [
            float(strategy.one_averaging_down or 0) * 0.01,
            float(strategy.two_averaging_down or 0) * 0.01,
            float(strategy.three_averaging_down or 0) * 0.01,
            float(strategy.four_averaging_down or 0) * 0.01,
            float(strategy.five_averaging_down or 0) * 0.01,
            float(strategy.six_averaging_down or 0) * 0.01,
            float(strategy.seven_averaging_down or 0) * 0.01,
            float(strategy.eight_averaging_down or 0) * 0.01,
            float(strategy.nine_averaging_down or 0) * 0.01,
            float(strategy.ten_averaging_down or 0) * 0.01,
        ]

        # 转换交易所类型
        exchange_map = {
            0: "okx",      # 欧易
            1: "htx",      # 火币
            2: "gate",     # Gate.io
            3: "binance",  # 币安
        }
        exchange_code = exchange_map.get(strategy.platform_type, "okx")

        # 获取平台佣金比例
        profit_points_ratio = await data_dictionary_service.get_data_dictionary_value(
            session=session,
            name="PLATFORM_COMMISSION_RATIO",
            default=Decimal("0.3"),
        )
        
        # 获取沙盒模式配置
        sandbox_value = await data_dictionary_service.get_data_dictionary_value(
            session=session,
            name="STRATEGY_SANDBOX",
            default="false", # 默认返回字符串
        )
        # 处理布尔值转换
        is_sandbox = str(sandbox_value).lower() == "true"

        # 构造config参数
        config = {
            "user_id": strategy.user_id,
            "strategy_id": strategy.id,
            "exchange": exchange_code,
            "symbol": strategy.symbol,
            "first_position": float(strategy.first_position) if strategy.first_position else 0,
            "initial_drop_ratio": (float(strategy.initial_position_decline) * 0.01) if strategy.initial_position_decline else 0.03,
            "position_multiplier": float(strategy.averaging_down_multiple) if strategy.averaging_down_multiple else 2.0,
            "max_add_position_times": strategy.max_order_count if strategy.max_order_count else 10,
            "add_position_drop_list": drop_list,
            "up_adjust_ratio": (float(strategy.upside_ratio) * 0.01) if strategy.upside_ratio else 0.005,
            "take_profit_ratio": (float(strategy.profit_taking_ratio) * 0.01) if strategy.profit_taking_ratio else 0.015,
            "down_adjust_ratio": (float(strategy.downside_ratio) * 0.01) if strategy.downside_ratio else 0.001,
            "max_cycle_times": strategy.max_cycle_count if strategy.max_cycle_count else 10,
            "cycle_entry_drop": (float(strategy.cycle_entry_decline) * 0.01) if strategy.cycle_entry_decline else 0,
            "cycle_entry_callback": (float(strategy.cycle_entry_callback) * 0.01) if strategy.cycle_entry_callback else 0,
            "strategy_type": "single" if strategy.decline_type == 1 else "cycle",
            "api_key": user_api.api_key,
            "api_secret": user_api.secret_key,
            "passphrase": user_api.password,
            "sandbox": is_sandbox,
            "profit_points_ratio": float(profit_points_ratio),
        }

        # 调用AI策略接口
        base_url = settings.AI_STRATEGY_URL
        if not base_url.endswith('/'):
            base_url += '/'
        url = f"{base_url}strategy/start" # 创建策略也调用 start 接口
        
        payload = {"config": config, "state": None} # 创建时没有 state
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(url, json=payload, timeout=10.0)
            except httpx.RequestError as exc:
                logger.error(f"请求外部接口失败: {exc}")
                await session.rollback()
                api_err(500, "连接策略服务失败", status.HTTP_500_INTERNAL_SERVER_ERROR)
            logger.info(f"策略服务响应(POST {url}): {response.status_code}, {response.text}")
            
            if response.status_code != 200:
                logger.error(f"调用启动策略接口返回错误状态码: {response.status_code}, {response.text}")
                await session.rollback()
                api_err(500, "策略服务返回错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
                
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                logger.error(f"解析响应JSON失败: {response.text}")
                await session.rollback()
                api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            if not isinstance(response_data.get("success"), bool) or not isinstance(response_data.get("message"), str) or ("user_id" not in response_data) or ("strategy_id" not in response_data):
                await session.rollback()
                api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
            # 检查业务逻辑是否成功
            if not response_data.get("success", False):
                await session.rollback()
                api_err(400, response_data.get("message", "启动策略失败"), status.HTTP_400_BAD_REQUEST)
            if int(response_data.get("user_id")) != strategy.user_id or int(response_data.get("strategy_id")) != strategy.id:
                await session.rollback()
                api_err(500, "策略服务响应数据不一致", status.HTTP_500_INTERNAL_SERVER_ERROR)

        await session.commit()
        await session.refresh(strategy)
        return api_ok({"id": strategy.id}, "创建策略成功")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"创建策略失败: {str(e)}")
        await session.rollback()
        api_err(500, "创建策略失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

@router.post(
    "/pause-averaging-down",
    status_code=status.HTTP_200_OK,
    summary="暂停补仓",
    description="暂停用户策略的补仓功能"
)
async def pause_averaging_down(
    request: UserStrategyIdRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    redis_client: RedisClient = Depends(get_redis_client)
):
    """
    暂停补仓接口
    """
    # 防重复提交锁 (3秒)
    lock_key = f"pause_averaging_down_lock:{current_user.id}:{request.strategy_id}"
    is_locked = await redis_client.set(lock_key, "1", expire=3, nx=True)
    if not is_locked:
        api_err(400, "操作太频繁，请稍后再试", status.HTTP_400_BAD_REQUEST)

    try:
        # 1. 验证策略是否存在且属于当前用户
        stmt = select(UserStrategy).where(
            UserStrategy.id == request.strategy_id,
            UserStrategy.user_id == current_user.id,
            (UserStrategy.delete_status == 0)
        )
        result = await session.execute(stmt)
        strategy = result.scalar_one_or_none()
        
        if not strategy:
            api_err(404, "未找到该策略", status.HTTP_404_NOT_FOUND)

        # 2. 构造请求参数
        payload = {
            "user_id": current_user.id,
            "strategy_id": request.strategy_id
        }
        
        # 3. 调用外部接口
        base_url = settings.AI_STRATEGY_URL
        if not base_url.endswith('/'):
            base_url += '/'
        url = f"{base_url}strategy/pause-add"
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(url, json=payload, timeout=10.0)
            except httpx.RequestError as exc:
                logger.error(f"请求外部接口失败: {exc}")
                await session.rollback()
                api_err(500, "连接策略服务失败", status.HTTP_500_INTERNAL_SERVER_ERROR)
            logger.info(f"策略服务响应(POST {url}): {response.status_code}, {response.text}")
            
            if response.status_code != 200:
                logger.error(f"调用暂停补仓接口返回错误状态码: {response.status_code}, {response.text}")
                await session.rollback()
                api_err(500, "策略服务返回错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
                
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                logger.error(f"解析响应JSON失败: {response.text}")
                await session.rollback()
                api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            # 检查业务逻辑是否成功
            if not response_data.get("success", False):
                await session.rollback()
                api_err(400, response_data.get("message", "暂停补仓失败"), status.HTTP_400_BAD_REQUEST)
            
            # 4. 更新本地状态
            strategy.averaging_down_status = 0
            await session.commit()
            await session.refresh(strategy)
            
            return api_ok(response_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"暂停补仓失败: {str(e)}")
        await session.rollback()
        api_err(500, "暂停补仓失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

@router.post(
    "/resume-averaging-down",
    status_code=status.HTTP_200_OK,
    summary="恢复补仓",
    description="恢复用户策略的补仓功能"
)
async def resume_averaging_down(
    request: UserStrategyIdRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    redis_client: RedisClient = Depends(get_redis_client)
):
    """
    恢复补仓接口
    """
    # 防重复提交锁 (3秒)
    lock_key = f"resume_averaging_down_lock:{current_user.id}:{request.strategy_id}"
    is_locked = await redis_client.set(lock_key, "1", expire=3, nx=True)
    if not is_locked:
        api_err(400, "操作太频繁，请稍后再试", status.HTTP_400_BAD_REQUEST)

    try:
        # 1. 验证策略是否存在且属于当前用户
        stmt = select(UserStrategy).where(
            UserStrategy.id == request.strategy_id,
            UserStrategy.user_id == current_user.id,
            (UserStrategy.delete_status == 0)
        )
        result = await session.execute(stmt)
        strategy = result.scalar_one_or_none()
        
        if not strategy:
            api_err(404, "未找到该策略", status.HTTP_404_NOT_FOUND)

        # 2. 构造请求参数
        payload = {
            "user_id": current_user.id,
            "strategy_id": request.strategy_id
        }
        
        # 3. 调用外部接口
        base_url = settings.AI_STRATEGY_URL
        if not base_url.endswith('/'):
            base_url += '/'
        url = f"{base_url}strategy/resume-add"
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(url, json=payload, timeout=10.0)
            except httpx.RequestError as exc:
                logger.error(f"请求外部接口失败: {exc}")
                await session.rollback()
                api_err(500, "连接策略服务失败", status.HTTP_500_INTERNAL_SERVER_ERROR)
            logger.info(f"策略服务响应(POST {url}): {response.status_code}, {response.text}")
        
            if response.status_code != 200:
                logger.error(f"调用恢复补仓接口返回错误状态码: {response.status_code}, {response.text}")
                await session.rollback()
                api_err(500, "策略服务返回错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
        
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                logger.error(f"解析响应JSON失败: {response.text}")
                await session.rollback()
                api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
        
            # 检查业务逻辑是否成功
            if not response_data.get("success", False):
                await session.rollback()
                api_err(400, response_data.get("message", "恢复补仓失败"), status.HTTP_400_BAD_REQUEST)
        
            # 4. 更新本地状态
            strategy.averaging_down_status = 1
            await session.commit()
            await session.refresh(strategy)
        
            return api_ok(response_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"恢复补仓失败: {str(e)}")
        await session.rollback()
        api_err(500, "恢复补仓失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

@router.post(
    "/close-position",
    status_code=status.HTTP_200_OK,
    summary="平仓",
    description="对用户策略进行平仓操作"
)
async def close_position(
    request: UserStrategyIdRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    redis_client: RedisClient = Depends(get_redis_client)
):
    """
    平仓接口
    """
    # 防重复提交锁 (3秒)
    lock_key = f"close_position_lock:{current_user.id}:{request.strategy_id}"
    is_locked = await redis_client.set(lock_key, "1", expire=3, nx=True)
    if not is_locked:
        api_err(400, "操作太频繁，请稍后再试", status.HTTP_400_BAD_REQUEST)

    try:
        # 查询策略
        stmt = select(UserStrategy).where(
            UserStrategy.id == request.strategy_id,
            UserStrategy.user_id == current_user.id,
            (UserStrategy.delete_status == 0)
        )
        result = await session.execute(stmt)
        strategy = result.scalar_one_or_none()
        
        if not strategy:
            api_err(404, "未找到该策略", status.HTTP_404_NOT_FOUND)
            
        # 2. 构造请求参数
        payload = {
            "user_id": current_user.id,
            "strategy_id": request.strategy_id
        }
        
        # 3. 调用外部接口
        base_url = settings.AI_STRATEGY_URL
        if not base_url.endswith('/'):
            base_url += '/'
        url = f"{base_url}strategy/manual-close"
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(url, json=payload, timeout=10.0)
            except httpx.RequestError as exc:
                logger.error(f"请求外部接口失败: {exc}")
                # await session.rollback() # 无写操作，无需回滚
                api_err(500, "连接策略服务失败", status.HTTP_500_INTERNAL_SERVER_ERROR)
            logger.info(f"策略服务响应(POST {url}): {response.status_code}, {response.text}")
        
            if response.status_code != 200:
                logger.error(f"调用平仓接口返回错误状态码: {response.status_code}, {response.text}")
                # await session.rollback() # 无写操作，无需回滚
                api_err(500, "策略服务返回错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
        
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                logger.error(f"解析响应JSON失败: {response.text}")
                # await session.rollback() # 无写操作，无需回滚
                api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
        
            # 检查业务逻辑是否成功
            if not response_data.get("success", False):
                # await session.rollback() # 无写操作，无需回滚
                api_err(400, response_data.get("message", "平仓失败"), status.HTTP_400_BAD_REQUEST)
        
            # 4. 更新本地状态
            # strategy.strategy_status = 2  # 平仓，不再更新状态为2
            # await session.commit() # 无写操作，无需提交
            # await session.refresh(strategy) # 无更新，无需刷新
            
            return api_ok(response_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"平仓失败: {str(e)}")
        # await session.rollback() # 无写操作，无需回滚
        api_err(500, "平仓失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

@router.post(
    "/manual-add",
    status_code=status.HTTP_200_OK,
    summary="手动补仓",
    description="调用外部接口进行手动补仓"
)
async def manual_add_position(
    request: UserStrategyIdRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    redis_client: RedisClient = Depends(get_redis_client)
):
    """
    手动补仓接口
    """
    # 防重复提交锁 (3秒)
    lock_key = f"manual_add_position_lock:{current_user.id}:{request.strategy_id}"
    is_locked = await redis_client.set(lock_key, "1", expire=3, nx=True)
    if not is_locked:
        api_err(400, "操作太频繁，请稍后再试", status.HTTP_400_BAD_REQUEST)

    try:
        # 1. 验证策略是否存在且属于当前用户
        stmt = select(UserStrategy).where(
            UserStrategy.id == request.strategy_id,
            UserStrategy.user_id == current_user.id,
            (UserStrategy.delete_status == 0)
        )
        result = await session.execute(stmt)
        strategy = result.scalar_one_or_none()
        
        if not strategy:
            api_err(404, "未找到该策略", status.HTTP_404_NOT_FOUND)

        # 2. 构造请求参数
        payload = {
            "user_id": current_user.id,
            "strategy_id": request.strategy_id
        }
        
        # 3. 调用外部接口
        # 确保 URL 格式正确
        base_url = settings.AI_STRATEGY_URL
        if not base_url.endswith('/'):
            base_url += '/'
        url = f"{base_url}strategy/manual-add"
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(url, json=payload, timeout=10.0)
            except httpx.RequestError as exc:
                logger.error(f"请求外部接口失败: {exc}")
                await session.rollback()
                api_err(500, "连接策略服务失败", status.HTTP_500_INTERNAL_SERVER_ERROR)
            logger.info(f"策略服务响应(POST {url}): {response.status_code}, {response.text}")
            
            if response.status_code != 200:
                logger.error(f"调用补仓接口返回错误状态码: {response.status_code}, {response.text}")
                await session.rollback()
                api_err(500, "策略服务返回错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
                
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                logger.error(f"解析响应JSON失败: {response.text}")
                await session.rollback()
                api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            # 检查业务逻辑是否成功
            if not response_data.get("success", False):
                await session.rollback()
                api_err(400, response_data.get("message", "补仓失败"), status.HTTP_400_BAD_REQUEST)
                
            return api_ok(response_data)
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"手动补仓异常: {str(e)}")
        await session.rollback()
        api_err(500, "手动补仓失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

@router.post(
    "/modify",
    status_code=status.HTTP_200_OK,
    summary="修改策略",
    description="修改用户策略参数，需同步调用外部接口"
)
async def modify_strategy(
    request: UserStrategyModifyRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    redis_client: RedisClient = Depends(get_redis_client)
):
    """
    修改策略接口
    """
    # 防重复提交锁 (3秒)
    lock_key = f"modify_strategy_lock:{current_user.id}:{request.strategy_id}"
    is_locked = await redis_client.set(lock_key, "1", expire=3, nx=True)
    if not is_locked:
        api_err(400, "操作太频繁，请稍后再试", status.HTTP_400_BAD_REQUEST)

    try:
        # 1. 验证策略
        stmt = select(UserStrategy).where(
            UserStrategy.id == request.strategy_id,
            UserStrategy.user_id == current_user.id,
            (UserStrategy.delete_status == 0)
        )
        result = await session.execute(stmt)
        strategy = result.scalar_one_or_none()
        
        if not strategy:
            api_err(404, "未找到该策略", status.HTTP_404_NOT_FOUND)
            
        # 验证状态: strategy_status=1 且 delete_status=0 (上面已查)
        if strategy.strategy_status != 1:
            api_err(400, "只有运行中的策略可以修改", status.HTTP_400_BAD_REQUEST)
            
        # 2. 更新本地字段 (仅更新提供的字段)
        update_data = request.model_dump(exclude_unset=True, exclude={"strategy_id"})
        
        # 映射字段名
        # 我们的request字段名与Model字段名一致，直接更新
        for field, value in update_data.items():
            if hasattr(strategy, field):
                setattr(strategy, field, value)
                
        # 3. 构造外部接口参数
        # 需要构造完整的 add_position_drop_list
        add_position_drop_list = []
        for i in range(1, 11):
            # mapping numbers to english words for field names
            num_map = {
                1: "one", 2: "two", 3: "three", 4: "four", 5: "five",
                6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"
            }
            field_name = f"{num_map[i]}_averaging_down"
            
            # 获取当前值 (可能是刚更新的，也可能是旧值)
            val = getattr(strategy, field_name)
            if val is not None:
                add_position_drop_list.append(float(val) * 0.01)
            else:
                add_position_drop_list.append(0.0) # 默认0
                
        payload = {
            "user_id": current_user.id,
            "strategy_id": request.strategy_id,
            "initial_drop_ratio": (float(strategy.initial_position_decline) * 0.01) if strategy.initial_position_decline is not None else 0,
            "position_multiplier": float(strategy.averaging_down_multiple) if strategy.averaging_down_multiple is not None else 0,
            "add_position_drop_list": add_position_drop_list,
            "max_add_position_times": strategy.max_order_count, # Mapping assumed
            "up_adjust_ratio": (float(strategy.upside_ratio) * 0.01) if strategy.upside_ratio is not None else 0,
            "take_profit_ratio": (float(strategy.profit_taking_ratio) * 0.01) if strategy.profit_taking_ratio is not None else 0,
            "down_adjust_ratio": (float(strategy.downside_ratio) * 0.01) if strategy.downside_ratio is not None else 0,
            "strategy_type": "cycle" if strategy.decline_type == 0 else "single",
            "max_cycle_times": strategy.max_cycle_count if strategy.max_cycle_count is not None else 0,
            "stop_buy_drop_ratio": (float(strategy.stop_buy_decline) * 0.01) if strategy.stop_buy_decline is not None else 0,
            "cycle_entry_drop": (float(strategy.cycle_entry_decline) * 0.01) if strategy.cycle_entry_decline is not None else 0,
            "cycle_entry_callback": (float(strategy.cycle_entry_callback) * 0.01) if strategy.cycle_entry_callback is not None else 0,
        }
        
        # 4. 调用外部接口
        base_url = settings.AI_STRATEGY_URL
        if not base_url.endswith('/'):
            base_url += '/'
        url = f"{base_url}strategy/modify"
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(url, json=payload, timeout=10.0)
            except httpx.RequestError as exc:
                logger.error(f"请求外部接口失败: {exc}")
                # 显式回滚
                await session.rollback()
                api_err(500, "连接策略服务失败", status.HTTP_500_INTERNAL_SERVER_ERROR)
            logger.info(f"策略服务响应(POST {url}): {response.status_code}, {response.text}")
            
            if response.status_code != 200:
                logger.error(f"调用修改接口返回错误状态码: {response.status_code}, {response.text}")
                await session.rollback()
                api_err(500, "策略服务返回错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
                
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                logger.error(f"解析响应JSON失败: {response.text}")
                await session.rollback()
                api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            if not response_data.get("success", False):
                await session.rollback()
                api_err(400, response_data.get("message", "修改策略失败"), status.HTTP_400_BAD_REQUEST)
                
            # 5. 外部接口成功，提交本地事务
            await session.commit()
            await session.refresh(strategy)
            
            return api_ok(response_data)
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"修改策略异常: {str(e)}")
        await session.rollback()
        api_err(500, "修改策略失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

@router.post(
    "/delete",
    status_code=status.HTTP_200_OK,
    summary="删除策略",
    description="删除用户策略，撤销所有挂单，持仓需用户自行处理"
)
async def delete_strategy(
    request: UserStrategyIdRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    redis_client: RedisClient = Depends(get_redis_client)
):
    """
    删除策略接口
    """
    # 防重复提交锁 (3秒)
    lock_key = f"delete_strategy_lock:{current_user.id}:{request.strategy_id}"
    is_locked = await redis_client.set(lock_key, "1", expire=3, nx=True)
    if not is_locked:
        api_err(400, "操作太频繁，请稍后再试", status.HTTP_400_BAD_REQUEST)

    try:
        # 1. 验证策略
        stmt = select(UserStrategy).where(
            UserStrategy.id == request.strategy_id,
            UserStrategy.user_id == current_user.id,
            (UserStrategy.delete_status == 0)
        )
        result = await session.execute(stmt)
        strategy = result.scalar_one_or_none()
        
        if not strategy:
            api_err(404, "未找到该策略", status.HTTP_404_NOT_FOUND)
            
        # 验证状态: 只有strategy_status状态为1和delete_status为0时才能删除
        if strategy.strategy_status != 1:
            api_err(400, "只有运行中的策略可以删除", status.HTTP_400_BAD_REQUEST)
            
        # 2. 更新本地状态 (软删除)
        # 记录原始状态以便回滚 (虽然session.rollback()会处理，但逻辑上明确一下)
        strategy.delete_status = 1
        # 通常删除后状态也应标记为结束，以免被检索为运行中
        strategy.strategy_status = 2
        
        # 3. 构造外部接口参数
        payload = {
            "user_id": current_user.id,
            "strategy_id": request.strategy_id
        }
        
        # 4. 调用外部接口
        base_url = settings.AI_STRATEGY_URL
        if not base_url.endswith('/'):
            base_url += '/'
        url = f"{base_url}strategy/delete"
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(url, json=payload, timeout=10.0)
            except httpx.RequestError as exc:
                logger.error(f"请求外部接口失败: {exc}")
                await session.rollback()
                api_err(500, "连接策略服务失败", status.HTTP_500_INTERNAL_SERVER_ERROR)
            logger.info(f"策略服务响应(POST {url}): {response.status_code}, {response.text}")
            
            if response.status_code != 200:
                logger.error(f"调用删除接口返回错误状态码: {response.status_code}, {response.text}")
                await session.rollback()
                api_err(500, "策略服务返回错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
                
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                logger.error(f"解析响应JSON失败: {response.text}")
                await session.rollback()
                api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            if not response_data.get("success", False):
                await session.rollback()
                api_err(400, response_data.get("message", "删除策略失败"), status.HTTP_400_BAD_REQUEST)
                
            # 5. 外部接口成功，提交本地事务
            await session.commit()
            await session.refresh(strategy)
            
            return api_ok(response_data)
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除策略异常: {str(e)}")
        await session.rollback()
        api_err(500, "删除策略失败", status.HTTP_500_INTERNAL_SERVER_ERROR)


@router.post(
    "/start",
    status_code=status.HTTP_200_OK,
    summary="启动策略",
    description="启动用户策略"
)
async def start_strategy(
    request: UserStrategyIdRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    redis_client: RedisClient = Depends(get_redis_client)
):
    """
    启动策略接口
    """
    # 防重复提交锁 (3秒)
    lock_key = f"start_strategy_lock:{current_user.id}:{request.strategy_id}"
    is_locked = await redis_client.set(lock_key, "1", expire=3, nx=True)
    if not is_locked:
        api_err(400, "操作太频繁，请稍后再试", status.HTTP_400_BAD_REQUEST)

    try:
        # 1. 验证策略
        stmt = select(UserStrategy).where(
            UserStrategy.id == request.strategy_id,
            UserStrategy.user_id == current_user.id,
            (UserStrategy.delete_status == 0)
        )
        result = await session.execute(stmt)
        strategy = result.scalar_one_or_none()
        
        if not strategy:
            api_err(404, "未找到该策略", status.HTTP_404_NOT_FOUND)
            
        # 2. 验证状态: 只有strategy_status状态为0(暂停)时才能启动
        if strategy.strategy_status != 0:
            api_err(400, "只有暂停状态的策略可以启动", status.HTTP_400_BAD_REQUEST)
            
        # 3. 准备调用AI接口参数
        # 获取用户API配置
        api_stmt = select(UserExchangeApi).where(
            UserExchangeApi.user_id == strategy.user_id,
            UserExchangeApi.type == strategy.platform_type
        )
        api_result = await session.execute(api_stmt)
        user_api = api_result.scalar_one_or_none()
        
        if not user_api:
            api_err(400, "未找到对应的交易所API配置", status.HTTP_400_BAD_REQUEST)

        # 构造补仓跌幅列表
        drop_list = [
            float(strategy.one_averaging_down or 0) * 0.01,
            float(strategy.two_averaging_down or 0) * 0.01,
            float(strategy.three_averaging_down or 0) * 0.01,
            float(strategy.four_averaging_down or 0) * 0.01,
            float(strategy.five_averaging_down or 0) * 0.01,
            float(strategy.six_averaging_down or 0) * 0.01,
            float(strategy.seven_averaging_down or 0) * 0.01,
            float(strategy.eight_averaging_down or 0) * 0.01,
            float(strategy.nine_averaging_down or 0) * 0.01,
            float(strategy.ten_averaging_down or 0) * 0.01,
        ]

        # 转换交易所类型
        exchange_map = {
            0: "okx",      # 欧易
            1: "htx",      # 火币
            2: "gate",     # Gate.io
            3: "binance",  # 币安
        }
        exchange_code = exchange_map.get(strategy.platform_type, "okx")

        # 获取平台佣金比例
        data_dictionary_service = DataDictionaryService()
        profit_points_ratio = await data_dictionary_service.get_data_dictionary_value(
            session=session,
            name="PLATFORM_COMMISSION_RATIO",
            default=Decimal("0.3"),
        )
        
        # 获取沙盒模式配置
        sandbox_value = await data_dictionary_service.get_data_dictionary_value(
            session=session,
            name="STRATEGY_SANDBOX",
            default="false", # 默认返回字符串
        )
        # 处理布尔值转换
        is_sandbox = str(sandbox_value).lower() == "true"

        # 构造config参数
        config = {
            "user_id": strategy.user_id,
            "strategy_id": strategy.id,
            "exchange": exchange_code,
            "symbol": strategy.symbol,
            "first_position": float(strategy.first_position) if strategy.first_position else 0,
            "initial_drop_ratio": (float(strategy.initial_position_decline) * 0.01) if strategy.initial_position_decline else 0.03,
            "position_multiplier": float(strategy.averaging_down_multiple) if strategy.averaging_down_multiple else 2.0,
            "max_add_position_times": strategy.max_order_count if strategy.max_order_count else 10,
            "add_position_drop_list": drop_list,
            "up_adjust_ratio": (float(strategy.upside_ratio) * 0.01) if strategy.upside_ratio else 0.005,
            "take_profit_ratio": (float(strategy.profit_taking_ratio) * 0.01) if strategy.profit_taking_ratio else 0.015,
            "down_adjust_ratio": (float(strategy.downside_ratio) * 0.01) if strategy.downside_ratio else 0.001,
            "max_cycle_times": strategy.max_cycle_count if strategy.max_cycle_count else 10,
            "strategy_type": "single" if strategy.decline_type == 1 else "cycle",
            "api_key": user_api.api_key,
            "api_secret": user_api.secret_key,
            "passphrase": user_api.password,
            "sandbox": is_sandbox,
            "profit_points_ratio": float(profit_points_ratio),
        }

        # 获取user_position
        position_stmt = select(UserPosition).where(
            UserPosition.user_strategy_id == strategy.id,
            UserPosition.user_id == strategy.user_id
        )
        position_result = await session.execute(position_stmt)
        user_position = position_result.scalar_one_or_none()

        # 构造state参数
        state = {
            "status": strategy.ai_strategy_status,
            "is_paused": (strategy.strategy_status == 0),
            "is_add_paused": (strategy.averaging_down_status == 0),
            "current_cycle": user_position.current_cycle_count if user_position else 0,
            "current_add_position_times": user_position.current_add_position_times if user_position else 0,
            "initial_price": float(user_position.initial_price or 0) if user_position else 0,
            "avg_position_price": float(user_position.average_price or 0) if user_position else 0,
            "total_position_amount": float(user_position.total_quantity or 0) if user_position else 0,
            "total_position_cost": float(user_position.total_amount or 0) if user_position else 0,
            "last_position_amount": float(user_position.last_position_quantity or 0) if user_position else 0,
            "highest_price": float(user_position.highest_price or 0) if user_position else 0,
            "lowest_price": float(user_position.lowest_price or 0) if user_position else 0,
            "pending_order_id": user_position.pending_order_id if user_position else None,
        }

        # 4. 调用AI策略接口
        base_url = settings.AI_STRATEGY_URL
        if not base_url.endswith('/'):
            base_url += '/'
        url = f"{base_url}strategy/start"
        
        logger.info(f"Start Strategy Config: {json.dumps(config, default=str)}")
        logger.info(f"Start Strategy State: {json.dumps(state, default=str)}")

        payload = {"config": config, "state": state if state else None}
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(url, json=payload, timeout=10.0)
            except httpx.RequestError as exc:
                logger.error(f"请求外部接口失败: {exc}")
                await session.rollback()
                api_err(500, "连接策略服务失败", status.HTTP_500_INTERNAL_SERVER_ERROR)
            logger.info(f"策略服务响应(POST {url}): {response.status_code}, {response.text}")
            
            if response.status_code != 200:
                logger.error(f"调用启动策略接口返回错误状态码: {response.status_code}, {response.text}")
                await session.rollback()
                api_err(500, "策略服务返回错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
                
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                logger.error(f"解析响应JSON失败: {response.text}")
                await session.rollback()
                api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
            if not isinstance(response_data.get("success"), bool) or not isinstance(response_data.get("message"), str) or ("user_id" not in response_data) or ("strategy_id" not in response_data):
                await session.rollback()
                api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            # 检查业务逻辑是否成功
            if not response_data.get("success", False):
                await session.rollback()
                api_err(400, response_data.get("message", "启动策略失败"), status.HTTP_400_BAD_REQUEST)
            if int(response_data.get("user_id")) != current_user.id or int(response_data.get("strategy_id")) != request.strategy_id:
                await session.rollback()
                api_err(500, "策略服务响应数据不一致", status.HTTP_500_INTERNAL_SERVER_ERROR)

        # 5. 更新状态
        strategy.strategy_status = 1
        
        await session.commit()
        await session.refresh(strategy)
        
        return api_ok({"id": strategy.id, "strategy_status": strategy.strategy_status, "message": "策略已启动"})
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"启动策略异常: {str(e)}")
        await session.rollback()
        api_err(500, "启动策略失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

@router.get(
    "/detail",
    summary="获取用户策略详情",
    description="获取指定用户策略的详细信息"
)
async def get_user_strategy_detail(
    strategy_id: int = Query(..., description="用户策略ID"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db)
):
    """
    获取用户策略详情
    1. 查询本地 UserStrategy 表
    2. 返回详细信息
    """
    try:
        # 查询策略
        stmt = select(UserStrategy, CoinInfo.name).join(
            CoinInfo, 
            (CoinInfo.symbol == func.replace(UserStrategy.symbol, "/", "")) & 
            (CoinInfo.platform_type == UserStrategy.platform_type),
            isouter=True
        ).where(
            UserStrategy.id == strategy_id,
            UserStrategy.user_id == current_user.id
        )
        result = await session.execute(stmt)
        row = result.first()
        
        if not row:
            api_err(404, "未找到该策略", status.HTTP_404_NOT_FOUND)
            
        strategy, coin_name = row
            
        # 构造返回对象
        detail = UserStrategyDetailResponse(
            # 基础字段
            strategy_id=strategy.id,
            
            # 策略配置字段
            platform_type=strategy.platform_type or 0,
            first_position=float(strategy.first_position or 0),
            symbol=strategy.symbol or "",
            name=coin_name,
            initial_position_decline=float(strategy.initial_position_decline or 0),
            averaging_down_ratio=float(strategy.averaging_down_ratio or 0),
            averaging_down_multiple=strategy.averaging_down_multiple or 0,
            upside_ratio=float(strategy.upside_ratio or 0),
            profit_taking_ratio=float(strategy.profit_taking_ratio or 0),
            downside_ratio=float(strategy.downside_ratio or 0),
            decline_type=strategy.decline_type or 0,
            max_cycle_count=strategy.max_cycle_count or 0,
            stop_buy_decline=float(strategy.stop_buy_decline or 0),
            cycle_entry_decline=float(strategy.cycle_entry_decline or 0),
            cycle_entry_callback=float(strategy.cycle_entry_callback or 0),
            max_order_count=strategy.max_order_count or 0,
            
            # 补仓配置
            one_averaging_down=float(strategy.one_averaging_down or 0),
            two_averaging_down=float(strategy.two_averaging_down or 0),
            three_averaging_down=float(strategy.three_averaging_down or 0),
            four_averaging_down=float(strategy.four_averaging_down or 0),
            five_averaging_down=float(strategy.five_averaging_down or 0),
            six_averaging_down=float(strategy.six_averaging_down or 0),
            seven_averaging_down=float(strategy.seven_averaging_down or 0),
            eight_averaging_down=float(strategy.eight_averaging_down or 0),
            nine_averaging_down=float(strategy.nine_averaging_down or 0),
            ten_averaging_down=float(strategy.ten_averaging_down or 0),
            
            # 状态字段
            averaging_down_status=strategy.averaging_down_status,
            strategy_status=strategy.strategy_status
        )
        
        return api_ok(detail)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取策略详情失败: {str(e)}")
        api_err(500, "获取策略详情失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

