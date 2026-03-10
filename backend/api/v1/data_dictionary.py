import json
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from api.deps import get_db
from models.data_dictionary import DataDictionary

router = APIRouter(prefix="/data-dictionary", tags=["数据字典"])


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
    summary="获取数据字典列表",
    description="查询数据字典列表（无需登录）",
)
async def list_data_dictionary(
    session: AsyncSession = Depends(get_db),
):
    result = await session.execute(
        select(DataDictionary)
        .where(DataDictionary.show_status == 1)
        .order_by(DataDictionary.id.desc())
    )
    items = result.scalars().all()
    data_items = [
        {
            "name": item.name,
            "value": item.value,
            "comment": item.comment,
        }
        for item in items
    ]
    return api_ok(data_items)

