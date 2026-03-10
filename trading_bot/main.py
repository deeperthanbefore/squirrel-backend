# main.py - FastAPI主程序入口
import ccxt.pro as ccxtpro
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from typing import Dict
import uvicorn
import ccxt
import requests
import hmac
import hashlib
import base64
import time
import os
from datetime import datetime, timezone
import asyncio
import yaml

from models import (
    StrategyConfig, StrategyState, SystemStatus,
    StartStrategyRequest, StopStrategyRequest,
    PauseStrategyRequest, ResumeStrategyRequest,
    GetStatusRequest, StrategyStatusResponse,
    StrategyListResponse, BaseResponse,
    ModifyStrategyRequest, DeleteStrategyRequest,
    PauseAddPositionRequest, ResumeAddPositionRequest,
    ManualAddPositionRequest, ManualClosePositionRequest,
    GetBalanceRequest, ExchangeType, GetAccountInfoRequest
)
from trading_engine import TradingEngine
import logging
from models import ExchangeType

# 创建日志目录
os.makedirs("logs", exist_ok=True)

# 配置 main.py 的日志（同时输出到控制台和文件）
logger = logging.getLogger("main")
logger.setLevel(logging.INFO)

# 文件handler - 记录到 logs/main.log
file_handler = logging.FileHandler("logs/main.log", encoding='utf-8')
file_handler.setLevel(logging.INFO)

# 控制台handler
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)

# 日志格式
formatter = logging.Formatter(
    '%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
file_handler.setFormatter(formatter)
console_handler.setFormatter(formatter)

# 添加handler
logger.addHandler(file_handler)
logger.addHandler(console_handler)

# 存储所有交易引擎实例
trading_engines: Dict[str, TradingEngine] = {}


def get_engine_key(user_id: int, strategy_id: int) -> str:
    """生成引擎唯一标识"""
    return f"{user_id}_{strategy_id}"


# 加载配置文件
def load_config():
    """加载yaml配置文件"""
    config_path = os.path.join(os.path.dirname(__file__), 'config.yaml')
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


APP_CONFIG = load_config()


async def restore_running_strategies():
    """
    系统启动时从后端恢复运行中/暂停中的策略
    
    接口: GET {base_url}/api/v1/user/strategy/ai/strategies
    返回: {"code": 200, "data": [{"config": {...}, "state": {...}}, ...]}
    """
    try:
        import aiohttp
        base_url = APP_CONFIG['backend']['base_url']
        endpoint = APP_CONFIG['backend'].get('get_running_strategies_endpoint', 'api/v1/user/strategy/ai/strategies')
        timeout = aiohttp.ClientTimeout(total=10)

        url = f"{base_url}/{endpoint}"
        logger.info(f"正在从后端恢复策略: {url}")

        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url) as response:
                if response.status == 200:
                    result = await response.json()
                    strategies = result.get('data', [])
                    logger.info(f"从后端获取到 {len(strategies)} 个待恢复策略")

                    restored_count = 0
                    for item in strategies:
                        try:
                            config_data = item.get('config', {})
                            state_data = item.get('state') or {}

                            if not config_data:
                                continue

                            # 构建StrategyConfig
                            config = StrategyConfig(**config_data)
                            engine_key = get_engine_key(config.user_id, config.strategy_id)

                            # 检查是否已存在
                            if engine_key in trading_engines:
                                logger.warning(f"策略已存在，跳过: {engine_key}")
                                continue

                            # 创建引擎
                            engine = TradingEngine(config)
                            trading_engines[engine_key] = engine

                            # 恢复状态（处理state为空或字段缺失的情况）
                            if state_data and any(v is not None for v in state_data.values()):
                                # 过滤掉None值，使用模型默认值
                                filtered_state = {k: v for k, v in state_data.items() if v is not None}
                                if filtered_state:
                                    state = StrategyState(**filtered_state)
                                    engine.restore_state(state)
                                    logger.info(f"恢复状态: status={state.status.value}, cycle={state.current_cycle}")

                            # 后台启动
                            asyncio.create_task(engine.start())
                            restored_count += 1
                            logger.info(
                                f"恢复策略成功: user_id={config.user_id}, strategy_id={config.strategy_id}, symbol={config.symbol}")
                        except Exception as e:
                            logger.error(f"恢复单个策略失败: {e}")

                    logger.info(f"策略恢复完成，成功恢复 {restored_count} 个策略")
                else:
                    logger.warning(f"获取运行中策略失败: HTTP {response.status}")
    except asyncio.TimeoutError:
        logger.warning("恢复策略超时，跳过")
    except Exception as e:
        logger.warning(f"恢复策略异常: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    logger.info("交易系统启动")
    # 后台恢复策略，不阻塞应用启动
    asyncio.create_task(restore_running_strategies())
    yield
    # 关闭前同步所有策略状态
    for engine in trading_engines.values():
        try:
            await engine._sync_state_to_backend()
        except Exception as e:
            logger.error(f"关闭前同步状态失败: {e}")
        await engine.stop()
    logger.info("交易系统关闭")


app = FastAPI(
    title="量化交易系统API",
    description="马丁格尔策略交易系统，支持多用户多策略",
    version="2.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/api/strategy/start", response_model=BaseResponse, summary="启动策略")
async def start_strategy(request: StartStrategyRequest, background_tasks: BackgroundTasks):
    """
    启动交易策略
    
    - 首次启动：只传config，state为空
    - 恢复策略：传config和state，从之前的状态继续
    
    后端需要存储返回的state用于后续恢复
    """
    config = request.config

    # 打印入参
    logger.info(f"[请求] POST /api/strategy/start")
    logger.info(f"Config: user_id={config.user_id}, strategy_id={config.strategy_id}, "
                f"exchange={config.exchange.value}, symbol={config.symbol}")
    logger.info(f"Config详情: first_position={config.first_position}, "
                f"take_profit_ratio={config.take_profit_ratio}, "
                f"max_add_position_times={config.max_add_position_times}")
    logger.info(f"add_position_drop_list={config.add_position_drop_list}")

    # ========== 参数验证 ==========
    errors = []

    # 验证 symbol 格式（必须包含斜杠，如 BTC/USDT）
    if '/' not in config.symbol:
        errors.append(f"symbol格式错误: {config.symbol}，正确格式如: BTC/USDT")

    # 验证首单仓位
    if config.first_position <= 0:
        errors.append(f"first_position必须大于0，当前值: {config.first_position}")

    # 验证比例参数（0-1之间）
    if not (0 < config.take_profit_ratio < 1):
        errors.append(f"take_profit_ratio必须在0-1之间，当前值: {config.take_profit_ratio}")
    if not (0 < config.up_adjust_ratio < 1):
        errors.append(f"up_adjust_ratio必须在0-1之间，当前值: {config.up_adjust_ratio}")
    if not (0 < config.down_adjust_ratio < 1):
        errors.append(f"down_adjust_ratio必须在0-1之间，当前值: {config.down_adjust_ratio}")
    if not (0 < config.stop_buy_drop_ratio <= 1):
        errors.append(f"stop_buy_drop_ratio必须在0-1之间，当前值: {config.stop_buy_drop_ratio}")
    if not (0 <= config.cycle_entry_drop < 1):
        errors.append(f"cycle_entry_drop必须在0-1之间，当前值: {config.cycle_entry_drop}")
    if not (0 < config.cycle_entry_callback < 1):
        errors.append(f"cycle_entry_callback必须在0-1之间，当前值: {config.cycle_entry_callback}")

    # 验证补仓倍数
    if config.position_multiplier <= 0:
        errors.append(f"position_multiplier必须大于0，当前值: {config.position_multiplier}")

    # 验证最大补仓次数
    if config.max_add_position_times < 0:
        errors.append(f"max_add_position_times不能为负数，当前值: {config.max_add_position_times}")

    # 验证补仓跌幅列表
    if len(config.add_position_drop_list) < config.max_add_position_times:
        errors.append(
            f"add_position_drop_list长度({len(config.add_position_drop_list)})必须>=max_add_position_times({config.max_add_position_times})")
    for i, drop in enumerate(config.add_position_drop_list):
        if not (0 < drop < 1):
            errors.append(f"add_position_drop_list[{i}]必须在0-1之间，当前值: {drop}")

    # 验证最大循环次数
    if config.max_cycle_times < 1:
        errors.append(f"max_cycle_times必须>=1，当前值: {config.max_cycle_times}")

    # 验证API密钥
    if not config.api_key or not config.api_key.strip():
        errors.append("api_key不能为空")
    if not config.api_secret or not config.api_secret.strip():
        errors.append("api_secret不能为空")

    # OKX必须有passphrase
    if config.exchange == ExchangeType.OKX and (not config.passphrase or not config.passphrase.strip()):
        errors.append("OKX交易所必须提供passphrase")

    # 如果有验证错误，返回错误信息
    if errors:
        logger.warning(f"参数验证失败: {errors}")
        raise HTTPException(status_code=400, detail="; ".join(errors))

    # ========== 参数验证结束 ==========

    engine_key = get_engine_key(config.user_id, config.strategy_id)

    # 检查是否已有运行中的引擎（同一策略ID）
    if engine_key in trading_engines:
        existing = trading_engines[engine_key]
        # 如果是停止或暂停状态，先移除旧引擎（准备创建新引擎）
        if existing.status == SystemStatus.STOPPED or existing.status == SystemStatus.PAUSED:
            logger.info(f"检测到已停止/暂停的策略，先移除旧引擎: {engine_key}, status={existing.status.value}")
            await existing.stop()
            del trading_engines[engine_key]
        # 如果是运行中或等待状态，拒绝启动
        else:
            raise HTTPException(status_code=400, detail=f"该策略已存在，状态: {existing.status.value}")

    # 检查该用户在该交易所的该交易对是否已有运行中或暂停的策略
    for key, engine in trading_engines.items():
        if (engine.config.user_id == config.user_id and
                engine.config.exchange == config.exchange and
                engine.config.symbol == config.symbol and
                engine.status != SystemStatus.STOPPED):
            raise HTTPException(
                status_code=400,
                detail=f"该用户在{config.exchange.value}交易所的{config.symbol}交易对已有策略(strategy_id={engine.config.strategy_id}, 状态={engine.status.value})"
            )

    # 创建交易引擎
    engine = TradingEngine(config)
    trading_engines[engine_key] = engine

    # 判断是首次启动还是恢复策略
    # 如果传入了state且有实际数据或暂停状态，则恢复状态
    is_restore = False
    was_paused = False
    if request.state:
        state = request.state
        # 检查是否有实际的交易数据或者是暂停状态
        has_data = (
                (state.initial_price and state.initial_price > 0) or
                (state.avg_position_price and state.avg_position_price > 0) or
                (state.total_position_amount and state.total_position_amount > 0) or
                state.current_cycle > 0 or
                state.current_add_position_times > 0
        )
        # 如果是暂停状态，也视为恢复策略（即使没有交易数据）
        is_paused_state = state.is_paused or state.status == SystemStatus.PAUSED

        if has_data or is_paused_state:
            engine.restore_state(state)
            is_restore = True
            was_paused = is_paused_state
            logger.info(f"恢复策略: {engine_key}, 暂停状态={is_paused_state}, 有交易数据={has_data}")

            # 如果恢复的是暂停状态，自动调用 resume() 恢复运行
            if was_paused:
                engine.resume()
                logger.info(f"自动恢复暂停的策略: {engine_key}")
        else:
            logger.info(f"启动新策略（state为空值）: {engine_key}")
    else:
        logger.info(f"启动新策略: {engine_key}")
    # 后台启动
    background_tasks.add_task(engine.start)

    return BaseResponse(
        success=True,
        message="策略已恢复" if is_restore else "策略已启动",
        user_id=config.user_id,
        strategy_id=config.strategy_id
    )


@app.post("/api/strategy/stop", response_model=StrategyStatusResponse, summary="停止策略")
async def stop_strategy(request: StopStrategyRequest):
    """
    停止交易策略
    
    返回当前策略状态，后端应保存state用于后续恢复
    """
    logger.info(f"[请求] POST /api/strategy/stop - user_id={request.user_id}, strategy_id={request.strategy_id}")
    engine_key = get_engine_key(request.user_id, request.strategy_id)

    if engine_key not in trading_engines:
        raise HTTPException(status_code=404, detail="策略不存在")

    engine = trading_engines[engine_key]
    await engine.stop()

    return StrategyStatusResponse(
        success=True,
        user_id=request.user_id,
        strategy_id=request.strategy_id,
        state=engine.get_state(),
        latest_price=engine.latest_kline.close if engine.latest_kline else None,
        message="策略已停止，请保存state用于恢复"
    )


@app.post("/api/strategy/pause", response_model=StrategyStatusResponse, summary="暂停策略")
async def pause_strategy(request: PauseStrategyRequest):
    """
    暂停交易策略
    
    暂停时会撤销所有挂单
    返回当前状态供后端保存
    """
    logger.info(f"[请求] POST /api/strategy/pause - user_id={request.user_id}, strategy_id={request.strategy_id}")
    engine_key = get_engine_key(request.user_id, request.strategy_id)

    if engine_key not in trading_engines:
        raise HTTPException(status_code=404, detail="策略不存在")

    engine = trading_engines[engine_key]
    await engine.pause()

    return StrategyStatusResponse(
        success=True,
        user_id=request.user_id,
        strategy_id=request.strategy_id,
        state=engine.get_state(),
        latest_price=engine.latest_kline.close if engine.latest_kline else None,
        message="策略已暂停"
    )


@app.post("/api/strategy/resume", response_model=BaseResponse, summary="恢复策略")
async def resume_strategy(request: ResumeStrategyRequest):
    """恢复暂停的策略"""
    logger.info(f"[请求] POST /api/strategy/resume - user_id={request.user_id}, strategy_id={request.strategy_id}")
    engine_key = get_engine_key(request.user_id, request.strategy_id)

    if engine_key not in trading_engines:
        raise HTTPException(status_code=404, detail="策略不存在")

    engine = trading_engines[engine_key]
    engine.resume()

    return BaseResponse(
        success=True,
        message="策略已恢复",
        user_id=request.user_id,
        strategy_id=request.strategy_id
    )


@app.post("/api/strategy/status", response_model=StrategyStatusResponse, summary="获取策略状态")
async def get_strategy_status(request: GetStatusRequest):
    """
    获取策略当前状态
    
    后端可定期调用此接口获取最新状态并保存
    """
    logger.info(f"[请求] POST /api/strategy/status - user_id={request.user_id}, strategy_id={request.strategy_id}")
    engine_key = get_engine_key(request.user_id, request.strategy_id)

    if engine_key not in trading_engines:
        raise HTTPException(status_code=404, detail="策略不存在")

    engine = trading_engines[engine_key]

    return StrategyStatusResponse(
        success=True,
        user_id=request.user_id,
        strategy_id=request.strategy_id,
        state=engine.get_state(),
        latest_price=engine.latest_kline.close if engine.latest_kline else None
    )


@app.get("/api/strategy/list", response_model=StrategyListResponse, summary="获取策略列表")
async def list_strategies(user_id: int):
    """
    获取指定用户正在运行和暂停的策略列表
    
    返回每个策略的详细信息：持仓总额、持仓总量、盈亏、补仓次数、循环次数、
    涨跌幅度、当前价格、持仓均价、盈亏幅度
    """
    logger.info(f"查询策略列表: user_id={user_id}, 当前引擎数量={len(trading_engines)}")

    strategies = []
    for key, engine in trading_engines.items():
        logger.info(f"检查引擎: key={key}, user_id={engine.config.user_id}, status={engine.status.value}")
        # 只查询指定用户的策略
        if engine.config.user_id != user_id:
            continue
        # 只返回运行中和暂停的策略
        if engine.status.value not in ['running', 'paused', 'waiting_entry', 'waiting_profit']:
            logger.info(f"跳过策略: status={engine.status.value} 不在允许列表中")
            continue

        state = engine.get_state()
        current_price = engine.latest_kline.close if engine.latest_kline else None
        avg_price = state.avg_position_price
        total_amount = state.total_position_amount
        total_cost = state.total_position_cost

        # 计算盈亏和盈亏幅度
        profit = 0.0
        profit_ratio = 0.0

        if current_price and avg_price and avg_price > 0 and total_amount > 0:
            # 当前市值
            current_value = current_price * total_amount
            # 盈亏 = 当前市值 - 持仓成本
            profit = current_value - total_cost
            # 盈亏幅度 = (当前价格 - 持仓均价) / 持仓均价
            profit_ratio = (current_price - avg_price) / avg_price

        # 行情24h涨跌幅（从缓存获取）
        change_ratio = engine._market_change_percent / 100 if engine._market_change_percent is not None else 0

        # 做单次数：已建仓则为补仓次数+1，未建仓则为0
        current_order_count = (state.current_add_position_times + 1) if total_amount > 0 else 0

        strategies.append({
            "user_id": engine.config.user_id,
            "strategy_id": engine.config.strategy_id,
            "exchange": engine.config.exchange.value,
            "symbol": engine.config.symbol,
            "status": engine.status.value,
            "total_position_cost": round(total_cost, 4),  # 持仓总额(成本)
            "total_position_amount": round(total_amount, 8),  # 持仓总量
            "profit": round(profit, 4),  # 盈亏(USDT)
            "profit_ratio": round(profit_ratio, 6),  # 持仓盈亏幅度 = (当前价-均价)/均价
            "current_add_position_times": state.current_add_position_times,  # 补仓次数
            "current_order_count": current_order_count,  # 做单次数
            "current_cycle": state.current_cycle,  # 循环次数
            "change_ratio": round(change_ratio, 6),  # 行情24h涨跌幅（从交易所获取）
            "current_price": round(current_price, 4) if current_price else None,  # 当前价格
            "avg_position_price": round(avg_price, 4) if avg_price else None,  # 持仓均价
        })

    return StrategyListResponse(
        success=True,
        count=len(strategies),
        strategies=strategies
    )


@app.get("/api/strategy/klines/{user_id}/{strategy_id}", summary="获取K线历史")
async def get_klines(user_id: int, strategy_id: int, limit: int = 100):
    """获取策略的K线历史数据"""
    engine_key = get_engine_key(user_id, strategy_id)

    if engine_key not in trading_engines:
        raise HTTPException(status_code=404, detail="策略不存在")

    engine = trading_engines[engine_key]
    klines = engine.kline_history[-limit:]

    return {
        "success": True,
        "count": len(klines),
        "klines": [k.model_dump() for k in klines]
    }


@app.get("/api/exchanges", summary="获取支持的交易所")
async def get_exchanges():
    """获取系统支持的交易所列表"""

    return {
        "success": True,
        "exchanges": [e.value for e in ExchangeType]
    }


@app.get("/health", summary="健康检查")
async def health_check():
    """系统健康检查"""
    return {
        "status": "healthy",
        "active_strategies": len(trading_engines)
    }


@app.post("/api/account/info", summary="查询交易所账户信息")
async def get_account_info(request: GetAccountInfoRequest):
    """
    查询交易所账户信息
    
    用于验证API密钥并获取账户唯一标识，确保一个用户在一个交易所只能绑定一个账号
    
    返回账户ID/UID等唯一标识信息
    """
    logger.info(f"[请求] POST /api/account/info - exchange={request.exchange.value}")

    try:
        # 构建交易所配置
        exchange_config = {
            'apiKey': request.api_key,
            'secret': request.api_secret,
            'enableRateLimit': True,
            'options': {
                'defaultType': 'spot',
                'adjustForTimeDifference': True,
            }
        }

        # 启用测试网
        if request.sandbox:
            exchange_config['sandbox'] = True

        # OKX需要passphrase
        if request.exchange == ExchangeType.OKX and request.passphrase:
            exchange_config['password'] = request.passphrase

        # 创建交易所实例
        exchange_map = {
            ExchangeType.OKX: ccxt.okx,
            ExchangeType.BINANCE: ccxt.binance,
            ExchangeType.HTX: ccxt.htx,
            ExchangeType.GATE: ccxt.gate,
        }

        exchange_class = exchange_map[request.exchange]
        exchange = exchange_class(exchange_config)

        # 根据不同交易所获取账户信息
        account_info = {}

        if request.exchange == ExchangeType.OKX:
            # OKX: 获取账户配置信息
            result = exchange.private_get_account_config()
            if result and 'data' in result and len(result['data']) > 0:
                data = result['data'][0]
                account_info = {
                    'uid': data.get('uid'),
                    'main_uid': data.get('mainUid'),
                    'account_level': data.get('acctLv'),
                    'label': data.get('label'),
                }

        elif request.exchange == ExchangeType.BINANCE:
            # Binance: 使用 GET /api/v3/account 获取账户信息
            try:
                result = exchange.private_get_account()
                if result and result.get('uid'):
                    account_info = {
                        'uid': str(result.get('uid')),
                        'account_type': result.get('accountType'),
                        'can_trade': result.get('canTrade'),
                        'can_withdraw': result.get('canWithdraw'),
                        'can_deposit': result.get('canDeposit'),
                        'update_time': result.get('updateTime'),
                    }
                else:
                    raise HTTPException(status_code=400, detail="无法获取Binance账户UID，请确认API权限")
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Binance获取账户信息失败: {e}")
                raise HTTPException(status_code=400, detail=f"Binance API请求失败: {str(e)}")

        elif request.exchange == ExchangeType.HTX:
            # HTX: 获取用户UID
            try:
                result = exchange.spotPrivateGetV2UserUid()
                if result and 'data' in result and result['data']:
                    account_info = {
                        'uid': str(result['data']),
                    }
                else:
                    raise HTTPException(status_code=400, detail="无法获取HTX账户UID，请确认API权限")
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"HTX获取账户信息失败: {e}")
                raise HTTPException(status_code=400, detail=f"HTX API请求失败: {str(e)}")

        elif request.exchange == ExchangeType.GATE:
            # Gate: 获取账户详情
            try:
                result = exchange.privateAccountGetDetail()
                if result and 'user_id' in result and result['user_id']:
                    account_info = {
                        'uid': str(result.get('user_id')),
                        'tier': result.get('tier'),
                    }
                else:
                    raise HTTPException(status_code=400, detail="无法获取Gate账户UID，请确认API权限")
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Gate获取账户信息失败: {e}")
                raise HTTPException(status_code=400, detail=f"Gate API请求失败: {str(e)}")

        if not account_info or not account_info.get('uid'):
            raise HTTPException(status_code=400, detail="无法获取账户信息，请检查API密钥是否正确")

        return {
            "success": True,
            "exchange": request.exchange.value,
            "account_info": account_info
        }

    except ccxt.AuthenticationError as e:
        logger.error(f"API认证失败: {e}")
        raise HTTPException(status_code=401, detail=f"API认证失败: {str(e)}")
    except ccxt.ExchangeError as e:
        logger.error(f"交易所错误: {e}")
        raise HTTPException(status_code=400, detail=f"交易所错误: {str(e)}")
    except Exception as e:
        logger.error(f"查询账户信息失败: {e}")
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


# ==================== 新增接口 ====================

@app.post("/api/strategy/modify", response_model=StrategyStatusResponse, summary="修改策略")
async def modify_strategy(request: ModifyStrategyRequest):
    """
    修改策略参数
    
    不可修改：交易所、交易对、首单仓位
    可修改：初始建仓跌幅、补仓倍数、补仓跌幅列表、最大补仓次数、
           上调比例、止盈比例、下调比例、策略类型、最大循环次数、
           停止买入跌幅、循环入单跌幅、循环入单回调
    
    修改后按新参数继续执行，不从头开始
    """
    logger.info(f"[请求] POST /api/strategy/modify - user_id={request.user_id}, strategy_id={request.strategy_id}")
    engine_key = get_engine_key(request.user_id, request.strategy_id)

    if engine_key not in trading_engines:
        raise HTTPException(status_code=404, detail="策略不存在")

    engine = trading_engines[engine_key]

    # 提取要修改的参数
    modify_params = {
        k: v for k, v in request.model_dump().items()
        if k not in ['user_id', 'strategy_id'] and v is not None
    }

    await engine.modify_config(**modify_params)

    return StrategyStatusResponse(
        success=True,
        user_id=request.user_id,
        strategy_id=request.strategy_id,
        state=engine.get_state(),
        latest_price=engine.latest_kline.close if engine.latest_kline else None,
        message="策略参数已修改"
    )


@app.post("/api/strategy/delete", response_model=BaseResponse, summary="删除策略")
async def delete_strategy(request: DeleteStrategyRequest):
    """
    删除策略
    
    删除后将清除此任务，不会继续买入也不会执行卖出
    如果有挂单会撤销，持仓需用户自行去交易所处理
    """
    logger.info(f"[请求] POST /api/strategy/delete - user_id={request.user_id}, strategy_id={request.strategy_id}")
    engine_key = get_engine_key(request.user_id, request.strategy_id)

    if engine_key not in trading_engines:
        raise HTTPException(status_code=404, detail="策略不存在")

    engine = trading_engines[engine_key]
    await engine.delete()

    # 从引擎列表中移除
    del trading_engines[engine_key]

    return BaseResponse(
        success=True,
        message="策略已删除，挂单已撤销，持仓需自行处理",
        user_id=request.user_id,
        strategy_id=request.strategy_id
    )


@app.post("/api/strategy/pause-add", response_model=StrategyStatusResponse, summary="暂停补仓")
async def pause_add_position(request: PauseAddPositionRequest):
    """
    暂停补仓
    
    不再执行下跌补仓操作，但会继续执行平仓操作
    如果当前有补仓挂单，会撤销
    """
    logger.info(f"[请求] POST /api/strategy/pause-add - user_id={request.user_id}, strategy_id={request.strategy_id}")
    engine_key = get_engine_key(request.user_id, request.strategy_id)

    if engine_key not in trading_engines:
        raise HTTPException(status_code=404, detail="策略不存在")

    engine = trading_engines[engine_key]
    await engine.pause_add_position()

    return StrategyStatusResponse(
        success=True,
        user_id=request.user_id,
        strategy_id=request.strategy_id,
        state=engine.get_state(),
        latest_price=engine.latest_kline.close if engine.latest_kline else None,
        message="已暂停补仓，止盈操作继续执行"
    )


@app.post("/api/strategy/resume-add", response_model=StrategyStatusResponse, summary="恢复补仓")
async def resume_add_position(request: ResumeAddPositionRequest):
    """恢复补仓"""
    logger.info(f"[请求] POST /api/strategy/resume-add - user_id={request.user_id}, strategy_id={request.strategy_id}")
    engine_key = get_engine_key(request.user_id, request.strategy_id)

    if engine_key not in trading_engines:
        raise HTTPException(status_code=404, detail="策略不存在")

    engine = trading_engines[engine_key]
    await engine.resume_add_position()

    return StrategyStatusResponse(
        success=True,
        user_id=request.user_id,
        strategy_id=request.strategy_id,
        state=engine.get_state(),
        latest_price=engine.latest_kline.close if engine.latest_kline else None,
        message="已恢复补仓"
    )


@app.post("/api/strategy/manual-add", response_model=StrategyStatusResponse, summary="一键补仓")
async def manual_add_position(request: ManualAddPositionRequest):
    """
    一键补仓
    
    按照当前阶段的补仓比例和金额执行市价补仓
    如果有挂单会先撤销，然后市价买入
    执行完成后继续下一次补仓逻辑
    """
    logger.info(f"[请求] POST /api/strategy/manual-add - user_id={request.user_id}, strategy_id={request.strategy_id}")
    engine_key = get_engine_key(request.user_id, request.strategy_id)

    if engine_key not in trading_engines:
        raise HTTPException(status_code=404, detail="策略不存在")

    engine = trading_engines[engine_key]
    success = await engine.manual_add_position()

    if not success:
        raise HTTPException(status_code=400, detail="补仓失败，可能无持仓或已达最大补仓次数")

    return StrategyStatusResponse(
        success=True,
        user_id=request.user_id,
        strategy_id=request.strategy_id,
        state=engine.get_state(),
        latest_price=engine.latest_kline.close if engine.latest_kline else None,
        message="一键补仓成功"
    )


@app.post("/api/strategy/manual-close", response_model=StrategyStatusResponse, summary="一键平仓")
async def manual_close_position(request: ManualClosePositionRequest):
    """
    一键平仓
    
    不管盈亏，市价卖出所有持仓
    若是循环单，平仓后结束策略不再循环
    """
    logger.info(
        f"[请求] POST /api/strategy/manual-close - user_id={request.user_id}, strategy_id={request.strategy_id}")
    engine_key = get_engine_key(request.user_id, request.strategy_id)

    if engine_key not in trading_engines:
        raise HTTPException(status_code=404, detail="策略不存在")

    engine = trading_engines[engine_key]
    success = await engine.manual_close_position()

    if not success:
        raise HTTPException(status_code=400, detail="平仓失败，可能无持仓")

    # 平仓后从引擎列表移除
    del trading_engines[engine_key]

    return StrategyStatusResponse(
        success=True,
        user_id=request.user_id,
        strategy_id=request.strategy_id,
        state=engine.get_state(),
        latest_price=engine.latest_kline.close if engine.latest_kline else None,
        message="一键平仓成功，策略已结束"
    )


# ==================== 账户查询接口 ====================

@app.post("/api/account/balance", summary="查询账户余额")
async def get_account_balance(request: GetBalanceRequest):
    """
    查询指定交易所指定用户的账户余额
    返回交易所返回的完整余额数据
    """
    logger.info(f"[请求] POST /api/account/balance - exchange={request.exchange.value}, sandbox={request.sandbox}")

    try:
        loop = asyncio.get_event_loop()

        def fetch_okx_balance():
            """OKX余额查询 - 直接使用requests调用API，手动处理时间戳"""
            # 先获取OKX服务器时间
            base_url = "https://www.okx.com"
            if request.sandbox:
                base_url = "https://www.okx.com"  # OKX模拟盘也用同一个域名
            # 获取服务器时间
            try:
                time_resp = requests.get(f"{base_url}/api/v5/public/time", timeout=10)
                server_time_ms = int(time_resp.json()['data'][0]['ts'])
                # 使用服务器时间生成ISO格式时间戳
                server_timestamp = datetime.fromtimestamp(server_time_ms / 1000, tz=timezone.utc).strftime(
                    '%Y-%m-%dT%H:%M:%S.') + f'{(server_time_ms % 1000):03d}Z'
                # logger.info(f"OKX服务器时间: {server_timestamp}")
            except Exception as e:
                logger.error(f"获取OKX服务器时间失败: {e}")
                raise
            # 生成签名
            method = 'GET'
            request_path = '/api/v5/account/balance'
            body = ''

            # 签名: base64(hmac-sha256(timestamp + method + requestPath + body, secretKey))
            prehash = server_timestamp + method + request_path + body
            signature = base64.b64encode(
                hmac.new(
                    request.api_secret.encode('utf-8'),
                    prehash.encode('utf-8'),
                    hashlib.sha256
                ).digest()
            ).decode('utf-8')

            # 请求头
            passphrase = request.passphrase or ''
            # logger.info(
            #     f"OKX passphrase长度: {len(passphrase)}, 前2字符: {passphrase[:2] if len(passphrase) >= 2 else passphrase}")

            headers = {
                'OK-ACCESS-KEY': request.api_key,
                'OK-ACCESS-SIGN': signature,
                'OK-ACCESS-TIMESTAMP': server_timestamp,
                'OK-ACCESS-PASSPHRASE': passphrase,
                'Content-Type': 'application/json'
            }

            # 模拟盘需要额外header
            if request.sandbox:
                headers['x-simulated-trading'] = '1'

            # 发送请求
            response = requests.get(f"{base_url}{request_path}", headers=headers, timeout=30)
            data = response.json()
            # logger.info(f"OKX响应: {data}")

            result = {}
            if data.get('code') == '0' and data.get('data'):
                details = data['data'][0].get('details', [])
                for item in details:
                    ccy = item.get('ccy', '')
                    if ccy:
                        eq = float(item.get('eq', 0) or 0)
                        avail = float(item.get('availBal', 0) or 0)
                        frozen = float(item.get('frozenBal', 0) or 0)
                        if eq > 0:
                            result[ccy] = {
                                'free': avail,
                                'used': frozen,
                                'total': eq
                            }
            elif data.get('code') != '0':
                raise Exception(f"OKX API错误: {data.get('msg', 'Unknown error')}")

            return result

        def fetch_binance_balance():
            """Binance余额查询"""
            exchange = ccxt.binance({
                'apiKey': request.api_key,
                'secret': request.api_secret,
                'enableRateLimit': True,
            })
            if request.sandbox:
                exchange.set_sandbox_mode(True)

            # 手动同步服务器时间（重试3次）
            max_retries = 3
            for attempt in range(1, max_retries + 1):
                try:
                    server_time = exchange.fetch_time()
                    local_time = exchange.milliseconds()
                    exchange.options['timeDifference'] = local_time - server_time
                    logger.info(f"Binance时间同步完成，时间差: {exchange.options['timeDifference']}ms")
                    break
                except Exception as e:
                    logger.warning(f"Binance时间同步失败(第{attempt}次): {e}")
                    if attempt < max_retries:
                        time.sleep(1)  # 等待1秒后重试
                    else:
                        raise Exception(f"Binance网络异常，时间同步失败，请稍后重试")

            response = exchange.privateGetAccount()
            result = {}
            if response and 'balances' in response:
                for item in response['balances']:
                    asset = item.get('asset', '')
                    free = float(item.get('free', 0) or 0)
                    locked = float(item.get('locked', 0) or 0)
                    total = free + locked
                    if total > 0:
                        result[asset] = {'free': free, 'used': locked, 'total': total}
            return result

        def fetch_htx_balance():
            """HTX余额查询"""
            exchange = ccxt.htx({
                'apiKey': request.api_key,
                'secret': request.api_secret,
                'enableRateLimit': True,
            })
            if request.sandbox:
                exchange.set_sandbox_mode(True)

            # 先同步服务器时间
            exchange.load_time_difference()

            accounts = exchange.privateGetAccountAccounts()
            spot_account_id = None
            if accounts and 'data' in accounts:
                for acc in accounts['data']:
                    if acc.get('type') == 'spot' and acc.get('state') == 'working':
                        spot_account_id = acc.get('id')
                        break
            if not spot_account_id:
                return {}
            response = exchange.privateGetAccountAccountsIdBalance({'id': spot_account_id})
            result = {}
            if response and 'data' in response and 'list' in response['data']:
                balances = {}
                for item in response['data']['list']:
                    currency = item.get('currency', '').upper()
                    balance_type = item.get('type', '')
                    balance = float(item.get('balance', 0) or 0)
                    if currency not in balances:
                        balances[currency] = {'free': 0, 'used': 0, 'total': 0}
                    if balance_type == 'trade':
                        balances[currency]['free'] = balance
                    elif balance_type == 'frozen':
                        balances[currency]['used'] = balance
                for currency, data in balances.items():
                    data['total'] = data['free'] + data['used']
                    if data['total'] > 0:
                        result[currency] = data
            return result

        def fetch_gate_balance():
            """Gate余额查询"""
            exchange = ccxt.gate({
                'apiKey': request.api_key,
                'secret': request.api_secret,
                'enableRateLimit': True,
                'options': {
                    'adjustForTimeDifference': True,  # 自动同步服务器时间
                }
            })
            if request.sandbox:
                exchange.set_sandbox_mode(True)

            response = exchange.privateSpotGetAccounts()
            result = {}
            if response:
                for item in response:
                    currency = item.get('currency', '')
                    available = float(item.get('available', 0) or 0)
                    locked = float(item.get('locked', 0) or 0)
                    total = available + locked
                    if total > 0:
                        result[currency] = {'free': available, 'used': locked, 'total': total}
            return result

        # 根据交易所类型选择查询方法
        fetch_map = {
            ExchangeType.OKX: fetch_okx_balance,
            ExchangeType.BINANCE: fetch_binance_balance,
            ExchangeType.HTX: fetch_htx_balance,
            ExchangeType.GATE: fetch_gate_balance,
        }

        fetch_func = fetch_map.get(request.exchange)
        if not fetch_func:
            raise HTTPException(status_code=400, detail=f"不支持的交易所: {request.exchange}")

        filtered_balance = await loop.run_in_executor(None, fetch_func)

        return {
            "success": True,
            "exchange": request.exchange.value,
            "data": filtered_balance,
            "message": "查询成功"
        }

    except Exception as e:
        logger.error(f"查询余额失败: {e}")
        raise HTTPException(status_code=500, detail=f"查询余额失败: {str(e)}")


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8006, reload=True)
    a = False
