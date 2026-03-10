from typing import Any
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_db, get_current_admin
from models.admin import Admin
from models.strategy_config import StrategyConfig
from schemas.response import SuccessResponse, ErrorCode
from schemas.strategy_config import StrategyConfigResponse, StrategyConfigUpdate

router = APIRouter(prefix="/admin/strategy-config", tags=["管理员-策略配置"])


@router.get(
    "",
    response_model=SuccessResponse[StrategyConfigResponse],
    status_code=status.HTTP_200_OK,
    summary="获取策略配置",
)
async def get_strategy_config(
    session: AsyncSession = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> Any:
    """
    获取策略配置（单条记录）
    """
    try:
        result = await session.execute(select(StrategyConfig).limit(1))
        config = result.scalar_one_or_none()
        
        if not config:
            # 如果没有配置，创建一个默认的
            config = StrategyConfig()
            session.add(config)
            await session.commit()
            await session.refresh(config)
            
        return SuccessResponse(data=config)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": ErrorCode.INTERNAL_ERROR,
                "message": "获取策略配置失败",
                "data": str(e),
            },
        )


@router.put(
    "",
    response_model=SuccessResponse[StrategyConfigResponse],
    status_code=status.HTTP_200_OK,
    summary="更新策略配置",
)
async def update_strategy_config(
    config_in: StrategyConfigUpdate,
    session: AsyncSession = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> Any:
    """
    更新策略配置
    """
    try:
        result = await session.execute(select(StrategyConfig).limit(1))
        config = result.scalar_one_or_none()
        
        if not config:
            config = StrategyConfig()
            session.add(config)
        
        update_data = config_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(config, field, value)
            
        await session.commit()
        await session.refresh(config)
        
        return SuccessResponse(data=config)
    except Exception as e:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": ErrorCode.INTERNAL_ERROR,
                "message": "更新策略配置失败",
                "data": str(e),
            },
        )
