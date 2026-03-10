import json
from typing import Optional

from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from api.deps import get_db
from models.coin_info import CoinInfo

router = APIRouter(prefix="/coin-info", tags=["币种"])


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


@router.get(
    "",
    status_code=status.HTTP_200_OK,
)
async def list_coin_info(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=7, ge=1, le=100),
    platform_type: int = Query(default=0, ge=0, le=3),
    session: AsyncSession = Depends(get_db),
):
    conditions = [CoinInfo.platform_type == platform_type]
    total = await session.scalar(
        select(func.count(CoinInfo.id)).where(*conditions)
    )
    result = await session.execute(
        select(CoinInfo)
        .where(*conditions)
        .order_by(CoinInfo.sort.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = result.scalars().all()
    data_items = [
        {
            "name": item.name,
            "symbol": item.symbol,
            "icon_url": item.icon_url,
            "price": "{:.2f}".format(float(item.price)) if item.price else "0.00",
            "change_percent": item.change_percent,
        }
        for item in items
    ]
    return api_ok({
        "total": int(total or 0),
        "page": page,
        "page_size": page_size,
        "items": data_items,
    })
