
import json
from typing import Optional
from datetime import timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_db, get_current_admin
from models.admin import Admin
from models.coin_info import CoinInfo
from schemas.response import SuccessResponse, ErrorCode
from schemas.admin_coin_info import (
    AdminCoinInfoItem,
    AdminCoinInfoListResponse,
    AdminCoinInfoCreate,
    AdminCoinInfoUpdate,
)

from utils.timezone import to_beijing_time

router = APIRouter(prefix="/admin/coin-info", tags=["管理员-币种管理"])

@router.get(
    "",
    response_model=SuccessResponse[AdminCoinInfoListResponse],
    status_code=status.HTTP_200_OK,
    summary="获取币种列表",
)
async def list_coin_info(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    name: Optional[str] = Query(None, description="币种名称过滤"),
    platform_type: Optional[int] = Query(None, description="平台类型过滤"),
    session: AsyncSession = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    # Base query: only show non-deleted items
    query = select(CoinInfo).where(
        (CoinInfo.delete_status == 0) | (CoinInfo.delete_status == None)
    )
    
    # Apply filters
    if name:
        query = query.where(CoinInfo.name.ilike(f"%{name}%"))
    if platform_type is not None:
        query = query.where(CoinInfo.platform_type == platform_type)
    
    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total = await session.scalar(count_query)
    
    # Pagination
    query = query.order_by(CoinInfo.sort.asc(), CoinInfo.id.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    
    result = await session.execute(query)
    items = result.scalars().all()
    
    data_items = []
    for item in items:
        data_items.append(AdminCoinInfoItem(
            id=item.id,
            platform_type=item.platform_type,
            name=item.name,
            symbol=item.symbol,
            icon_url=item.icon_url,
            sort=item.sort,
            ranking=item.ranking,
            created_at=int(to_beijing_time(item.created_at).timestamp() * 1000) if item.created_at else 0,
            updated_at=int(to_beijing_time(item.updated_at).timestamp() * 1000) if item.updated_at else 0,
        ))

    return SuccessResponse(
        data=AdminCoinInfoListResponse(
            total=total or 0,
            page=page,
            page_size=page_size,
            items=data_items
        )
    )

@router.post(
    "",
    response_model=SuccessResponse[AdminCoinInfoItem],
    status_code=status.HTTP_201_CREATED,
    summary="创建币种",
)
async def create_coin_info(
    coin_in: AdminCoinInfoCreate,
    session: AsyncSession = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    coin = CoinInfo(
        platform_type=coin_in.platform_type,
        name=coin_in.name,
        symbol=coin_in.symbol,
        icon_url=coin_in.icon_url,
        sort=coin_in.sort,
        ranking=coin_in.ranking,
        delete_status=0
    )
    session.add(coin)
    await session.commit()
    await session.refresh(coin)
    
    return SuccessResponse(data=AdminCoinInfoItem(
        id=coin.id,
        platform_type=coin.platform_type,
        name=coin.name,
        symbol=coin.symbol,
        icon_url=coin.icon_url,
        sort=coin.sort,
        ranking=coin.ranking,
        created_at=int(to_beijing_time(coin.created_at).timestamp() * 1000) if coin.created_at else 0,
        updated_at=int(to_beijing_time(coin.updated_at).timestamp() * 1000) if coin.updated_at else 0,
    ))

@router.put(
    "/{id}",
    response_model=SuccessResponse[AdminCoinInfoItem],
    status_code=status.HTTP_200_OK,
    summary="更新币种",
)
async def update_coin_info(
    id: int,
    coin_in: AdminCoinInfoUpdate,
    session: AsyncSession = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    coin = await session.get(CoinInfo, id)
    if not coin or coin.delete_status == 1:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": ErrorCode.NOT_FOUND,
                "message": "币种不存在",
            }
        )
    
    update_data = coin_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(coin, field, value)
    
    await session.commit()
    await session.refresh(coin)
    
    return SuccessResponse(data=AdminCoinInfoItem(
        id=coin.id,
        platform_type=coin.platform_type,
        name=coin.name,
        symbol=coin.symbol,
        icon_url=coin.icon_url,
        sort=coin.sort,
        ranking=coin.ranking,
        created_at=int(to_beijing_time(coin.created_at).timestamp() * 1000) if coin.created_at else 0,
        updated_at=int(to_beijing_time(coin.updated_at).timestamp() * 1000) if coin.updated_at else 0,
    ))

@router.delete(
    "/{id}",
    response_model=SuccessResponse[None],
    status_code=status.HTTP_200_OK,
    summary="删除币种",
)
async def delete_coin_info(
    id: int,
    session: AsyncSession = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    coin = await session.get(CoinInfo, id)
    if not coin or coin.delete_status == 1:
         raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": ErrorCode.NOT_FOUND,
                "message": "币种不存在",
            }
        )
    
    coin.delete_status = 1
    await session.commit()
    
    return SuccessResponse(data=None)
