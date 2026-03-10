"""
管理员认证相关的 API 端点

提供管理员登录、Token 刷新和获取当前管理员信息的接口
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from jose import JWTError
from datetime import timezone, timedelta

from api.deps import get_db, get_current_admin
from schemas.admin import AdminLoginRequest, AdminLoginResponse, AdminInfo, AdminTokenRefreshResponse, ChangePasswordRequest
from schemas.response import SuccessResponse, ErrorResponse, ErrorCode
from services.admin_auth_service import admin_auth_service
from models.admin import Admin
from config import settings


from utils.timezone import to_beijing_time

router = APIRouter(prefix="/admin/auth", tags=["管理员认证"])


@router.post(
    "/login",
    response_model=SuccessResponse[AdminLoginResponse],
    status_code=status.HTTP_200_OK,
    summary="管理员登录",
    description="通过用户名和密码进行管理员登录"
)
async def admin_login(
    request: AdminLoginRequest,
    session: AsyncSession = Depends(get_db)
):
    """
    管理员登录端点
    
    验证用户名和密码，如果有效则返回 JWT Token
    """
    try:
        # 执行登录（用户名+密码）
        admin = await admin_auth_service.authenticate_by_username(
            username=request.username,
            password=request.password,
            session=session
        )
        
        if not admin:
            raise ValueError("用户名或密码错误")
        
        # 创建 Token
        access_token = admin_auth_service._create_admin_token(
            admin_id=admin.id,
            username=admin.username
        )
        
        # 构造响应
        expires_in = settings.JWT_ACCESS_TOKEN_EXPIRE_HOURS * 3600  # 转换为秒
        
        login_response = AdminLoginResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=expires_in,
            admin=AdminInfo(
                id=admin.id,
                username=admin.username,
                is_active=admin.is_active,
                created_at=int(to_beijing_time(admin.created_at).timestamp() * 1000) if admin.created_at else 0,
                updated_at=int(to_beijing_time(admin.updated_at).timestamp() * 1000) if admin.updated_at else 0,
            )
        )
        
        return SuccessResponse(data=login_response)
        
    except ValueError as e:
        error_message = str(e)
        error_code = ErrorCode.INVALID_TOKEN
        
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": error_code,
                "message": error_message,
                "data": ""
            }
        )


@router.get(
    "/me",
    response_model=SuccessResponse[AdminInfo],
    status_code=status.HTTP_200_OK,
    summary="获取当前管理员信息",
    description="获取当前认证管理员的详细信息"
)
async def get_current_admin_info(
    current_admin: Admin = Depends(get_current_admin)
):
    """
    获取当前管理员信息端点
    """
    admin_info = AdminInfo(
        id=current_admin.id,
        username=current_admin.username,
        is_active=current_admin.is_active,
        created_at=int(to_beijing_time(current_admin.created_at).timestamp() * 1000) if current_admin.created_at else 0,
        updated_at=int(to_beijing_time(current_admin.updated_at).timestamp() * 1000) if current_admin.updated_at else 0,
    )
    return SuccessResponse(data=admin_info)

@router.post(
    "/change-password",
    response_model=SuccessResponse[str],
    status_code=status.HTTP_200_OK,
    summary="修改管理员密码",
    description="需要提供当前密码和新密码"
)
async def change_password(
    request: ChangePasswordRequest,
    current_admin: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_db),
):
    """
    修改密码端点
    """
    try:
        await admin_auth_service.change_password(
            admin=current_admin,
            current_password=request.current_password,
            new_password=request.new_password,
            session=session
        )
        return SuccessResponse(data="")
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": ErrorCode.VALIDATION_ERROR,
                "message": str(e),
                "data": ""
            }
        )

@router.post(
    "/refresh",
    response_model=SuccessResponse[AdminTokenRefreshResponse],
    status_code=status.HTTP_200_OK,
    summary="刷新管理员 Token",
    description="使用当前 Token 刷新获取新的管理员 Token"
)
async def refresh_admin_token(
    current_admin: Admin = Depends(get_current_admin)
):
    """
    刷新管理员 Token 端点
    """
    try:
        # 创建新 Token
        new_token = admin_auth_service._create_admin_token(
            admin_id=current_admin.id,
            username=current_admin.username
        )
        
        expires_in = settings.JWT_ACCESS_TOKEN_EXPIRE_HOURS * 3600  # 转换为秒
        
        token_response = AdminTokenRefreshResponse(
            access_token=new_token,
            token_type="bearer",
            expires_in=expires_in
        )
        
        return SuccessResponse(data=token_response)
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": ErrorCode.INTERNAL_ERROR,
                "message": "Token 刷新失败",
                "data": ""
            }
        )
