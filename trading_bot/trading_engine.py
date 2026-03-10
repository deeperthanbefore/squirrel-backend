# trading_engine.py - 交易引擎核心逻辑
import asyncio
import os
import time
from typing import Optional, List
from models import StrategyConfig, StrategyState, SystemStatus, KlineData, StrategyType, ExchangeType
from exchange_client import ExchangeClient
import logging
import json
from datetime import datetime
import yaml
import aiohttp


def load_config():
    """加载yaml配置文件"""
    config_path = os.path.join(os.path.dirname(__file__), 'config.yaml')
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


# 加载配置
APP_CONFIG = load_config()


def setup_strategy_logger(user_id: str, exchange: str, symbol: str, strategy_id: str) -> logging.Logger:
    """
    为每个策略创建独立的日志记录器
    
    日志目录结构: logs/{user_id}/{exchange}/{symbol}-{strategy_id}.log
    
    Args:
        user_id: 用户ID
        exchange: 交易所名称
        symbol: 交易对
        strategy_id: 策略ID
    
    Returns:
        配置好的Logger实例
    """
    # 创建日志目录
    log_dir = os.path.join("logs", str(user_id), exchange)
    os.makedirs(log_dir, exist_ok=True)

    # 日志文件名：交易对-策略ID.log（将/替换为_）
    safe_symbol = symbol.replace("/", "_")
    log_file = os.path.join(log_dir, f"{safe_symbol}-{strategy_id}.log")

    # 创建独立的logger
    logger_name = f"{user_id}_{exchange}_{safe_symbol}_{strategy_id}"
    strategy_logger = logging.getLogger(logger_name)
    strategy_logger.setLevel(logging.INFO)
    # 避免重复添加handler
    if not strategy_logger.handlers:
        # 文件handler
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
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

        strategy_logger.addHandler(file_handler)
        strategy_logger.addHandler(console_handler)

    return strategy_logger


class TradingEngine:
    """
    交易引擎类
    实现马丁格尔策略的核心交易逻辑
    
    核心循环逻辑：
    挂单 -> 循环检查(订单状态 -> 未成交则检查K线是否需要更新挂单) -> 成交后进入下一阶段
    """

    def __init__(self, config: StrategyConfig):
        """
        初始化交易引擎
        """
        self.config = config
        self.status = SystemStatus.STOPPED
        self.client: Optional[ExchangeClient] = None
        self.kline_history: List[KlineData] = []
        self.latest_kline: Optional[KlineData] = None
        self._running = False

        # 初始化策略专属日志
        self.logger = setup_strategy_logger(
            config.user_id,
            config.exchange.value,
            config.symbol,
            config.strategy_id
        )

        # 内部状态
        self._is_paused = False
        self._is_add_paused = False  # 是否暂停补仓
        self._current_cycle = -1  # 当前循环次数（-1表示未建仓，0表示首次建仓，1+表示循环建仓次数）
        self._current_add_position_times = 0
        self._initial_price: Optional[float] = None
        self._avg_position_price: Optional[float] = None
        self._total_position_amount = 0.0
        self._total_position_cost = 0.0
        self._highest_price: Optional[float] = None
        self._lowest_price: Optional[float] = None
        self._pending_order_id: Optional[str] = None
        self._pending_order_amount = 0.0
        self._pending_order_price = 0.0
        self._last_position_amount = 0.0
        self._last_position_cost = 0.0  # 上一次买入金额

        # 补仓冷却标记
        self._last_add_position_time = 0.0  # 上次补仓时间戳

        # 并发控制
        self._operation_lock = asyncio.Lock()  # 操作锁，防止手动操作与主循环冲突
        self._manual_operation_flag = False  # 标记是否正在执行手动操作
        self._manual_add_completed = False  # 标记一键补仓已完成，主循环需要跳过当前订单检查
        self._manual_close_completed = False  # 标记一键平仓已完成

        # 积分不足暂停标记
        self._points_insufficient = False

        # K线获取失败计数
        self._kline_fail_count = 0
        self._max_kline_fail_count = 5  # 连续失败5次后暂停策略

        # 订单失败计数
        self._buy_fail_count = 0  # 买单连续失败次数
        self._sell_fail_count = 0  # 卖单连续失败次数
        self._max_order_fail_count = 5  # 连续失败5次后暂停策略

        # 状态同步相关
        self._last_sync_time = 0  # 上次同步时间戳
        self._sync_interval = APP_CONFIG['backend'].get('sync_interval', 60)  # 同步间隔（秒）

        # 行情涨跌幅缓存（24小时涨跌幅）
        self._market_change_percent: Optional[float] = None

    async def _get_user_points(self) -> Optional[float]:
        """
        从后端获取用户积分
        
        接口: GET {base_url}/{get_points_endpoint}?user_id={user_id}
        返回: {"points": 100.5}
        
        Returns:
            用户积分数量，失败返回None
        """
        try:
            base_url = APP_CONFIG['backend']['base_url']
            endpoint = APP_CONFIG['backend']['get_points_endpoint']
            timeout = APP_CONFIG['backend'].get('timeout', 10)

            url = f"{base_url}/{endpoint}"
            params = {"user_id": self.config.user_id}  # user_id 已经是 int 类型

            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=timeout) as response:
                    if response.status == 200:
                        data = await response.json()
                        # 返回格式: {"points": 100.5}
                        if 'points' in data:
                            return float(data['points'])
                    self.logger.error(f"获取用户积分失败: HTTP {response.status}")
                    return None
        except Exception as e:
            self.logger.error(f"获取用户积分异常: {e}")
            return None

    async def _check_points_sufficient(self, expected_profit: float) -> bool:
        """
        检查用户积分是否足够
        
        Args:
            expected_profit: 预期利润
            
        Returns:
            积分是否足够
        """
        if expected_profit <= 0:
            # 没有盈利，不需要检查积分
            return True

        # 计算所需积分
        required_points = expected_profit * self.config.profit_points_ratio

        # 获取用户积分
        user_points = await self._get_user_points()

        if user_points is None:
            self.logger.warning("无法获取用户积分，跳过积分检查")
            return True  # 获取失败时默认允许继续

        if user_points < required_points:
            self.logger.warning(
                f"积分不足: 用户积分={user_points}, 所需积分={required_points:.4f} "
                f"(预期利润={expected_profit:.4f} * 比例={self.config.profit_points_ratio})")
            return False

        self.logger.info(f"积分检查通过: 用户积分={user_points}, 所需积分={required_points:.4f}")
        return True

    async def _sync_to_backend(
            self,
            order_id: str = None,
            trade_type: int = None,
            filled_amount: float = None,
            filled_quantity: float = None,
            filled_price: float = None,
            trade_status: int = 0,
            msg: str = None,
            detail_profit_loss: float = None,
            is_important: bool = False
    ):
        """
        统一的后端同步接口 - 用于订单成交、状态同步、暂停/停止通知
        
        接口: POST {base_url}/api/v1/user/strategy/update_position_data
        
        Args:
            order_id: 订单ID（有订单成交时传入）
            trade_type: 交易类型 0->买入, 1->卖出
            filled_amount: 成交金额
            filled_quantity: 成交数量
            filled_price: 成交均价
            trade_status: 交易状态 0->交易完成, 1->订单异常
            msg: 消息（如挂单失败原因）
            detail_profit_loss: 本次卖单的盈利金额（仅卖出时传入）
            is_important: 是否重要通知（订单成交、状态改变），重要通知会无限重试
        """
        base_url = APP_CONFIG['backend']['base_url']
        endpoint = APP_CONFIG['backend']['update_position_endpoint']
        url = f"{base_url}/{endpoint}"

        # 计算当前价格和盈亏
        current_price = self.latest_kline.close if self.latest_kline else (filled_price or 0)
        profit_loss = 0.0
        profit_loss_percent = 0.0

        if self._avg_position_price and self._avg_position_price > 0 and self._total_position_amount > 0:
            current_value = current_price * self._total_position_amount
            profit_loss = current_value - self._total_position_cost
            # 盈亏幅度 = (当前价 - 均价) / 均价（小数形式）
            profit_loss_percent = (current_price - self._avg_position_price) / self._avg_position_price

        # 行情24h涨跌幅（从缓存获取，交易所返回的是百分比，转为小数）
        change_percent = (self._market_change_percent / 100) if self._market_change_percent is not None else 0

        # 策略状态: 0->暂停中, 1->已启用, 2->已结束
        if self.status == SystemStatus.STOPPED:
            strategy_status = 2
        elif self._is_paused:
            strategy_status = 0
        else:
            strategy_status = 1

        # 做单次数：已建仓则为补仓次数+1，未建仓则为0
        current_order_count = (self._current_add_position_times + 1) if self._total_position_amount > 0 else 0

        # 构建请求体
        payload = {
            "user_id": self.config.user_id,
            "strategy_id": self.config.strategy_id,
            "strategy_status": strategy_status,
            "status": self.status.value,
            "is_paused": self._is_paused,
            "is_add_paused": self._is_add_paused,
            "profit_loss": round(profit_loss, 4),
            "change_percent": round(change_percent, 6),  # 行情24h涨跌幅（小数）
            "profit_loss_percent": round(profit_loss_percent, 6),  # 持仓盈亏幅度（小数）
            "initial_price": round(self._initial_price, 4) if self._initial_price else None,
            "current_cycle": self._current_cycle,
            "current_add_position_times": self._current_add_position_times,
            "current_order_count": current_order_count,  # 做单次数
            "avg_position_price": round(self._avg_position_price, 4) if self._avg_position_price else None,
            "total_position_amount": round(self._total_position_amount, 8),
            "total_position_cost": round(self._total_position_cost, 4),
            "last_position_amount": round(self._last_position_cost, 4),  # 复用此参数存储上次买入金额
            "highest_price": round(self._highest_price, 4) if self._highest_price else None,
            "lowest_price": round(self._lowest_price, 4) if self._lowest_price else None,
            "pending_order_id": self._pending_order_id
        }

        # 如果有订单成交信息，添加交易明细
        if order_id:
            payload["detail_order_id"] = str(order_id)
            payload["detail_trade_type"] = trade_type
            payload["detail_amount"] = round(filled_amount, 4) if filled_amount else 0
            payload["detail_quantity"] = round(filled_quantity, 8) if filled_quantity else 0
            payload["detail_average_price"] = round(filled_price, 4) if filled_price else 0
            payload["detail_trade_status"] = trade_status
            # 如果是卖出订单且有盈利金额，添加到请求体
            if trade_type == 1 and detail_profit_loss is not None:
                payload["detail_profit_loss"] = round(detail_profit_loss, 4)

        # 如果有消息（如挂单失败原因），添加到请求体
        if msg:
            payload["msg"] = msg

        # 重试逻辑
        retry_count = 0
        retry_delay = 2  # 初始重试延迟（秒）

        # 判断是否需要重试：订单成交或重要状态改变
        should_retry = order_id is not None or is_important

        while True:
            try:
                timeout = aiohttp.ClientTimeout(total=10)
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    async with session.post(url, json=payload) as response:
                        if response.status == 200:
                            if order_id:
                                self.logger.info(
                                    f"同步后端成功(订单成交): order_id={order_id}, type={'买入' if trade_type == 0 else '卖出'}")
                            elif is_important:
                                self.logger.info(f"同步后端成功(状态改变): status={self.status.value}")
                            return  # 成功，退出重试循环
                        else:
                            error_msg = f"同步后端失败: HTTP {response.status}"
                            if should_retry:
                                # 重要通知失败，需要重试
                                retry_count += 1
                                self.logger.warning(f"{error_msg}, 第{retry_count}次重试...")
                                await asyncio.sleep(retry_delay)
                                # 指数退避，最大延迟30秒
                                retry_delay = min(retry_delay * 1.5, 30)
                            else:
                                # 定时同步失败，不重试
                                self.logger.warning(error_msg)
                                return
            except asyncio.TimeoutError:
                if should_retry:
                    retry_count += 1
                    self.logger.warning(f"同步后端超时, 第{retry_count}次重试...")
                    await asyncio.sleep(retry_delay)
                    retry_delay = min(retry_delay * 1.5, 30)
                else:
                    self.logger.warning("同步后端超时")
                    return
            except Exception as e:
                if should_retry:
                    retry_count += 1
                    self.logger.warning(f"同步后端异常: {e}, 第{retry_count}次重试...")
                    await asyncio.sleep(retry_delay)
                    retry_delay = min(retry_delay * 1.5, 30)
                else:
                    self.logger.warning(f"同步后端异常: {e}")
                    return

    async def _notify_backend_pause(self, msg: str = None):
        """
        通知后端策略暂停（积分不足/跌幅过大/挂单失败等）
        
        Args:
            msg: 暂停原因消息（如挂单失败时的交易所返回信息）
        """
        await self._sync_to_backend(msg=msg, is_important=True)
        self.logger.info(f"已通知后端策略暂停: strategy_id={self.config.strategy_id}, msg={msg}")

    async def _sync_state_to_backend(self):
        """定时同步策略状态到后端"""
        await self._sync_to_backend()

    async def _notify_backend_order_filled(
            self,
            order_id: str,
            trade_type: int,
            filled_amount: float,
            filled_quantity: float,
            filled_price: float,
            trade_status: int = 0,
            strategy_status: int = None,
            detail_profit_loss: float = None
    ):
        """订单成交后通知后端"""
        await self._sync_to_backend(
            order_id=order_id,
            trade_type=trade_type,
            filled_amount=filled_amount,
            filled_quantity=filled_quantity,
            filled_price=filled_price,
            trade_status=trade_status,
            detail_profit_loss=detail_profit_loss
        )

    def restore_state(self, state: StrategyState):
        """
        从后端传入的状态恢复

        Args:
            state: 策略状态对象
        """
        self.status = state.status
        self._is_paused = state.is_paused
        self._is_add_paused = state.is_add_paused
        self._current_cycle = state.current_cycle
        self._current_add_position_times = state.current_add_position_times
        # 将0.0转换为None，避免误判
        self._initial_price = state.initial_price if state.initial_price and state.initial_price > 0 else None
        self._avg_position_price = state.avg_position_price if state.avg_position_price and state.avg_position_price > 0 else None
        self._total_position_amount = state.total_position_amount
        self._total_position_cost = state.total_position_cost
        self._last_position_amount = state.last_position_amount  # 已废弃，保留字段
        self._last_position_cost = state.last_position_amount if state.last_position_amount and self._last_position_amount > 0 else 0.0  # 从last_position_amount读取金额

        # 状态一致性检查
        if self._current_add_position_times > 0 and self._last_position_cost <= 0:
            self.logger.warning(
                f"状态不一致: 补仓次数={self._current_add_position_times} > 0, 但上次金额={self._last_position_cost} <= 0, 重置为0")
            self._current_add_position_times = 0

        # 恢复最高价/最低价（如果有），否则从当前价格开始追踪
        self._highest_price = state.highest_price if state.highest_price and state.highest_price > 0 else None
        self._lowest_price = state.lowest_price if state.lowest_price and state.lowest_price > 0 else None
        # 恢复挂单ID（如果有），主循环会检查订单状态
        self._pending_order_id = state.pending_order_id
        self._pending_order_amount = 0.0
        self._pending_order_price = 0.0
        self._last_add_position_time = 0.0  # 重置补仓冷却时间
        self.logger.info(
            f"状态已恢复: 循环={self._current_cycle}, 补仓={self._current_add_position_times}, "
            f"上次金额={self._last_position_cost:.2f}, 持仓均价={self._avg_position_price}, "
            f"挂单ID={self._pending_order_id}")

    def get_state(self) -> StrategyState:
        """
        获取当前状态（供后端保存）

        Returns:
            策略状态对象
        """
        return StrategyState(
            status=self.status,
            is_paused=self._is_paused,
            is_add_paused=self._is_add_paused,
            current_cycle=self._current_cycle,
            current_add_position_times=self._current_add_position_times,
            initial_price=self._initial_price,
            avg_position_price=self._avg_position_price,
            total_position_amount=self._total_position_amount,
            total_position_cost=self._total_position_cost,
            last_position_amount=self._last_position_cost,  # 存储上次买入金额
            # 新增字段
            highest_price=self._highest_price,
            lowest_price=self._lowest_price,
            pending_order_id=self._pending_order_id
        )

    async def start(self):
        """启动交易引擎"""
        self.client = ExchangeClient(self.config, logger=self.logger)  # 传入策略logger，让exchange_client的日志也写入文件
        self._running = True

        # 打印策略配置参数（带中文注释）
        self.logger.info("========== 策略配置参数 ==========")
        self.logger.info(f"用户ID: {self.config.user_id}")
        self.logger.info(f"策略ID: {self.config.strategy_id}")
        self.logger.info(f"交易所: {self.config.exchange.value}")
        self.logger.info(f"交易对: {self.config.symbol}")
        self.logger.info(f"首单仓位(USDT): {self.config.first_position}")
        self.logger.info(f"补仓倍数: {self.config.position_multiplier}")
        self.logger.info(f"最大补仓次数: {self.config.max_add_position_times}")
        self.logger.info(f"补仓跌幅列表: {self.config.add_position_drop_list}")
        self.logger.info(f"上调比例(回调): {self.config.up_adjust_ratio} ({self.config.up_adjust_ratio * 100}%)")
        self.logger.info(f"止盈比例: {self.config.take_profit_ratio} ({self.config.take_profit_ratio * 100}%)")
        self.logger.info(f"下调比例: {self.config.down_adjust_ratio} ({self.config.down_adjust_ratio * 100}%)")
        self.logger.info(f"最大循环次数: {self.config.max_cycle_times}")
        self.logger.info(f"策略类型: {self.config.strategy_type.value}")
        self.logger.info(f"停止买入跌幅: {self.config.stop_buy_drop_ratio} ({self.config.stop_buy_drop_ratio * 100}%)")
        self.logger.info(f"循环入单跌幅: {self.config.cycle_entry_drop} ({self.config.cycle_entry_drop * 100}%)")
        self.logger.info(
            f"循环入单回调: {self.config.cycle_entry_callback} ({self.config.cycle_entry_callback * 100}%)")
        self.logger.info(f"是否测试网: {self.config.sandbox}")
        self.logger.info(f"盈利积分比例: {self.config.profit_points_ratio} ({self.config.profit_points_ratio * 100}%)")
        self.logger.info("===================================")

        # 如果状态还是STOPPED，说明是首次启动
        if self.status == SystemStatus.STOPPED:
            self.status = SystemStatus.WAITING_ENTRY
            self.logger.info("系统启动，开始新的交易循环")
        else:
            self.logger.info(f"系统恢复，当前状态: {self.status.value}")
            self.logger.info(
                f"恢复状态: 循环次数={self._current_cycle}, 补仓次数={self._current_add_position_times}, 持仓均价={self._avg_position_price}, 持仓数量={self._total_position_amount}")

            # 如果有挂单ID，检查订单状态
            if self._pending_order_id:
                await self._check_pending_order_on_restore()

        await self._main_loop()

    async def _check_pending_order_on_restore(self):
        """
        恢复时检查挂单状态（兼容旧版本）
        由于现在使用市价单，不再有挂单状态，直接清除挂单ID
        """
        try:
            self.logger.info(f"检查恢复时的挂单状态: order_id={self._pending_order_id}")
            order = await self.client.fetch_order(self._pending_order_id, self.config.symbol)

            if not order:
                self.logger.warning("无法获取订单信息，清除挂单ID")
                self._pending_order_id = None
                return

            order_status = order.get('status', '')
            self.logger.info(f"订单状态: {order_status}")

            if order_status == 'closed':
                # 订单已成交，获取成交信息
                filled_price = order.get('average') or order.get('price') or 0
                filled_amount = order.get('filled') or 0
                order_id = order.get('id') or self._pending_order_id
                side = order.get('side', '')

                if side == 'buy':
                    # 买入订单成交（建仓或补仓）
                    if self._total_position_amount == 0:
                        # 首次建仓
                        self._total_position_amount = filled_amount
                        filled_cost = filled_amount * filled_price
                        self._total_position_cost = filled_cost
                        self._avg_position_price = filled_price
                        self._last_position_amount = filled_amount
                        self._last_position_cost = filled_cost
                        self._highest_price = filled_price
                        self._lowest_price = filled_price
                        self.logger.info(f"恢复时发现建仓单已成交: 均价={filled_price}, 数量={filled_amount}")
                    else:
                        # 补仓
                        filled_cost = filled_amount * filled_price
                        self._total_position_cost += filled_cost
                        self._total_position_amount += filled_amount
                        self._avg_position_price = self._total_position_cost / self._total_position_amount
                        self._last_position_amount = filled_amount
                        self._last_position_cost = filled_cost
                        old_add_times = self._current_add_position_times
                        self._current_add_position_times += 1
                        self._highest_price = self._avg_position_price
                        self._lowest_price = self._avg_position_price
                        self.logger.info(
                            f"恢复时发现补仓单已成交: order_id={order_id}, 成交价={filled_price}, 数量={filled_amount}, 金额={filled_cost:.2f} USDT, 新均价={self._avg_position_price:.6f}, 补仓次数: {old_add_times} → {self._current_add_position_times}")

                    await self._notify_backend_order_filled(order_id, 0, filled_amount * filled_price, filled_amount,
                                                            filled_price)
                    self.status = SystemStatus.WAITING_PROFIT
                    self.logger.info(f"恢复处理完成，清除挂单ID: {self._pending_order_id} → None")

                elif side == 'sell':
                    # 卖出订单成交（止盈）
                    # 注意：current_cycle 在循环建仓成功时已经+1，这里不加1
                    filled_cost = filled_amount * filled_price
                    self.logger.info(
                        f"恢复时发现止盈单已成交! order_id={order_id}, 循环次数: {self._current_cycle}, 均价={filled_price}, 数量={filled_amount}, 金额={filled_cost:.2f} USDT")
                    await self._notify_backend_order_filled(order_id, 1, filled_cost, filled_amount, filled_price)

                    # 判断策略是否结束
                    # 循环次数已经在循环建仓成功时+1，直接判断即可
                    if self._is_add_paused or self.config.strategy_type == StrategyType.SINGLE or self._current_cycle >= self.config.max_cycle_times:
                        self.logger.info("策略完成，系统停止")
                        await self.stop()
                    else:
                        self._reset_for_new_cycle()

                self._pending_order_id = None

            elif order_status == 'canceled':
                # 订单已取消，清除挂单ID，根据持仓情况设置状态
                self.logger.info(f"订单已被取消，清除挂单ID: {self._pending_order_id} → None")
                self._pending_order_id = None
                if self._total_position_amount > 0:
                    self.status = SystemStatus.WAITING_PROFIT
                else:
                    self.status = SystemStatus.WAITING_ENTRY

            else:
                # 订单仍在挂单中（旧版本遗留），撤销并清除
                self.logger.info(f"发现旧版本遗留挂单({order_status})，尝试撤销: {self._pending_order_id}")
                try:
                    await self.client.cancel_order(self._pending_order_id, self.config.symbol)
                    self.logger.info(f"已撤销旧版本遗留挂单: {self._pending_order_id}")
                except Exception as cancel_error:
                    self.logger.warning(f"撤销旧版本挂单失败: {cancel_error}")
                self._pending_order_id = None
                if self._total_position_amount > 0:
                    self.status = SystemStatus.WAITING_PROFIT
                else:
                    self.status = SystemStatus.WAITING_ENTRY

        except Exception as e:
            self.logger.error(f"检查挂单状态失败: {e}")
            # 出错时清除挂单ID，根据持仓情况设置状态
            self.logger.info(f"检查失败，清除挂单ID: {self._pending_order_id} → None")
            self._pending_order_id = None
            if self._total_position_amount > 0:
                self.status = SystemStatus.WAITING_PROFIT
            else:
                self.status = SystemStatus.WAITING_ENTRY

    async def _get_actual_position_amount(self) -> float:
        """
        获取交易所实际持仓数量
        
        Returns:
            实际持仓数量，获取失败返回0
        """
        try:
            position = await self.client.fetch_position(self.config.symbol)
            if position:
                return position.get('amount', 0)
            return 0
        except Exception as e:
            self.logger.error(f"获取实际持仓失败: {e}")
            return 0

    async def stop(self):
        """停止交易引擎"""
        self._running = False
        self.status = SystemStatus.STOPPED
        # 通知后端策略已停止（在关闭client之前）
        await self._sync_to_backend(is_important=True)
        if self.client:
            await self.client.close()
        self.logger.info("交易引擎已停止")

    async def pause(self):
        """
        暂停交易引擎
        暂停时撤销所有挂单
        """
        # 撤销当前挂单
        if self._pending_order_id and self.client:
            await self.client.cancel_order(self._pending_order_id, self.config.symbol)
            self.logger.info(f"暂停时撤销挂单: {self._pending_order_id}")
            self._pending_order_id = None
            self._pending_order_amount = 0.0
            self._pending_order_price = 0.0

        self._is_paused = True
        self.status = SystemStatus.PAUSED
        self.logger.info(f"系统已暂停，补仓次数: {self._current_add_position_times}, 循环次数: {self._current_cycle}")

    def resume(self):
        """恢复交易引擎"""
        self._is_paused = False
        self._points_insufficient = False  # 清除积分不足标记
        if self._avg_position_price:
            self.status = SystemStatus.WAITING_PROFIT
        else:
            self.status = SystemStatus.WAITING_ENTRY
        self.logger.info("系统已恢复运行")

    async def _get_latest_kline(self) -> Optional[KlineData]:
        """
        获取最新的K线数据和行情涨跌幅（并行获取）
        连续失败5次后自动暂停策略
        
        Returns:
            最新K线数据
        """
        try:
            # 先同步服务器时间
            await self.client.sync_time()

            # 并行获取K线和ticker数据
            ohlcv_task = self.client.exchange.fetch_ohlcv(self.config.symbol, '1m', limit=1)
            ticker_task = self.client.exchange.fetch_ticker(self.config.symbol)

            results = await asyncio.gather(ohlcv_task, ticker_task, return_exceptions=True)
            ohlcv = results[0]
            ticker = results[1]

            # 处理ticker结果
            if isinstance(ticker, Exception):
                self.logger.warning(f"获取ticker失败: {ticker}")
            else:
                self._market_change_percent = ticker.get('percentage', 0)

            # 处理K线结果
            if isinstance(ohlcv, Exception):
                raise ohlcv

            if ohlcv and len(ohlcv) > 0:
                latest = ohlcv[-1]
                kline = KlineData(
                    timestamp=latest[0],
                    open=latest[1],
                    high=latest[2],
                    low=latest[3],
                    close=latest[4],
                    volume=latest[5]
                )
                self.latest_kline = kline
                self.kline_history.append(kline)
                if len(self.kline_history) > 1000:
                    self.kline_history = self.kline_history[-1000:]
                # 成功获取，重置失败计数
                self._kline_fail_count = 0
                return kline
        except Exception as e:
            self.logger.error(f"获取K线失败: {e}")
            self._kline_fail_count += 1
            self.logger.warning(f"K线获取连续失败次数: {self._kline_fail_count}/{self._max_kline_fail_count}")

            # 连续失败达到阈值，自动暂停策略
            if self._kline_fail_count >= self._max_kline_fail_count:
                self.logger.error(f"K线获取连续失败{self._max_kline_fail_count}次，自动暂停策略")
                # 撤销当前挂单
                if self._pending_order_id:
                    await self.client.cancel_order(self._pending_order_id, self.config.symbol)
                    self._pending_order_id = None
                    self.logger.info("已撤销挂单")
                # 先暂停再通知后端
                await self.pause()
                await self._notify_backend_pause(msg=f"K线获取连续失败{self._max_kline_fail_count}次")
        return None

    async def _main_loop(self):
        """
        主交易循环
        根据当前状态执行对应的交易逻辑
        """
        while self._running:
            if self._is_paused:
                await asyncio.sleep(1)
                continue

            # 如果正在执行手动操作，跳过本次循环
            if self._manual_operation_flag:
                await asyncio.sleep(0.5)
                continue

            try:
                async with self._operation_lock:
                    # 等待建仓
                    if self.status == SystemStatus.WAITING_ENTRY:
                        await self._wait_for_entry()
                    # 等待止盈（或补仓）
                    elif self.status == SystemStatus.WAITING_PROFIT:
                        await self._wait_for_profit_or_add()
                    else:
                        await asyncio.sleep(1)

                # 定时同步状态到后端（在锁外执行，不阻塞主循环）
                current_time = time.time()
                if current_time - self._last_sync_time >= self._sync_interval:
                    # 使用 create_task 异步执行，不等待结果
                    asyncio.create_task(self._sync_state_to_backend())
                    self._last_sync_time = current_time
            # except asyncio.CancelledError:
            #     pass
            except Exception as e:
                self.logger.error(f"交易循环出错: {e}")
                await asyncio.sleep(5)

    async def _wait_for_entry(self):
        """
        等待建仓条件触发，条件满足时直接市价买入
        
        首次建仓（_current_cycle == 0）：直接市价买入
        循环建仓：
          - cycle_entry_drop == 0：价格上涨 cycle_entry_callback 时市价买入
          - cycle_entry_drop > 0：跌幅达到 cycle_entry_drop，然后反弹 cycle_entry_callback 时市价买入
        """
        kline = await self._get_latest_kline()
        if not kline:
            await asyncio.sleep(1)
            return

        # 获取K线价格数据
        kline_high = kline.high  # K线最高价
        kline_low = kline.low  # K线最低价
        kline_close = kline.close  # K线收盘价（仅用于执行交易时参考）

        # === 首次建仓：直接市价买入 ===
        if self._current_cycle == -1:
            amount = self.config.first_position / kline_close
            cost = self.config.first_position  # 花费的USDT金额
            try:
                order, error_msg = await self.client.create_market_buy_order(
                    self.config.symbol, amount, cost
                )
                if order:
                    # 下单成功，重置失败计数
                    self._buy_fail_count = 0

                    filled_price = order.get('average') or order.get('price') or kline_close
                    order_id = order.get('id') or ''

                    # 根据交易所类型区分处理订单返回数据
                    if self.config.exchange == ExchangeType.GATE:
                        # Gate.io: cost 是金额，需要用金额/均价计算数量
                        filled_cost = order.get('cost') or cost
                        filled_amount = filled_cost / filled_price if filled_price > 0 else amount
                    else:
                        # OKX/Binance/HTX: filled 是数量，cost 是金额
                        filled_amount = order.get('filled') or amount
                        filled_cost = order.get('cost') or (filled_amount * filled_price)

                    self.logger.info(
                        f"首次建仓订单返回: order_id={order_id}, 均价={filled_price}, 数量={filled_amount}, 金额={filled_cost:.2f} USDT")

                    self._initial_price = filled_price
                    self._total_position_amount = filled_amount
                    self._total_position_cost = filled_cost
                    self._avg_position_price = filled_price
                    self._last_position_amount = filled_amount
                    self._last_position_cost = filled_cost
                    self._highest_price = filled_price
                    self._lowest_price = filled_price
                    self._last_add_position_time = 0.0  # 重置补仓时间

                    # 建仓成功，循环次数+1（从-1变成0，表示首次建仓）
                    self._current_cycle += 1

                    # 首次建仓成功，进入等待止盈
                    self.status = SystemStatus.WAITING_PROFIT
                    self.logger.info(
                        f"首次建仓成交: order_id={order_id}, 循环次数={self._current_cycle}, 均价={filled_price}, 数量={filled_amount}, 金额={filled_cost:.2f} USDT")

                    await self._notify_backend_order_filled(
                        order_id=order_id,
                        trade_type=0,
                        filled_amount=filled_cost,
                        filled_quantity=filled_amount,
                        filled_price=filled_price
                    )
                    return
                else:
                    # 下单失败，增加计数
                    self._buy_fail_count += 1
                    self.logger.error(f"首次建仓失败({self._buy_fail_count}/{self._max_order_fail_count}): {error_msg}")

                    if self._buy_fail_count >= self._max_order_fail_count:
                        self.logger.error(f"买单连续失败{self._max_order_fail_count}次，暂停策略")
                        await self.pause()
                        await self._notify_backend_pause(msg=f"买单连续失败{self._max_order_fail_count}次: {error_msg}")
                    return
            except Exception as e:
                self._buy_fail_count += 1
                self.logger.error(f"首次建仓异常({self._buy_fail_count}/{self._max_order_fail_count}): {e}")

                if self._buy_fail_count >= self._max_order_fail_count:
                    await self.pause()
                    await self._notify_backend_pause(msg=f"买单连续失败{self._max_order_fail_count}次: {e}")
                return

        # === 循环建仓 ===
        # 记录初始价格
        if self._initial_price is None or self._initial_price <= 0:
            self._initial_price = kline_close
            self._lowest_price = kline_low
            self._highest_price = kline_high
            self.logger.info(f"循环建仓记录初始价格: {self._initial_price}")

            # 如果循环跌幅为0，立即市价买入，不等待任何条件
            if self.config.cycle_entry_drop == 0:
                amount = self.config.first_position / kline_close
                cost = self.config.first_position  # 花费的USDT金额
                try:
                    order, error_msg = await self.client.create_market_buy_order(
                        self.config.symbol, amount, cost
                    )
                    if order:
                        # 下单成功，重置失败计数
                        self._buy_fail_count = 0

                        filled_price = order.get('average') or order.get('price') or kline_close
                        order_id = order.get('id') or ''

                        # 根据交易所类型区分处理订单返回数据
                        if self.config.exchange == ExchangeType.GATE:
                            # Gate.io: cost 是金额，需要用金额/均价计算数量
                            filled_cost = order.get('cost') or cost
                            filled_amount = filled_cost / filled_price if filled_price > 0 else amount
                        else:
                            # OKX/Binance/HTX: filled 是数量，cost 是金额
                            filled_amount = order.get('filled') or amount
                            filled_cost = order.get('cost') or (filled_amount * filled_price)

                        self.logger.info(
                            f"循环建仓订单返回(立即买入): order_id={order_id}, 均价={filled_price}, 数量={filled_amount}, 金额={filled_cost:.2f} USDT")

                        self._total_position_amount = filled_amount
                        self._total_position_cost = filled_cost
                        self._avg_position_price = filled_price
                        self._last_position_amount = filled_amount
                        self._last_position_cost = filled_cost
                        self._highest_price = filled_price
                        self._lowest_price = filled_price
                        self._last_add_position_time = 0.0  # 重置补仓时间

                        # 循环建仓成功，循环次数+1
                        self._current_cycle += 1

                        self.status = SystemStatus.WAITING_PROFIT
                        self.logger.info(
                            f"循环建仓成交(立即买入): order_id={order_id}, 循环次数={self._current_cycle}, 均价={filled_price}, 数量={filled_amount}, 金额={filled_cost:.2f} USDT")

                        await self._notify_backend_order_filled(
                            order_id=order_id,
                            trade_type=0,
                            filled_amount=filled_cost,
                            filled_quantity=filled_amount,
                            filled_price=filled_price
                        )
                        return
                    else:
                        # 下单失败，增加计数
                        self._buy_fail_count += 1
                        self.logger.error(
                            f"循环建仓失败({self._buy_fail_count}/{self._max_order_fail_count}): {error_msg}")

                        if self._buy_fail_count >= self._max_order_fail_count:
                            self.logger.error(f"买单连续失败{self._max_order_fail_count}次，暂停策略")
                            await self.pause()
                            await self._notify_backend_pause(
                                msg=f"买单连续失败{self._max_order_fail_count}次: {error_msg}")
                        return
                except Exception as e:
                    self._buy_fail_count += 1
                    self.logger.error(f"循环建仓异常({self._buy_fail_count}/{self._max_order_fail_count}): {e}")

                    if self._buy_fail_count >= self._max_order_fail_count:
                        await self.pause()
                        await self._notify_backend_pause(msg=f"买单连续失败{self._max_order_fail_count}次: {e}")
                    return
            else:
                await asyncio.sleep(1)
                return

        entry_drop = self.config.cycle_entry_drop
        callback_ratio = self.config.cycle_entry_callback

        # === cycle_entry_drop > 0：跌幅达到 (entry_drop + callback_ratio) 后开始追踪，反弹 callback_ratio 时买入 ===
        if entry_drop > 0:
            # 更新最低价（使用K线最低价）
            if kline_low < self._lowest_price:
                self._lowest_price = kline_low

            # 计算跌幅（使用K线最低价）
            drop_ratio = (self._initial_price - kline_low) / self._initial_price

            # 触发跌幅 = entry_drop + callback_ratio
            trigger_drop = entry_drop + callback_ratio

            # 跌幅达到触发比例后，检查是否反弹了 callback_ratio
            if drop_ratio >= trigger_drop and self._lowest_price > 0:
                # 计算反弹幅度（K线最低价 vs 追踪的最低价）
                rebound_ratio = (kline_low - self._lowest_price) / self._lowest_price

                if rebound_ratio >= callback_ratio:
                    amount = self.config.first_position / kline_close
                    cost = self.config.first_position  # 花费的USDT金额
                    try:
                        order, error_msg = await self.client.create_market_buy_order(
                            self.config.symbol, amount, cost
                        )
                        if order:
                            # 下单成功，重置失败计数
                            self._buy_fail_count = 0

                            filled_price = order.get('average') or order.get('price') or kline_close
                            order_id = order.get('id') or ''

                            # 根据交易所类型区分处理订单返回数据
                            if self.config.exchange == ExchangeType.GATE:
                                # Gate.io: cost 是金额，需要用金额/均价计算数量
                                filled_cost = order.get('cost') or cost
                                filled_amount = filled_cost / filled_price if filled_price > 0 else amount
                            else:
                                # OKX/Binance/HTX: filled 是数量，cost 是金额
                                filled_amount = order.get('filled') or amount
                                filled_cost = order.get('cost') or (filled_amount * filled_price)

                            self.logger.info(
                                f"循环建仓订单返回(下跌): order_id={order_id}, 均价={filled_price}, 数量={filled_amount}, 金额={filled_cost:.2f} USDT")

                            self._total_position_amount = filled_amount
                            self._total_position_cost = filled_cost
                            self._avg_position_price = filled_price
                            self._last_position_amount = filled_amount
                            self._last_position_cost = filled_cost
                            self._highest_price = filled_price
                            self._lowest_price = filled_price
                            self._last_add_position_time = 0.0  # 重置补仓时间

                            # 循环建仓成功，循环次数+1
                            self._current_cycle += 1

                            self.status = SystemStatus.WAITING_PROFIT
                            self.logger.info(
                                f"循环建仓成交(下跌反弹): order_id={order_id}, 循环次数={self._current_cycle}, 跌幅={drop_ratio:.4f}, 反弹={rebound_ratio:.4f}, 均价={filled_price}, 数量={filled_amount}, 金额={filled_cost:.2f} USDT")

                            await self._notify_backend_order_filled(
                                order_id=order_id,
                                trade_type=0,
                                filled_amount=filled_cost,
                                filled_quantity=filled_amount,
                                filled_price=filled_price
                            )
                            return
                        else:
                            # 下单失败，增加计数
                            self._buy_fail_count += 1
                            self.logger.error(
                                f"循环建仓失败({self._buy_fail_count}/{self._max_order_fail_count}): {error_msg}")

                            if self._buy_fail_count >= self._max_order_fail_count:
                                self.logger.error(f"买单连续失败{self._max_order_fail_count}次，暂停策略")
                                await self.pause()
                                await self._notify_backend_pause(
                                    msg=f"买单连续失败{self._max_order_fail_count}次: {error_msg}")
                            return
                    except Exception as e:
                        self._buy_fail_count += 1
                        self.logger.error(f"循环建仓异常({self._buy_fail_count}/{self._max_order_fail_count}): {e}")

                        if self._buy_fail_count >= self._max_order_fail_count:
                            await self.pause()
                            await self._notify_backend_pause(msg=f"买单连续失败{self._max_order_fail_count}次: {e}")
                        return

        await asyncio.sleep(1)

    async def _wait_for_profit_or_add(self):
        """
        持仓中，等待止盈或补仓条件触发
        条件满足时直接市价成交

        注意：需要处理一键补仓/平仓的情况
        """
        # 检查是否一键补仓已完成
        if self._manual_add_completed:
            self._manual_add_completed = False
            self.logger.info("检测到一键补仓已完成，继续后续逻辑")
            return

        # 检查是否一键平仓已完成
        if self._manual_close_completed:
            self._manual_close_completed = False
            self.logger.info("检测到一键平仓已完成")
            return

        # 检查是否有持仓
        if not self._avg_position_price or self._avg_position_price <= 0:
            self.logger.warning("无持仓均价，无法判断止盈/补仓")
            await asyncio.sleep(1)
            return

        kline = await self._get_latest_kline()
        if not kline:
            await asyncio.sleep(1)
            return

        # 获取K线价格数据
        kline_high = kline.high  # K线最高价（用于止盈判断）
        kline_low = kline.low  # K线最低价（用于补仓判断）
        kline_close = kline.close  # K线收盘价（仅用于执行交易时参考）
        avg_price = self._avg_position_price

        # 更新最高价/最低价（使用K线的最高价和最低价）
        if self._highest_price and kline_high > self._highest_price:
            self._highest_price = kline_high
        if self._lowest_price and kline_low < self._lowest_price:
            self._lowest_price = kline_low

        # === 止盈判断 ===
        # 使用K线最高价计算涨幅
        # 涨幅达到 (take_profit_ratio + down_adjust_ratio) 后开始追踪最高价
        # 从最高点回调 down_adjust_ratio 时市价卖出
        trigger_profit_ratio = self.config.take_profit_ratio + self.config.down_adjust_ratio

        if self._highest_price and self._highest_price > avg_price:
            # 使用K线最高价计算涨幅
            highest_rise = (kline_high - avg_price) / avg_price

            # 涨幅达到触发比例才开始追踪回调
            if highest_rise >= trigger_profit_ratio:
                # 计算回调幅度（K线最高价 vs 追踪的最高价）
                pullback_ratio = (self._highest_price - kline_high) / self._highest_price

                # 回调达到 down_adjust_ratio 时市价卖出
                if pullback_ratio >= self.config.down_adjust_ratio:
                    # 获取实际持仓数量
                    actual_amount = await self._get_actual_position_amount()
                    sell_amount = min(self._total_position_amount,
                                      actual_amount) if actual_amount > 0 else self._total_position_amount

                    if sell_amount <= 0:
                        self.logger.warning("无实际持仓可卖出")
                        await asyncio.sleep(1)
                        return

                    # 计算预期获利（使用K线收盘价作为参考）
                    cost_ratio = sell_amount / self._total_position_amount if self._total_position_amount > 0 else 1
                    sell_cost = self._total_position_cost * cost_ratio
                    expected_revenue = kline_close * sell_amount
                    expected_profit = expected_revenue - sell_cost

                    self.logger.info(
                        f"触发止盈: 最高涨幅={highest_rise:.4f}, 回调={pullback_ratio:.4f}, "
                        f"K线最高价={kline_high:.4f}, K线收盘价={kline_close:.4f}, "
                        f"卖出数量={sell_amount}, 预期利润={expected_profit:.4f} USDT")

                    # 检查用户积分是否足够
                    if not await self._check_points_sufficient(expected_profit):
                        self.logger.error("积分不足，暂停策略")
                        self._points_insufficient = True
                        await self.pause()
                        await self._notify_backend_pause(msg="积分不足")
                        return

                    try:
                        order, error_msg = await self.client.create_market_sell_order(
                            self.config.symbol, sell_amount
                        )
                        if order:
                            # 下单成功，重置失败计数
                            self._sell_fail_count = 0

                            filled_price = order.get('average') or order.get('price') or kline_close
                            filled_amount = order.get('filled') or sell_amount
                            order_id = order.get('id') or ''
                            self.logger.info(
                                f"止盈订单返回: order_id={order_id}, 均价={filled_price}, 数量={filled_amount}")

                            # 计算本次卖单的实际盈利
                            cost_ratio = filled_amount / self._total_position_amount if self._total_position_amount > 0 else 1
                            sell_cost = self._total_position_cost * cost_ratio
                            actual_profit = (filled_amount * filled_price) - sell_cost

                            # 注意：current_cycle 在每次建仓成功时已经+1（包括首次建仓和循环建仓）
                            self.logger.info(
                                f"止盈成交! order_id={order_id}, 循环次数: {self._current_cycle}, 均价={filled_price}, 数量={filled_amount}, 盈利={actual_profit:.4f} USDT")

                            # 判断策略是否结束
                            # 循环次数已经在每次建仓成功时+1，直接判断即可
                            is_strategy_end = (
                                    self._is_add_paused or
                                    self.config.strategy_type == StrategyType.SINGLE or
                                    self._current_cycle >= self.config.max_cycle_times
                            )

                            await self._notify_backend_order_filled(
                                order_id=order_id,
                                trade_type=1,
                                filled_amount=filled_amount * filled_price,
                                filled_quantity=filled_amount,
                                filled_price=filled_price,
                                strategy_status=2 if is_strategy_end else 1,
                                detail_profit_loss=actual_profit
                            )

                            if is_strategy_end:
                                self.logger.info("策略完成，系统停止")
                                await self.stop()
                                return

                            # 重置状态，进入循环入单
                            self._reset_for_new_cycle()
                            return
                        else:
                            # 下单失败，增加计数
                            self._sell_fail_count += 1
                            self.logger.error(
                                f"止盈卖出失败({self._sell_fail_count}/{self._max_order_fail_count}): {error_msg}")

                            if self._sell_fail_count >= self._max_order_fail_count:
                                self.logger.error(f"卖单连续失败{self._max_order_fail_count}次，暂停策略")
                                await self.pause()
                                await self._notify_backend_pause(
                                    msg=f"卖单连续失败{self._max_order_fail_count}次: {error_msg}")
                            return
                    except Exception as e:
                        self._sell_fail_count += 1
                        self.logger.error(f"止盈卖出异常({self._sell_fail_count}/{self._max_order_fail_count}): {e}")

                        if self._sell_fail_count >= self._max_order_fail_count:
                            await self.pause()
                            await self._notify_backend_pause(msg=f"卖单连续失败{self._max_order_fail_count}次: {e}")
                        return

        # === 补仓判断 ===
        # 使用K线最低价计算跌幅
        # 跌幅达到 (required_drop + up_adjust_ratio) 后开始追踪最低价
        # 从最低点反弹 up_adjust_ratio 时市价买入

        # 使用K线最低价计算跌幅
        drop_ratio = (avg_price - kline_low) / avg_price

        # 检查停止买入跌幅
        if drop_ratio >= self.config.stop_buy_drop_ratio:
            self.logger.warning(f"跌幅达到停止买入阈值: {drop_ratio:.4f}，暂停策略")
            await self.pause()
            await self._notify_backend_pause(msg=f"跌幅达到停止买入阈值: {drop_ratio:.4f}")
            return

        # 检查是否达到补仓条件
        add_times = self._current_add_position_times
        current_time = time.time()
        cooldown_period = 5.0  # 补仓冷却时间（秒）

        self.logger.debug(
            f"检查补仓条件: 当前补仓次数={add_times}, 最大次数={self.config.max_add_position_times}, 补仓列表长度={len(self.config.add_position_drop_list)}, 当前跌幅={drop_ratio:.4f}")
        if not self._is_add_paused and add_times < self.config.max_add_position_times and add_times < len(
                self.config.add_position_drop_list):
            required_drop = self.config.add_position_drop_list[add_times]
            # 触发补仓的跌幅 = 补仓跌幅 + 反弹比例
            trigger_drop = required_drop + self.config.up_adjust_ratio
            self.logger.debug(
                f"补仓点位{add_times}: 需要跌幅={required_drop:.4f}, 触发跌幅={trigger_drop:.4f}, 当前跌幅={drop_ratio:.4f}, 最低价={self._lowest_price:.6f}")

            # 跌幅达到触发比例才开始追踪反弹
            if drop_ratio >= trigger_drop and self._lowest_price and self._lowest_price > 0:
                # 计算反弹幅度（K线最低价 vs 追踪的最低价）
                rebound_ratio = (kline_low - self._lowest_price) / self._lowest_price
                self.logger.debug(
                    f"追踪反弹: K线最低价={kline_low:.6f}, 追踪最低价={self._lowest_price:.6f}, 反弹幅度={rebound_ratio:.4f}, 需要反弹={self.config.up_adjust_ratio:.4f}")

                # 反弹达到 up_adjust_ratio 时市价买入
                if rebound_ratio >= self.config.up_adjust_ratio:
                    # 检查补仓冷却时间，防止短时间内重复触发
                    if current_time - self._last_add_position_time < cooldown_period:
                        self.logger.info(
                            f"补仓冷却中: 距离上次补仓仅{current_time - self._last_add_position_time:.2f}秒，跳过本次触发")
                        await asyncio.sleep(1)
                        return

                    # 记录补仓触发时间
                    self._last_add_position_time = current_time
                    self.logger.info(
                        f"触发补仓条件: 补仓次数={add_times}, 上次金额={self._last_position_cost:.2f}, 本次金额={self._last_position_cost * self.config.position_multiplier:.2f}, 跌幅={drop_ratio:.4f}, 反弹={rebound_ratio:.4f}")
                    await self._execute_add_position(kline_close)
                    return

        await asyncio.sleep(1)

    async def _execute_add_position(self, kline_close: float):
        """
        执行补仓（市价买入）
        
        Args:
            kline_close: K线收盘价（仅用于计算买入数量和作为备选价格）
        """
        # 计算本次补仓金额（上次金额 × 补仓倍数）
        cost = self._last_position_cost * self.config.position_multiplier

        # 检查上次买入金额是否有效
        if self._last_position_cost <= 0:
            self.logger.error(f"上次买入金额无效: {self._last_position_cost}，无法补仓")
            await self.pause()
            await self._notify_backend_pause(msg=f"上次买入金额无效: {self._last_position_cost}")
            return

        # 根据金额反推数量（使用K线收盘价作为参考）
        add_amount = cost / kline_close

        try:
            order, error_msg = await self.client.create_market_buy_order(
                self.config.symbol, add_amount, cost
            )
            if order:
                # 下单成功，重置失败计数
                self._buy_fail_count = 0

                filled_price = order.get('average') or order.get('price') or kline_close
                order_id = order.get('id') or ''

                # 根据交易所类型区分处理订单返回数据
                if self.config.exchange == ExchangeType.GATE:
                    # Gate.io: cost 是金额，需要用金额/均价计算数量
                    filled_cost = order.get('cost') or cost
                    filled_amount = filled_cost / filled_price if filled_price > 0 else add_amount
                else:
                    # OKX/Binance/HTX: filled 是数量，cost 是金额
                    filled_amount = order.get('filled') or add_amount
                    filled_cost = order.get('cost') or (filled_amount * filled_price)

                # 检查返回的订单数据是否有效
                if not order_id:
                    self.logger.error("订单返回的ID为空，无法处理")
                    await self.pause()
                    await self._notify_backend_pause(msg="订单返回ID为空")
                    return

                self.logger.info(
                    f"补仓订单返回: order_id={order_id}, 均价={filled_price}, 数量={filled_amount}, 金额={filled_cost:.2f} USDT")

                self._total_position_cost += filled_cost
                self._total_position_amount += filled_amount
                self._avg_position_price = self._total_position_cost / self._total_position_amount
                self._last_position_amount = filled_amount
                self._last_position_cost = filled_cost
                old_add_times = self._current_add_position_times
                self._current_add_position_times += 1
                self._highest_price = self._avg_position_price
                self._lowest_price = self._avg_position_price

                self.logger.info(
                    f"补仓成交: order_id={order_id}, 均价={filled_price}, 数量={filled_amount}, 金额={filled_cost:.2f} USDT, "
                    f"补仓次数: {old_add_times} → {self._current_add_position_times}, 新持仓均价={self._avg_position_price:.6f}")

                await self._notify_backend_order_filled(
                    order_id=order_id,
                    trade_type=0,
                    filled_amount=filled_cost,
                    filled_quantity=filled_amount,
                    filled_price=filled_price
                )
            else:
                # 下单失败，增加计数
                self._buy_fail_count += 1
                self.logger.error(f"补仓失败({self._buy_fail_count}/{self._max_order_fail_count}): {error_msg}")

                if self._buy_fail_count >= self._max_order_fail_count:
                    self.logger.error(f"买单连续失败{self._max_order_fail_count}次，暂停策略")
                    await self.pause()
                    await self._notify_backend_pause(msg=f"买单连续失败{self._max_order_fail_count}次: {error_msg}")
        except Exception as e:
            self._buy_fail_count += 1
            self.logger.error(f"补仓异常({self._buy_fail_count}/{self._max_order_fail_count}): {e}")

            if self._buy_fail_count >= self._max_order_fail_count:
                await self.pause()
                await self._notify_backend_pause(msg=f"买单连续失败{self._max_order_fail_count}次: {e}")

    def _reset_for_new_cycle(self):
        """
        重置状态以开始新的循环
        循环次数保持不变，等待下次建仓成功后+1
        """
        # 重置所有状态
        self._is_paused = False
        self._current_add_position_times = 0
        self._initial_price = None
        self._avg_position_price = None
        self._total_position_amount = 0.0
        self._total_position_cost = 0.0
        self._highest_price = None
        self._lowest_price = None
        self._pending_order_id = None
        self._pending_order_amount = 0.0
        self._pending_order_price = 0.0
        self._last_position_amount = 0.0
        self._last_position_cost = 0.0
        self._last_add_position_time = 0.0
        self.status = SystemStatus.WAITING_ENTRY
        self.logger.info(f"开始循环入单，当前循环次数: {self._current_cycle}")

    # ==================== 新增功能 ====================

    async def modify_config(self, **kwargs):
        """
        修改策略配置（运行中修改）
        只能修改允许的参数，不能修改交易所、交易对、首单仓位
        
        使用锁机制防止与主循环冲突
        
        Args:
            **kwargs: 要修改的参数
        """
        # 设置手动操作标记，让主循环暂停
        self._manual_operation_flag = True

        try:
            async with self._operation_lock:
                allowed_fields = [
                    'position_multiplier', 'add_position_drop_list',
                    'max_add_position_times', 'up_adjust_ratio', 'take_profit_ratio',
                    'down_adjust_ratio', 'strategy_type', 'max_cycle_times',
                    'stop_buy_drop_ratio', 'cycle_entry_drop', 'cycle_entry_callback'
                ]

                for key, value in kwargs.items():
                    if key in allowed_fields and value is not None:
                        setattr(self.config, key, value)
                        self.logger.info(f"修改配置: {key} = {value}")
        finally:
            # 清除手动操作标记
            self._manual_operation_flag = False

    async def delete(self) -> bool:
        """
        删除策略
        撤销所有挂单，停止引擎，不执行任何买卖操作
        
        使用锁机制防止与主循环冲突
        
        Returns:
            是否成功
        """
        # 设置手动操作标记，让主循环暂停
        self._manual_operation_flag = True

        try:
            async with self._operation_lock:
                # 撤销当前挂单
                if self._pending_order_id:
                    await self.client.cancel_order(self._pending_order_id, self.config.symbol)
                    self._pending_order_id = None
                    self.logger.info("已撤销挂单")

                # 停止引擎
                self._running = False
                self.status = SystemStatus.STOPPED

                # 通知后端策略已删除
                await self._sync_to_backend(is_important=True)

                if self.client:
                    await self.client.close()
                self.logger.info("策略已删除，持仓需用户自行处理")
                return True
        finally:
            # 清除手动操作标记
            self._manual_operation_flag = False

    async def pause_add_position(self):
        """
        暂停补仓
        不再执行补仓操作，等待平仓成交后停止策略
        
        由于现在使用市价单，不存在挂单状态，直接设置暂停补仓标记
        平仓成交后停止策略
        
        使用锁机制防止与主循环冲突
        """
        # 设置手动操作标记，让主循环暂停
        self._manual_operation_flag = True

        try:
            async with self._operation_lock:
                self._is_add_paused = True
                self.logger.info("已暂停补仓，平仓成交后将停止策略")

                # 通知后端暂停补仓状态
                await self._sync_to_backend()
        finally:
            # 清除手动操作标记
            self._manual_operation_flag = False

    async def resume_add_position(self):
        """
        恢复补仓
        
        使用锁机制防止与主循环冲突
        """
        # 设置手动操作标记，让主循环暂停
        self._manual_operation_flag = True

        try:
            async with self._operation_lock:
                self._is_add_paused = False
                self.logger.info("已恢复补仓")
        finally:
            # 清除手动操作标记
            self._manual_operation_flag = False

    async def manual_add_position(self) -> bool:
        """
        一键补仓
        按照当前阶段的补仓比例和金额执行市价补仓
        可在任何有持仓的状态下调用，如果有挂单则先撤销
        
        执行流程：
        1. 检查是否有持仓
        2. 检查是否达到最大补仓次数
        3. 撤销当前挂单（如果有）
        4. 市价买入补仓
        5. 更新持仓信息和状态
        6. 设置完成标记，让主循环知道已手动补仓
        
        Returns:
            是否成功
        """
        # 设置手动操作标记，让主循环暂停
        self._manual_operation_flag = True

        try:
            async with self._operation_lock:
                # 检查是否有持仓
                if not self._avg_position_price or self._total_position_amount <= 0:
                    self.logger.warning("无持仓，无法补仓")
                    return False

                # 检查是否达到最大补仓次数
                if self._current_add_position_times >= self.config.max_add_position_times:
                    self.logger.warning("已达到最大补仓次数")
                    return False

                # 如果有挂单，先撤销（可能是补仓单或止盈单，都是限价单）
                if self._pending_order_id:
                    await self.client.cancel_order(self._pending_order_id, self.config.symbol)
                    self._pending_order_id = None
                    self.logger.info("已撤销当前挂单")

                # 获取当前价格用于计算花费
                current_price = self.latest_kline.close if self.latest_kline else self._avg_position_price

                # 计算补仓金额（上次金额 × 补仓倍数）
                cost = self._last_position_cost * self.config.position_multiplier
                # 根据金额反推数量
                add_amount = cost / current_price if current_price else None

                # 市价买入
                order, error_msg = await self.client.create_market_buy_order(self.config.symbol, add_amount, cost)

                if order:
                    # 下单成功，重置失败计数
                    self._buy_fail_count = 0

                    # 获取成交价格
                    filled_price = order.get('average') or order.get('price')
                    order_id = order.get('id') or ''

                    # 根据交易所类型区分处理订单返回数据
                    if self.config.exchange == ExchangeType.GATE:
                        # Gate.io: cost 是金额，需要用金额/均价计算数量
                        filled_cost = order.get('cost') or cost
                        filled_amount = filled_cost / filled_price if filled_price and filled_price > 0 else add_amount
                    else:
                        # OKX/Binance/HTX: filled 是数量，cost 是金额
                        filled_amount = order.get('filled') or add_amount
                        filled_cost = order.get('cost') or (filled_amount * filled_price) if filled_price else cost

                    if not filled_price and self.latest_kline:
                        filled_price = self.latest_kline.close
                    self.logger.info(
                        f"手动补仓订单返回: order_id={order_id}, 均价={filled_price}, 数量={filled_amount}, 金额={filled_cost:.2f} USDT")

                    if not filled_price:
                        self.logger.error("无法获取成交价格")
                        return False

                    # 更新持仓信息
                    self._total_position_cost += filled_cost
                    self._total_position_amount += filled_amount
                    self._avg_position_price = self._total_position_cost / self._total_position_amount
                    self._last_position_amount = filled_amount
                    self._last_position_cost = filled_cost
                    self._current_add_position_times += 1
                    self._highest_price = self._avg_position_price
                    self._lowest_price = self._avg_position_price

                    # 更新状态为等待止盈，设置完成标记
                    self.status = SystemStatus.WAITING_PROFIT
                    self._manual_add_completed = True  # 标记一键补仓已完成

                    self.logger.info(
                        f"一键补仓成功: order_id={order_id}, 数量={filled_amount}, 成交价={filled_price}, 金额={filled_cost:.2f} USDT, 新均价={self._avg_position_price:.6f}, 补仓次数={self._current_add_position_times}")

                    # 通知后端订单成交
                    await self._notify_backend_order_filled(
                        order_id=order_id,
                        trade_type=0,  # 买入
                        filled_amount=filled_cost,
                        filled_quantity=filled_amount,
                        filled_price=filled_price
                    )
                    return True

                self.logger.error(f"手动补仓失败: {error_msg}")
                return False
        finally:
            # 清除手动操作标记
            self._manual_operation_flag = False

    async def manual_close_position(self) -> bool:
        """
        一键平仓（强制平仓）
        不管盈亏，市价卖出所有持仓，平仓后直接停止策略
        
        执行流程：
        1. 检查是否有持仓
        2. 撤销当前挂单（如果有）
        3. 查询实际持仓，如果不够则卖出实际数量
        4. 市价卖出
        5. 停止策略
        
        Returns:
            是否成功
        """
        # 设置手动操作标记，让主循环暂停
        self._manual_operation_flag = True

        try:
            async with self._operation_lock:
                # 检查是否有持仓记录
                if not self._avg_position_price or self._total_position_amount <= 0:
                    self.logger.warning("无持仓记录，无法平仓")
                    return False

                # 如果有挂单，先撤销
                if self._pending_order_id:
                    await self.client.cancel_order(self._pending_order_id, self.config.symbol)
                    self._pending_order_id = None
                    self.logger.info("已撤销当前挂单")

                # 获取实际持仓数量，卖出数量取记录和实际的最小值
                actual_amount = await self._get_actual_position_amount()
                sell_amount = min(self._total_position_amount,
                                  actual_amount) if actual_amount > 0 else self._total_position_amount

                if sell_amount <= 0:
                    self.logger.warning("无实际持仓可卖出")
                    # 清空本地记录，停止策略
                    self._total_position_amount = 0.0
                    self._total_position_cost = 0.0
                    self._avg_position_price = None
                    self._manual_close_completed = True
                    self._running = False
                    self.status = SystemStatus.STOPPED
                    await self._sync_to_backend(is_important=True)
                    self.logger.info("无实际持仓，策略已结束")
                    return True

                if sell_amount < self._total_position_amount:
                    self.logger.warning(
                        f"实际持仓不足: 记录={self._total_position_amount}, 实际={actual_amount}, 将卖出={sell_amount}")

                # 市价卖出
                order, error_msg = await self.client.create_market_sell_order(
                    self.config.symbol,
                    sell_amount
                )

                if order:
                    # 下单成功，重置失败计数
                    self._sell_fail_count = 0

                    # 获取成交信息
                    filled_price = order.get('average') or order.get('price')
                    filled_amount = order.get('filled') or sell_amount
                    order_id = order.get('id') or ''
                    if not filled_price and self.latest_kline:
                        filled_price = self.latest_kline.close
                    self.logger.info(
                        f"手动平仓订单返回: order_id={order_id}, 均价={filled_price}, 数量={filled_amount}")

                    # 计算本次卖单的实际盈利（可能是盈利或亏损）
                    cost_ratio = filled_amount / self._total_position_amount if self._total_position_amount > 0 else 1
                    sell_cost = self._total_position_cost * cost_ratio
                    actual_profit = (filled_amount * filled_price) - sell_cost if filled_price else 0

                    self.logger.info(
                        f"一键平仓成功: order_id={order_id}, 数量={filled_amount}, 盈亏={actual_profit:.4f} USDT")

                    # 先清空持仓信息，设置停止状态
                    self._total_position_amount = 0.0
                    self._total_position_cost = 0.0
                    self._avg_position_price = None
                    self._pending_order_id = None
                    self._manual_close_completed = True
                    self._running = False
                    self.status = SystemStatus.STOPPED

                    # 再通知后端订单成交（策略结束）
                    await self._notify_backend_order_filled(
                        order_id=order_id,
                        trade_type=1,  # 卖出
                        filled_amount=filled_amount * filled_price if filled_price else 0,
                        filled_quantity=filled_amount,
                        filled_price=filled_price or 0,
                        strategy_status=2,  # 策略已结束
                        detail_profit_loss=actual_profit
                    )

                    self.logger.info("策略已结束")
                    return True

                self.logger.error(f"手动平仓失败: {error_msg}")
                return False
        finally:
            # 清除手动操作标记
            self._manual_operation_flag = False
