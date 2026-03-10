import asyncio
import logging
from typing import Dict, Optional, Tuple

import httpx
from sqlalchemy import select

from celery_app import celery_app
from database import AsyncSessionLocal
from models.coin_info import CoinInfo

logger = logging.getLogger(__name__)


async def fetch_binance_price(client: httpx.AsyncClient, symbol: str) -> Optional[Dict[str, str]]:
    """
    Fetch price from Binance API
    API: https://api.binance.com/api/v3/ticker/24hr?symbol={symbol}
    """
    # Normalize symbol: BTC/USDT -> BTCUSDT
    normalized_symbol = symbol.replace("/", "").replace("-", "").upper()
    url = f"https://api.binance.com/api/v3/ticker/24hr"
    
    try:
        response = await client.get(url, params={"symbol": normalized_symbol}, timeout=10.0)
        response.raise_for_status()
        data = response.json()
        return {
            "price": str(data["lastPrice"]),
            "change_percent": str(data["priceChangePercent"])
        }
    except Exception as e:
        logger.warning(f"Binance fetch error for {symbol}: {repr(e)}")
        return None


async def fetch_huobi_price(client: httpx.AsyncClient, symbol: str) -> Optional[Dict[str, str]]:
    """
    Fetch price from Huobi API
    API: https://api.huobi.pro/market/detail/merged?symbol={symbol}
    """
    # Normalize symbol: BTC/USDT -> btcusdt
    normalized_symbol = symbol.replace("/", "").replace("-", "").lower()
    url = f"https://api.huobi.pro/market/detail/merged"
    
    try:
        response = await client.get(url, params={"symbol": normalized_symbol}, timeout=10.0)
        response.raise_for_status()
        data = response.json()
        
        if data.get("status") != "ok":
            logger.warning(f"Huobi error for {symbol}: {data.get('err-msg')}")
            return None
            
        tick = data["tick"]
        close = float(tick["close"])
        open_price = float(tick["open"])
        
        # Calculate percentage change
        if open_price == 0:
            change_percent = 0.0
        else:
            change_percent = ((close - open_price) / open_price) * 100
        
        return {
            "price": str(close),
            "change_percent": f"{change_percent:.2f}"
        }
    except Exception as e:
        logger.warning(f"Huobi fetch error for {symbol}: {e}")
        return None


async def fetch_gateio_price(client: httpx.AsyncClient, symbol: str) -> Optional[Dict[str, str]]:
    """
    Fetch price from Gate.io API
    API: https://api.gateio.ws/api/v4/spot/tickers?currency_pair={symbol}
    """
    # Normalize symbol: BTC/USDT -> BTC_USDT
    if "/" in symbol:
        normalized_symbol = symbol.replace("/", "_").upper()
    elif "_" in symbol:
        normalized_symbol = symbol.upper()
    else:
        # Try to infer separator if missing (assuming USDT pair)
        if symbol.upper().endswith("USDT"):
            normalized_symbol = symbol[:-4].upper() + "_USDT"
        else:
            normalized_symbol = symbol.upper()

    url = f"https://api.gateio.ws/api/v4/spot/tickers"
    
    try:
        response = await client.get(url, params={"currency_pair": normalized_symbol}, timeout=10.0)
        response.raise_for_status()
        data = response.json()
        
        if not data:
            return None
            
        item = data[0]
        return {
            "price": str(item["last"]),
            "change_percent": str(item["change_percentage"])
        }
    except Exception as e:
        logger.warning(f"Gate.io fetch error for {symbol}: {e}")
        return None


async def fetch_okx_price(client: httpx.AsyncClient, symbol: str) -> Optional[Dict[str, str]]:
    normalized_symbol = symbol.upper().replace("/", "-").replace("_", "-")
    if "-" not in normalized_symbol and normalized_symbol.endswith("USDT"):
        normalized_symbol = normalized_symbol[:-4] + "-USDT"
    url = "https://www.okx.com/api/v5/market/ticker"
    try:
        response = await client.get(url, params={"instId": normalized_symbol}, timeout=10.0)
        response.raise_for_status()
        data = response.json()
        arr = data.get("data") or []
        if not arr:
            return None
        item = arr[0]
        last = float(item.get("last", 0))
        open24h = float(item.get("open24h", 0))
        change_percent = 0.0 if open24h == 0 else ((last - open24h) / open24h) * 100
        return {
            "price": str(last),
            "change_percent": f"{change_percent:.2f}"
        }
    except Exception as e:
        logger.warning(f"OKX fetch error for {symbol}: {e}")
        return None


async def process_coin(client: httpx.AsyncClient, coin: CoinInfo) -> Tuple[CoinInfo, Optional[Dict[str, str]]]:
    result = None
    if coin.platform_type == 3:
        result = await fetch_binance_price(client, coin.symbol)
    elif coin.platform_type == 1:
        result = await fetch_huobi_price(client, coin.symbol)
    elif coin.platform_type == 2:
        result = await fetch_gateio_price(client, coin.symbol)
    # elif coin.platform_type == 0:
    #     result = await fetch_okx_price(client, coin.symbol)
    
    return coin, result


async def update_coins_logic():
    """Main logic to update all coin prices"""
    logger.info("Starting coin price update task...")
    
    async with AsyncSessionLocal() as session:
        # Fetch all non-deleted coins
        stmt = select(CoinInfo).where(
            (CoinInfo.delete_status == 0) | (CoinInfo.delete_status == None)
        )
        result = await session.execute(stmt)
        coins = result.scalars().all()
        
        if not coins:
            logger.info("No coins to update.")
            return

        async with httpx.AsyncClient() as client:
            tasks = [process_coin(client, coin) for coin in coins]
            results = await asyncio.gather(*tasks)
        
        updated_count = 0
        for coin, data in results:
            if data:
                coin.price = data["price"]
                coin.change_percent = data["change_percent"]
                session.add(coin)
                updated_count += 1
        
        if updated_count > 0:
            await session.commit()
            logger.info(f"Successfully updated prices for {updated_count} coins.")
        else:
            logger.info("No coin prices updated.")


@celery_app.task
def sync_coin_prices():
    """Celery task entry point"""
    asyncio.run(update_coins_logic())
