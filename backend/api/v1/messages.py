import json
from typing import Optional

from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from api.deps import get_db
from models.message import Message

router = APIRouter(prefix="/messages", tags=["消息"])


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
async def list_messages(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    message_category_id: Optional[int] = Query(default=None),
    language: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_db),
):
    try:
        lang = language.strip().lower() if language else None
        if message_category_id is None:
            message_category_id = 1

        conditions = [Message.message_category_id == message_category_id]
        if message_category_id != 2:
            normalized_language = "zh"
            conditions.append(Message.language == normalized_language)

        total = await session.scalar(
            select(func.count(Message.id)).where(*conditions)
        )

        result = await session.execute(
            select(Message)
            .where(*conditions)
            .order_by(Message.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = result.scalars().all()

        data_items = [
            {   
                "id": item.id,
                "message_category_name": item.message_category_name,
                "title": item.title,
                "cover_url": item.cover_url,
                "content": item.content,
                "create_time": item.created_at.strftime("%Y-%m-%d %H:%M") if item.created_at else None,
            }
            for item in items
        ]

        return api_ok({
            "total": int(total or 0),
            "page": page,
            "page_size": page_size,
            "items": data_items,
        })
    except Exception as e:
        api_err(500, "获取消息列表失败", status.HTTP_500_INTERNAL_SERVER_ERROR)


@router.get(
    "/latest",
    status_code=status.HTTP_200_OK,
)
async def latest_message(
    language: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_db),
):
    try:
        lang = language.strip().lower() if language else None
        normalized_language = "zh-tw" if lang == "zh-tw" else "zh"
        conditions = [Message.message_category_id == 1, Message.language == normalized_language]

        result = await session.execute(
            select(Message)
            .where(*conditions)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(1)
        )
        item = result.scalars().first()

        if not item:
            return api_ok(None)

        data_item = {
            "message_category_name": item.message_category_name,
            "title": item.title,
            "cover_url": item.cover_url,
            "content": item.content,
            "create_time": item.created_at.strftime("%Y-%m-%d %H:%M") if item.created_at else None,
        }

        return api_ok(data_item)
    except Exception as e:
        api_err(500, "获取最新消息失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

