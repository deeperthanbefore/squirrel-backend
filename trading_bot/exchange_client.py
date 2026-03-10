# exchange_client.py - 交易所客户端封装
import ccxt
import ccxt.pro as ccxtpro
import asyncio
from typing import Optional, Dict, Any, Callable
from models import ExchangeType, KlineData, StrategyConfig
import logging
# logging.basicConfig 已移除，使用传入的logger


class ExchangeClient:
    """
    交易所客户端类
    封装ccxt框架，提供统一的交易所操作接口
    """

    def __init__(self, config: StrategyConfig, logger=None):
        """
        初始化交易所客户端

        Args:
            config: 交易配置，包含交易所类型和API密钥
            logger: 日志记录器（可选），如果传入则使用，否则使用默认logger
        """
        self.config = config
        self.exchange: Optional[ccxtpro.Exchange] = None
        self.sync_exchange: Optional[ccxt.Exchange] = None

        # 使用传入的logger，或使用默认的logger
        self.logger = logger if logger else logging.getLogger(__name__)
        self._init_exchange()

    def _init_exchange(self):
        """
        根据配置初始化对应的交易所实例
        支持OKX、Binance、HTX、Gate四个交易所
        支持测试网/模拟盘模式
        """
        exchange_config = {
            'apiKey': self.config.api_key,
            'secret': self.config.api_secret,
            'enableRateLimit': True,
            'options': {
                'defaultType': 'spot',  # 现货交易
                'adjustForTimeDifference': True,  # 自动同步服务器时间，解决时间戳过期问题
            }
        }

        # Gate.io 特殊配置：市价买单直接传入花费金额
        if self.config.exchange == ExchangeType.GATE:
            exchange_config['options']['createMarketBuyOrderRequiresPrice'] = False

        # 启用测试网/模拟盘
        if self.config.sandbox:
            exchange_config['sandbox'] = True
            self.logger.info("已启用测试网/模拟盘模式")

        # OKX需要passphrase
        if self.config.exchange == ExchangeType.OKX and self.config.passphrase:
            exchange_config['password'] = self.config.passphrase

        # 根据交易所类型创建实例
        exchange_map = {
            ExchangeType.OKX: (ccxtpro.okx, ccxt.okx),
            ExchangeType.BINANCE: (ccxtpro.binance, ccxt.binance),
            ExchangeType.HTX: (ccxtpro.htx, ccxt.htx),
            ExchangeType.GATE: (ccxtpro.gate, ccxt.gate),
        }

        pro_class, sync_class = exchange_map[self.config.exchange]
        self.exchange = pro_class(exchange_config)
        self.sync_exchange = sync_class(exchange_config)

        self.logger.info(f"已初始化交易所: {self.config.exchange.value}")
        # 时间同步缓存
        self._last_sync_time = 0  # 上次同步时间戳（毫秒）
        self._sync_interval = 60000  # 同步间隔

    async def sync_time(self, force: bool = False):
        """
        同步交易所服务器时间
        
        Args:
            force: 是否强制同步，忽略缓存
        """
        # 检查是否需要同步（60秒内不重复同步）
        current_time = self.exchange.milliseconds() if self.exchange else 0
        if not force and (current_time - self._last_sync_time) < self._sync_interval:
            return self.exchange.options.get('timeDifference', 0)

        try:
            # 获取服务器时间
            server_time = await self.exchange.fetch_time()
            local_time = self.exchange.milliseconds()
            time_diff = local_time - server_time

            # 设置时间差到exchange实例
            self.exchange.options['timeDifference'] = time_diff
            if self.sync_exchange:
                self.sync_exchange.options['timeDifference'] = time_diff

            self._last_sync_time = local_time
            # self.logger.info(f"时间同步完成，时间差: {time_diff}ms")
            return time_diff
        except Exception as e:
            self.logger.warning(f"时间同步失败: {e}")
            return 0

    async def watch_klines(self, symbol: str, callback: Callable[[KlineData], None]):
        """
        通过WebSocket实时获取1分钟K线数据
        
        Args:
            symbol: 交易对，如 BTC/USDT
            callback: K线数据回调函数
        """
        # 先同步服务器时间
        await self.sync_time()

        self.logger.info(f"开始监听K线: {symbol}")

        while True:
            try:
                # 使用ccxt.pro的watchOHLCV获取实时K线
                ohlcv = await self.exchange.watch_ohlcv(symbol, '1m')

                if ohlcv and len(ohlcv) > 0:
                    # 获取最新的K线数据
                    latest = ohlcv[-1]
                    kline = KlineData(
                        timestamp=latest[0],
                        open=latest[1],
                        high=latest[2],
                        low=latest[3],
                        close=latest[4],
                        volume=latest[5]
                    )
                    await callback(kline)

            except Exception as e:
                self.logger.error(f"获取K线数据出错: {e}")
                # 出错后重新同步时间
                await self.sync_time()
                await asyncio.sleep(5)  # 出错后等待5秒重试

    async def create_limit_buy_order(self, symbol: str, amount: float, price: float) -> Optional[Dict[str, Any]]:
        """
        创建限价买单（带重试机制）
        
        Args:
            symbol: 交易对
            amount: 购买数量
            price: 限价价格
            
        Returns:
            订单信息字典，失败返回None
            
        Raises:
            Exception: 重试3次后仍失败，抛出异常
        """
        max_retries = 3
        last_error = None
        
        for attempt in range(1, max_retries + 1):
            try:
                await self.sync_time()
                order = await self.exchange.create_limit_buy_order(symbol, amount, price)
                self.logger.info(f"创建买单成功: {order['id']}, 价格: {price}, 数量: {amount}")
                return order
            except Exception as e:
                last_error = e
                self.logger.warning(f"创建买单失败(第{attempt}次): {e}")
                if attempt < max_retries:
                    await asyncio.sleep(1)  # 等待1秒后重试
        
        # 3次都失败，抛出异常
        logger.error(f"创建买单失败，已重试{max_retries}次: {last_error}")
        raise Exception(f"挂单失败: {last_error}")

    async def create_limit_sell_order(self, symbol: str, amount: float, price: float) -> Optional[Dict[str, Any]]:
        """
        创建限价卖单(平仓)（带重试机制）
        
        Args:
            symbol: 交易对
            amount: 卖出数量
            price: 限价价格
            
        Returns:
            订单信息字典，失败返回None
            
        Raises:
            Exception: 重试3次后仍失败，抛出异常
        """
        max_retries = 3
        last_error = None
        
        for attempt in range(1, max_retries + 1):
            try:
                await self.sync_time()
                order = await self.exchange.create_limit_sell_order(symbol, amount, price)
                self.logger.info(f"创建卖单成功: {order['id']}, 价格: {price}, 数量: {amount}")
                return order
            except Exception as e:
                last_error = e
                self.logger.warning(f"创建卖单失败(第{attempt}次): {e}")
                if attempt < max_retries:
                    await asyncio.sleep(1)  # 等待1秒后重试
        
        # 3次都失败，抛出异常
        logger.error(f"创建卖单失败，已重试{max_retries}次: {last_error}")
        raise Exception(f"挂单失败: {last_error}")

    async def create_stop_market_sell_order(self, symbol: str, amount: float, trigger_price: float) -> Optional[
        Dict[str, Any]]:
        """
        创建条件单市价卖出（止盈单）
        当价格达到触发价时，以市价卖出
        
        Args:
            symbol: 交易对
            amount: 卖出数量
            trigger_price: 触发价格
            
        Returns:
            订单信息字典，失败返回None
        """
        try:
            await self.sync_time()
            # 不同交易所的条件单参数略有不同
            params = {}

            if self.config.exchange == ExchangeType.BINANCE:
                # Binance使用TAKE_PROFIT_MARKET
                params = {
                    'stopPrice': trigger_price,
                    'type': 'TAKE_PROFIT_MARKET'
                }
            elif self.config.exchange == ExchangeType.OKX:
                # OKX条件单参数
                params = {
                    'triggerPrice': trigger_price,
                    'ordType': 'trigger',
                    'triggerPxType': 'last'  # 使用最新价触发
                }
            elif self.config.exchange == ExchangeType.HTX:
                # HTX条件单参数
                params = {
                    'stopPrice': trigger_price,
                    'type': 'stop-market'
                }
            elif self.config.exchange == ExchangeType.GATE:
                # Gate条件单参数
                params = {
                    'stopPrice': trigger_price,
                    'type': 'market'
                }

            # 创建条件市价卖单
            order = await self.exchange.create_order(
                symbol=symbol,
                type='market',
                side='sell',
                amount=amount,
                params=params
            )
            self.logger.info(f"创建条件市价卖单成功: {order['id']}, 触发价: {trigger_price}, 数量: {amount}")
            return order
        except Exception as e:
            self.logger.error(f"创建条件市价卖单失败: {e}")
            return None

    async def cancel_order(self, order_id: str, symbol: str, is_algo: bool = False) -> bool:
        """
        撤销订单
        Args:
            order_id: 订单ID
            symbol: 交易对
            is_algo: 是否为条件单/算法单
        Returns:
            是否撤销成功
        """
        try:
            await self.sync_time()
            if is_algo and self.config.exchange == ExchangeType.OKX:
                # OKX条件单需要使用特殊的撤销方式
                await self.exchange.cancel_order(order_id, symbol, params={'stop': True})
            elif is_algo and self.config.exchange == ExchangeType.BINANCE:
                # Binance条件单撤销
                await self.exchange.cancel_order(order_id, symbol, params={'type': 'STOP_MARKET'})
            else:
                await self.exchange.cancel_order(order_id, symbol)
            self.logger.info(f"撤销订单成功: {order_id}")
            return True

        except Exception as e:
            # 如果订单已成交或已撤销，也视为成功
            error_msg = str(e).lower()
            if 'filled' in error_msg or 'canceled' in error_msg or 'does not exist' in error_msg:
                self.logger.info(f"订单已成交或已撤销: {order_id}")
                return True
            self.logger.error(f"撤销订单失败: {e}")
            return False

    async def fetch_order(self, order_id: str, symbol: str, is_algo: bool = False) -> Optional[Dict[str, Any]]:
        """
        查询订单状态
        Args:
            order_id: 订单ID
            symbol: 交易对
            is_algo: 是否为条件单/算法单
            
        Returns:
            订单信息字典
        """
        try:
            await self.sync_time()
            if is_algo and self.config.exchange == ExchangeType.OKX:
                # OKX条件单需要使用特殊的查询方式
                order = await self.exchange.fetch_order(order_id, symbol, params={'stop': True})
            elif is_algo and self.config.exchange == ExchangeType.BINANCE:
                # Binance条件单查询
                order = await self.exchange.fetch_order(order_id, symbol, params={'type': 'STOP_MARKET'})
            else:
                order = await self.exchange.fetch_order(order_id, symbol)
            return order
        except Exception as e:
            self.logger.error(f"查询订单失败: {e}")
            return None

    async def get_ticker_price(self, symbol: str) -> Optional[float]:
        """
        获取当前市场价格
        
        Args:
            symbol: 交易对
            
        Returns:
            当前价格
        """
        try:
            await self.sync_time()
            ticker = await self.exchange.fetch_ticker(symbol)
            return ticker['last']
        except Exception as e:
            self.logger.error(f"获取价格失败: {e}")
            return None

    async def create_market_buy_order(self, symbol: str, amount: float, cost: float = None) -> tuple:
        """
        创建市价买单
        
        Args:
            symbol: 交易对
            amount: 购买数量（币的数量）
            cost: 花费金额（USDT），Gate.io必须传入此参数
            
        Returns:
            tuple: (order, error_message)
            - 成功时: (订单字典, None)
            - 失败时: (None, 错误信息字符串)
        """
        try:
            await self.sync_time()
            
            # Gate.io 市价买单需要使用 create_order + quoteQty 参数
            if self.config.exchange == ExchangeType.GATE:
                if cost is None:
                    error_msg = "Gate.io 市价买单必须提供 cost 参数（花费的USDT金额）"
                    self.logger.error(error_msg)
                    return None, error_msg
                # Gate.io: 使用 quoteQty 参数指定花费的 USDT 金额
                order = await self.exchange.create_order(
                    symbol, 'market', 'buy', cost, None, {'quoteQty': cost}
                )
                self.logger.info(f"市价买单成功(Gate): {order['id']}, 花费: {cost} USDT")
            else:
                # 其他交易所: amount 参数传入购买的币数量
                order = await self.exchange.create_market_buy_order(symbol, amount)
                self.logger.info(f"市价买单成功: {order['id']}, 数量: {amount}")
            
            return order, None
        except Exception as e:
            error_msg = str(e)
            self.logger.error(f"市价买单失败: {error_msg}")
            return None, error_msg

    async def create_market_sell_order(self, symbol: str, amount: float) -> tuple:
        """
        创建市价卖单
        
        Args:
            symbol: 交易对
            amount: 卖出数量
            
        Returns:
            tuple: (order, error_message)
            - 成功时: (订单字典, None)
            - 失败时: (None, 错误信息字符串)
        """
        try:
            await self.sync_time()
            order = await self.exchange.create_market_sell_order(symbol, amount)
            self.logger.info(f"市价卖单成功: {order['id']}, 数量: {amount}")
            return order, None
        except Exception as e:
            error_msg = str(e)
            self.logger.error(f"市价卖单失败: {error_msg}")
            return None, error_msg

    async def fetch_balance(self, currency: str = None) -> Optional[Dict[str, Any]]:
        """
        查询账户余额
        
        Args:
            currency: 币种，如 'BTC'、'USDT'，为None时返回所有
            
        Returns:
            余额信息字典
        """
        try:
            await self.sync_time()
            balance = await self.exchange.fetch_balance()
            if currency:
                return {
                    'free': balance.get(currency, {}).get('free', 0),
                    'used': balance.get(currency, {}).get('used', 0),
                    'total': balance.get(currency, {}).get('total', 0)
                }
            return balance
        except Exception as e:
            self.logger.error(f"查询余额失败: {e}")
            return None

    async def fetch_position(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        查询指定交易对的持仓信息（现货）
        
        Args:
            symbol: 交易对，如 'BTC/USDT'
            
        Returns:
            持仓信息: {'amount': 持仓数量, 'avg_price': 无法获取返回None}
        """
        try:
            # 从symbol中提取base货币，如 BTC/USDT -> BTC
            base_currency = symbol.split('/')[0]

            balance = await self.fetch_balance(base_currency)
            if balance:
                total_amount = balance.get('total', 0)
                self.logger.info(f"查询持仓: {symbol}, 数量: {total_amount}")
                return {
                    'amount': total_amount,
                    'avg_price': None  # 现货无法直接获取持仓均价
                }
            return None
        except Exception as e:
            self.logger.error(f"查询持仓失败: {e}")
            return None

    async def close(self):
        """关闭交易所连接"""
        if self.exchange:
            await self.exchange.close()
            self.logger.info("交易所连接已关闭")
