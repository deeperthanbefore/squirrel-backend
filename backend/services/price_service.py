"""
价格服务模块

提供缓存优先的价格获取功能，支持回退到币安 API。

需求：2.1-2.6
"""
import json
import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional, Tuple

import redis.asyncio as redis

from config import settings
from services.binance_service import (
    BinanceService,
    BinanceAPIError,
    PriceDataUnavailableError,
)

logger = logging.getLogger(__name__)


class PriceData:
    """价格数据类"""
    
    def __init__(
        self,
        symbol: str,
        price: Decimal,
        real_price: Decimal,
        timestamp: datetime,
        is_mixed: bool
    ):
        self.symbol = symbol
        self.price = price
        self.real_price = real_price
        self.timestamp = timestamp
        self.is_mixed = is_mixed
    
    @classmethod
    def from_dict(cls, data: dict) -> "PriceData":
        """从字典创建 PriceData 实例"""
        return cls(
            symbol=data["symbol"],
            price=Decimal(str(data["price"])),
            real_price=Decimal(str(data["real_price"])),
            timestamp=datetime.fromisoformat(data["timestamp"]),
            is_mixed=data["is_mixed"]
        )


class PriceService:
    """
    价格服务
    
    提供缓存优先的价格获取功能，支持回退到币安 API。
    
    需求：2.1-2.6
    """
    
    # 价格来源常量
    SOURCE_REDIS_CACHE = "REDIS_CACHE"
    SOURCE_BINANCE_TICKER = "BINANCE_TICKER"
    
    def __init__(self):
        """初始化价格服务"""
        self._redis_client: Optional[redis.Redis] = None
        self._redis_connected: bool = False
        self._binance_service = BinanceService()
        
        # 需求：2.3 - 缓存价格最大有效期（秒）
        self._cache_max_age_seconds: float = getattr(
            settings, 'PRICE_CACHE_MAX_AGE', 2.0
        )
    
    async def connect_redis(self) -> bool:
        """
        连接 Redis。
        
        连接到价格引擎使用的 Redis 数据库（数据库 2），
        以获取价格引擎存储的价格历史数据。
        
        Returns:
            是否连接成功
        """
        try:
            # 使用价格引擎的 Redis 数据库（数据库 2）
            # 价格引擎将价格历史存储在 redis://redis:6379/2
            redis_url = getattr(settings, 'PRICE_ENGINE_REDIS_URL', 'redis://redis:6379/2')
            
            self._redis_client = redis.from_url(
                redis_url,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=getattr(settings, 'REDIS_CONNECTION_TIMEOUT', 5),
                socket_timeout=getattr(settings, 'REDIS_OPERATION_TIMEOUT', 2)
            )
            
            # 测试连接
            await self._redis_client.ping()
            self._redis_connected = True
            logger.info(f"PriceService Redis 连接成功: {redis_url}")
            return True
            
        except (redis.ConnectionError, redis.TimeoutError) as e:
            logger.warning(f"PriceService Redis 连接失败，将降级到币安 API: {e}")
            self._redis_connected = False
            self._redis_client = None
            return False
        except Exception as e:
            logger.error(f"PriceService Redis 连接时发生未预期错误: {e}")
            self._redis_connected = False
            self._redis_client = None
            return False
    
    async def close(self) -> None:
        """关闭连接"""
        if self._redis_client:
            try:
                await self._redis_client.close()
                logger.info("PriceService Redis 连接已关闭")
            except Exception as e:
                logger.warning(f"关闭 PriceService Redis 连接时出错: {e}")
            finally:
                self._redis_client = None
                self._redis_connected = False
        
        if self._binance_service:
            await self._binance_service.close()
    
    async def get_cached_price(self, symbol: str) -> Optional[PriceData]:
        """
        从 Redis 缓存获取最新价格。
        
        使用 ZREVRANGE 从 price_history:{symbol} 有序集合中获取最新一条记录。
        
        Args:
            symbol: 平台符号（如 BTC/AXI）
        
        Returns:
            价格数据，不存在返回 None
        
        Redis 操作:
            ZREVRANGE price_history:{symbol} 0 0
        
        需求：2.2 - 从有序集合中仅查询最新的一条记录
        """
        if not self._redis_connected or not self._redis_client:
            logger.debug(f"Redis 未连接，无法获取缓存价格: {symbol}")
            return None
        
        try:
            key = f"price_history:{symbol}"
            
            # 需求：2.2 - 使用 ZREVRANGE 获取 score 最大的单个条目
            results = await self._redis_client.zrevrange(
                key, 0, 0, withscores=False
            )
            
            if not results:
                logger.debug(f"缓存中无价格数据: {symbol}")
                return None
            
            # 解析 JSON 数据
            data = json.loads(results[0])
            price_data = PriceData.from_dict(data)
            
            logger.debug(
                f"从缓存获取价格: {symbol}, "
                f"price={price_data.price}, timestamp={price_data.timestamp}"
            )
            
            return price_data
            
        except json.JSONDecodeError as e:
            logger.error(f"解析缓存价格 JSON 失败 ({symbol}): {e}")
            return None
        except redis.RedisError as e:
            logger.warning(f"Redis 读取失败 ({symbol}): {e}")
            return None
        except Exception as e:
            logger.error(f"获取缓存价格时发生未预期错误 ({symbol}): {e}")
            return None
    
    def _is_price_fresh(self, timestamp: datetime) -> bool:
        """
        检查价格是否在有效期内。
        
        Args:
            timestamp: 价格时间戳
        
        Returns:
            是否在有效期内（2 秒）
        
        需求：2.3 - 缓存价格的时间戳在当前时间 2 秒以内
        """
        shanghai_tz = timezone(timedelta(hours=8))
        now = datetime.now(shanghai_tz)
        
        # 确保 timestamp 有时区信息
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=shanghai_tz)
        
        age_seconds = (now - timestamp).total_seconds()
        is_fresh = age_seconds <= self._cache_max_age_seconds
        
        logger.debug(
            f"价格新鲜度检查: age={age_seconds:.3f}s, "
            f"max_age={self._cache_max_age_seconds}s, fresh={is_fresh}"
        )
        
        return is_fresh
    
    async def get_price_at_time(
        self,
        symbol: str,
        target_time: datetime
    ) -> Optional[PriceData]:
        """
        获取指定时间点之前最近的价格。
        
        使用 ZREVRANGEBYSCORE 从 price_history:{symbol} 有序集合中
        获取时间戳小于等于 target_time 的最新一条记录。
        
        Args:
            symbol: 平台符号（如 BTC/AXI）
            target_time: 目标时间点
        
        Returns:
            价格数据，不存在返回 None
        
        Redis 操作:
            ZREVRANGEBYSCORE price_history:{symbol} {target_time_ms} -inf LIMIT 0 1
        """
        if not self._redis_connected or not self._redis_client:
            logger.debug(f"Redis 未连接，无法获取历史价格: {symbol}")
            return None
        
        try:
            key = f"price_history:{symbol}"
            
            # 确保 target_time 有时区信息
            if target_time.tzinfo is None:
                target_time = target_time.replace(tzinfo=timezone.utc)
            
            # 转换为毫秒级时间戳
            target_time_ms = int(target_time.timestamp() * 1000)
            
            # 使用 ZREVRANGEBYSCORE 获取 target_time 之前最近的价格
            # max=target_time_ms, min=-inf, 按 score 降序，取第一条
            results = await self._redis_client.zrevrangebyscore(
                key,
                max=target_time_ms,
                min="-inf",
                start=0,
                num=1
            )
            
            if not results:
                logger.debug(
                    f"缓存中无 {target_time.isoformat()} 之前的价格数据: {symbol}"
                )
                return None
            
            # 解析 JSON 数据
            data = json.loads(results[0])
            price_data = PriceData.from_dict(data)
            
            logger.debug(
                f"从缓存获取历史价格: {symbol}, "
                f"price={price_data.price}, "
                f"price_timestamp={price_data.timestamp}, "
                f"target_time={target_time}"
            )
            
            return price_data
            
        except json.JSONDecodeError as e:
            logger.error(f"解析缓存价格 JSON 失败 ({symbol}): {e}")
            return None
        except redis.RedisError as e:
            logger.warning(f"Redis 读取失败 ({symbol}): {e}")
            return None
        except Exception as e:
            logger.error(f"获取历史价格时发生未预期错误 ({symbol}): {e}")
            return None
    
    async def get_current_price(
        self,
        symbol: str,
        allow_fallback: bool = True
    ) -> Tuple[Decimal, str]:
        """
        获取当前价格（缓存优先）。
        
        优先从 Redis 缓存获取价格，缓存过期或不可用时回退到币安 API。
        
        Args:
            symbol: 平台符号（如 BTC/AXI）
            allow_fallback: 是否允许回退到币安 API
        
        Returns:
            (价格, 来源) 元组
            来源: "REDIS_CACHE" 或 "BINANCE_TICKER"
        
        Raises:
            PriceDataUnavailableError: 无法获取价格
        
        需求：2.1, 2.3, 2.4, 2.5, 2.6
        """
        # 需求：2.1 - 首先尝试从 Redis 缓存获取价格
        cached_price = await self.get_cached_price(symbol)
        
        if cached_price is not None:
            # 需求：2.3 - 检查缓存价格是否在有效期内
            if self._is_price_fresh(cached_price.timestamp):
                logger.info(
                    f"使用缓存价格: {symbol}, price={cached_price.price}, "
                    f"source={self.SOURCE_REDIS_CACHE}"
                )
                # 需求：2.6 - 返回来源 "REDIS_CACHE"
                return cached_price.price, self.SOURCE_REDIS_CACHE
            else:
                logger.debug(f"缓存价格已过期: {symbol}")
        
        # 需求：2.4, 2.5 - 缓存过期或不可用时回退到币安 API
        if not allow_fallback:
            raise PriceDataUnavailableError(
                f"缓存价格不可用且不允许回退: {symbol}"
            )
        
        logger.info(f"回退到币安 API 获取价格: {symbol}")
        
        try:
            # 转换为币安符号格式
            binance_symbol = BinanceService.convert_symbol_to_binance_format(symbol)
            
            # 从币安 API 获取价格
            price = await self._binance_service.get_current_price(binance_symbol)
            
            logger.info(
                f"从币安 API 获取价格: {symbol}, price={price}, "
                f"source={self.SOURCE_BINANCE_TICKER}"
            )
            
            # 需求：2.6 - 返回来源 "BINANCE_TICKER"
            return price, self.SOURCE_BINANCE_TICKER
            
        except (BinanceAPIError, PriceDataUnavailableError) as e:
            logger.error(f"从币安 API 获取价格失败 ({symbol}): {e}")
            raise PriceDataUnavailableError(
                f"无法获取价格 ({symbol}): {str(e)}"
            ) from e
    
    @property
    def is_redis_connected(self) -> bool:
        """检查 Redis 是否已连接"""
        return self._redis_connected
    
    @property
    def cache_max_age_seconds(self) -> float:
        """获取缓存最大有效期（秒）"""
        return self._cache_max_age_seconds


# 全局价格服务实例
price_service = PriceService()
