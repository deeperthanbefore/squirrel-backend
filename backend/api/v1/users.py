"""
用户相关的 API 端点

提供用户邀请链接生成和邀请列表查询的接口
"""
import logging
import json
from fastapi import APIRouter, Depends, HTTPException, status, Query
import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from api.deps import get_db, get_current_user, get_redis_client
from schemas.user import ReferralLinkResponse, ReferralListResponse, ReferralUser, RechargeAddressResponse
from services.user_service import UserService
from services.balance_service import BalanceService
from services.data_dictionary_service import DataDictionaryService
from models.user import User
from redis_client import RedisClient
from config import settings
from services.data_dictionary_service import DataDictionaryService
from utils.aes_encryption import encrypt
from sqlalchemy import func
from schemas.user import EmailLoginRequest, RegisterRequest, ForgotPasswordRequest, BindExchangeApiRequest, UpdateRebateRatioRequest
from schemas.user import LoginResponse, TokenResponse, UserInfo, ExchangeApiResponse
from services.user_service import UserService
from models.user_exchange_api import UserExchangeApi
from models.user_strategy import UserStrategy

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/users", tags=["用户"])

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
    raise HTTPException(status_code=status_code_override or code, detail={"code": code, "message": message, "data": ""})

@router.post(
    "/login",
    status_code=status.HTTP_200_OK,
    summary="邮箱密码登录",
    description="通过邮箱和密码进行登录"
)
async def login(request: EmailLoginRequest, session: AsyncSession = Depends(get_db)):
    try:
        user_service = UserService()
        user = await user_service.authenticate_by_email(request.email, request.password, session)
        if not user:
            api_err(401, "邮箱或密码错误", status.HTTP_401_UNAUTHORIZED)
        access_token = user_service.create_access_token(user)
        expires_in = settings.JWT_ACCESS_TOKEN_EXPIRE_HOURS * 3600
        login_response = LoginResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=expires_in,
            user=UserInfo.model_validate(user)
        )
        return api_ok(login_response)
    except Exception as e:
        api_err(500, "登录失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

@router.post(
    "/register",
    status_code=status.HTTP_200_OK,
    summary="用户注册",
    description="用户通过邮箱、密码、昵称、邀请码和验证码进行注册"
)
async def register(
    request: RegisterRequest, 
    session: AsyncSession = Depends(get_db),
    redis_client: RedisClient = Depends(get_redis_client)
):
    try:
        # 验证邮箱验证码
        key = f"register_code:{request.email.lower()}"
        cached_code = await redis_client.get(key)
        if not cached_code:
             api_err(400, "验证码已过期或无效", status.HTTP_400_BAD_REQUEST)
        if cached_code != request.code:
             api_err(400, "验证码错误", status.HTTP_400_BAD_REQUEST)
        
        # 验证成功后删除验证码
        await redis_client.delete(key)

        user_service = UserService()
        balance_service = BalanceService()
        try:
            user = await user_service.create_user_with_email(request, session)
            await balance_service.get_or_create_balance(user.id, session)
        except ValueError as ve:
            if str(ve) == "EMAIL_EXISTS":
                api_err(400, "邮箱已注册", status.HTTP_400_BAD_REQUEST)
            if str(ve) == "REFERRER_NOT_FOUND":
                api_err(400, "无效的邀请码", status.HTTP_400_BAD_REQUEST)
            raise
        token = user_service.create_access_token(user)
        expires_in = settings.JWT_ACCESS_TOKEN_EXPIRE_HOURS * 3600
        return api_ok(LoginResponse(
            access_token=token,
            token_type="bearer",
            expires_in=expires_in,
            user=UserInfo.model_validate(user)
        ))
    except HTTPException:
        raise
    except Exception as e:
        api_err(500, "注册失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

@router.post(
    "/forgot-password",
    status_code=status.HTTP_200_OK,
    summary="忘记密码",
    description="用户输入邮箱、验证码和新密码重置密码"
)
async def forgot_password(request: ForgotPasswordRequest, session: AsyncSession = Depends(get_db), redis_client: RedisClient = Depends(get_redis_client)):
    try:
        user_service = UserService()
        try:
            await user_service.reset_password_with_code(
                email=request.email,
                code=request.code,
                new_password=request.new_password,
                session=session,
                redis_client=redis_client,
            )
        except ValueError as ve:
            msg = str(ve)
            if msg == "USER_NOT_FOUND":
                api_err(404, "用户不存在", status.HTTP_404_NOT_FOUND)
            if msg == "INVALID_CODE":
                api_err(400, "验证码无效", status.HTTP_400_BAD_REQUEST)
            raise
        except RuntimeError:
            api_err(500, "验证码服务不可用", status.HTTP_500_INTERNAL_SERVER_ERROR)
        return api_ok({"status": "ok"})
    except HTTPException:
        raise
    except Exception as e:
        api_err(500, "重置密码失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

@router.post(
    "/exchange-api/bind",
    status_code=status.HTTP_200_OK,
    summary="绑定或更新交易所API",
    description="根据 user_id 和 type 绑定或更新交易所 API 信息"
)
async def bind_exchange_api(
    request: BindExchangeApiRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    try:
        result_api = await session.execute(
            select(UserExchangeApi).where(
                UserExchangeApi.user_id == current_user.id,
                UserExchangeApi.type == int(request.type),
            )
        )
        existing = result_api.scalar_one_or_none()
        if existing:
            count_result = await session.execute(
                select(func.count(UserStrategy.id)).where(
                    UserStrategy.user_id == current_user.id,
                    UserStrategy.platform_type == int(request.type),
                    UserStrategy.delete_status == 0,
                    UserStrategy.strategy_status.in_([0, 1]),
                )
            )
            if (count_result.scalar_one() or 0) > 0:
                api_err(400, "存在暂停中或已启用的策略，不能修改绑定信息", status.HTTP_400_BAD_REQUEST)
        exchange_map = {
            0: "okx",
            1: "htx",
            2: "gate",
            3: "binance",
        }
        exchange_name = exchange_map.get(int(request.type), "okx")
        data_dictionary_service = DataDictionaryService()
        sandbox_value = await data_dictionary_service.get_data_dictionary_value(
            session=session,
            name="STRATEGY_SANDBOX",
            default="false",
        )
        is_sandbox = str(sandbox_value).lower() == "true"
        base_url = settings.AI_STRATEGY_URL
        if not base_url.endswith('/'):
            base_url += '/'
        url = f"{base_url}account/info"
        payload = {
            "exchange": exchange_name,
            "api_key": request.api_key,
            "api_secret": request.secret_key,
            "passphrase": request.password or "",
            "sandbox": is_sandbox,
        }
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(url, json=payload, timeout=10.0)
            except httpx.RequestError as exc:
                logger.error(f"请求账户信息失败: {exc}")
                api_err(500, "连接策略服务失败", status.HTTP_500_INTERNAL_SERVER_ERROR)
            if response.status_code == 401:
                api_err(500, "API认证失败", status.HTTP_500_INTERNAL_SERVER_ERROR)
            if response.status_code == 400:
                api_err(500, "交易所错误或无法获取账户信息", status.HTTP_500_INTERNAL_SERVER_ERROR)
            if response.status_code != 200:
                logger.error(f"账户信息接口返回错误状态码: {response.status_code}, {response.text}")
                api_err(500, "策略服务返回错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
            try:
                resp_data = response.json()
            except json.JSONDecodeError:
                logger.error(f"解析账户信息响应失败: {response.text}")
                api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
            if not resp_data.get("success"):
                detail = resp_data.get("detail") or "获取账户信息失败"
                api_err(400, f"API信息填写错误 {detail}", status.HTTP_400_BAD_REQUEST)
            account_info = resp_data.get("account_info") or {}
            uid_val = account_info.get("uid")
            if not uid_val:
                api_err(400, "未获取到交易所用户信息", status.HTTP_400_BAD_REQUEST)

        if existing and existing.exchange_uid and str(existing.exchange_uid) != str(uid_val):
            api_err(400, "交易所信息不一致，不能修改", status.HTTP_400_BAD_REQUEST)
        
        balance_url = f"{base_url}account/balance"
        async with httpx.AsyncClient() as client:
            try:
                bal_resp = await client.post(balance_url, json=payload, timeout=10.0)
            except httpx.RequestError as exc:
                logger.error(f"请求账户余额失败: {exc}")
                api_err(500, "连接策略服务失败", status.HTTP_500_INTERNAL_SERVER_ERROR)
            if bal_resp.status_code != 200:
                logger.error(f"账户余额接口返回错误状态码: {bal_resp.status_code}, {bal_resp.text}")
                api_err(500, "策略服务返回错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
            try:
                bal_data = bal_resp.json()
            except json.JSONDecodeError:
                logger.error(f"解析账户余额响应失败: {bal_resp.text}")
                api_err(500, "策略服务响应格式错误", status.HTTP_500_INTERNAL_SERVER_ERROR)
            if not bal_data.get("success"):
                msg = bal_data.get("detail") or "获取账户余额失败"
                api_err(400, msg, status.HTTP_400_BAD_REQUEST)
            usdt_info = (bal_data.get("data") or {}).get("USDT")
            if not usdt_info:
                api_err(400, "未获取到USDT余额", status.HTTP_400_BAD_REQUEST)
            total_balance = usdt_info.get("total", 0) or 0
            try:
                if float(total_balance) <= 0:
                    api_err(400, "交易所余额需大于0", status.HTTP_400_BAD_REQUEST)
            except Exception:
                api_err(400, "交易所余额需大于0", status.HTTP_400_BAD_REQUEST)
        service = UserService()
        logger.info(f"开始绑定交易所API: user_id={current_user.id}, type={int(request.type)}")
        record = await service.bind_exchange_api(
            user_id=current_user.id,
            req=request,
            session=session,
        )
        record.exchange_uid = str(uid_val)
        await session.flush()
        await session.refresh(record)
        logger.info(f"绑定交易所API成功: user_id={current_user.id}, type={int(request.type)}")
        return api_ok({"status": "ok"})
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"绑定交易所API失败: user_id={current_user.id}, type={int(request.type)}, error={str(e)}")
        api_err(500, "绑定失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

@router.post(
    "/refresh",
    status_code=status.HTTP_200_OK,
    summary="刷新 Token",
    description="使用当前 Token 刷新获取新的 Token"
)
async def refresh_token(current_user: User = Depends(get_current_user)):
    user_service = UserService()
    try:
        new_token = user_service.create_access_token(current_user)
        expires_in = settings.JWT_ACCESS_TOKEN_EXPIRE_HOURS * 3600
        token_response = TokenResponse(
            access_token=new_token,
            token_type="bearer",
            expires_in=expires_in
        )
        return api_ok(token_response)
    except Exception as e:
        api_err(500, "Token 刷新失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

@router.get(
    "/me",
    status_code=status.HTTP_200_OK,
    summary="获取当前用户信息",
    description="获取当前认证用户的详细信息"
)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    user_info = UserInfo.model_validate(current_user)
    return api_ok(user_info)

@router.get(
    "/referral-link",
    status_code=status.HTTP_200_OK,
    summary="生成邀请链接",
    description="为当前认证用户生成专属邀请链接"
)
async def get_referral_link(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db)
):
    """
    生成邀请链接端点
    
    为当前认证用户生成包含其邀请码的邀请链接
    
    Args:
        current_user: 当前认证用户（从依赖注入获取）
    
    Returns:
        SuccessResponse[ReferralLinkResponse]: 包含邀请链接的成功响应
    
    Raises:
        HTTPException:
            - 401: Token 无效或用户不存在
    """

    data_dictionary_service = DataDictionaryService()

    app_download_url = await data_dictionary_service.get_data_dictionary_value(
            session=session,
            name="APP_DOWNLOAD_URL",
            default="http://localhost:3000",
        )

    # 返回用户 ID 和邀请码，前端自行生成完整链接
    response_data = ReferralLinkResponse(
        user_id=current_user.id,
        referral_code=current_user.referrer_code,
        invite_link=f"{app_download_url}"
    )
    
    return api_ok(response_data)


@router.get(
    "/referrals",
    status_code=status.HTTP_200_OK,
    summary="获取邀请列表",
    description="获取当前用户邀请的所有用户列表，支持分页"
)
async def get_referrals(
    page: int = Query(default=1, ge=1, description="页码（从1开始）"),
    page_size: int = Query(default=20, ge=1, le=100, description="每页数量（1-100）"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db)
):
    """
    获取邀请列表端点
    
    返回当前用户邀请的所有用户列表，支持分页查询
    
    Args:
        page: 页码（从 1 开始）
        page_size: 每页数量（1-100）
        current_user: 当前认证用户（从依赖注入获取）
        session: 数据库会话
    
    Returns:
        SuccessResponse[ReferralListResponse]: 包含邀请列表和分页信息的成功响应
    
    Raises:
        HTTPException:
            - 401: Token 无效或用户不存在
            - 500: 服务器内部错误
    """
    user_service = UserService()
    
    try:
        # 获取邀请列表
        referrals, total = await user_service.get_referrals(
            user_id=current_user.id,
            page=page,
            page_size=page_size,
            session=session
        )
        
        # 转换为响应模型
        referral_users = [
            ReferralUser.model_validate(user) for user in referrals
        ]
        
        response_data = ReferralListResponse(
            total=total,
            page=page,
            page_size=page_size,
            items=referral_users
        )
        
        return api_ok(response_data)
        
    except Exception as e:
        api_err(500, "获取邀请列表失败", status.HTTP_500_INTERNAL_SERVER_ERROR)

@router.get(
    "/recharge/address",
    status_code=status.HTTP_200_OK,
    summary="获取充值地址",
    description="用户查询充值地址"
)
async def recharge_address(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db)
):
    """
    获取充值地址接口
    
    业务规则：
    - 返回用户的充值地址
    
    错误处理：
    - 其他错误返回 500
    """

    data_dictionary_service = DataDictionaryService()

    try:
        await session.refresh(current_user)
        if current_user.wallet_address:
            recharge_address = current_user.wallet_address
        else:
            password = await data_dictionary_service.get_data_dictionary_string(
                session=session,
                name="INTERFACE_PASSWORD",
            )

            recharge_address = await get_recharge_address(current_user.id, encrypt(password))
            
            if recharge_address:
                current_user.wallet_address = recharge_address
                session.add(current_user)
                await session.commit()
                await session.refresh(current_user)

        return api_ok(
            RechargeAddressResponse(
                recharge_address=recharge_address
            )
        )
    except HTTPException:
        raise
    except Exception as e:
        api_err(500, "获取充值地址失败", status.HTTP_500_INTERNAL_SERVER_ERROR)


async def get_recharge_address(user_id: int, password: str) -> str:
    url = getattr(settings, "CHAIN_SERVICE_URL", "")
    timeout = 5.0
    try:
        if url:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    url + "/getUserAddress",
                    json={
                        "userId": user_id,
                        "password": password,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                addr = data.get("data")
                if not addr or not isinstance(addr, str):
                    raise ValueError("第三方返回数据无效")
                return addr
        pseudo_addr = "0xbef9e61e0370dff0761ca3a87d510670f07fcb2b"
        return pseudo_addr
    except Exception as exc:
        logger.error(f"获取充值地址失败: {exc}")
        raise RuntimeError(f"获取充值地址失败: {exc}") from exc


@router.post(
    "/rebate-ratio",
    status_code=status.HTTP_200_OK,
    summary="修改下级返佣比例",
    description="修改下级会员的返佣比例，只能修改自己邀请的会员，且比例不能超过自己的返佣比例"
)
async def update_rebate_ratio(
    request: UpdateRebateRatioRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db)
):
    """
    修改下级返佣比例接口
    """
    try:
        # 1. 验证下级用户是否存在且是自己邀请的
        sub_user = await session.get(User, request.user_id)
        if not sub_user:
            api_err(404, "用户不存在", status.HTTP_404_NOT_FOUND)
            
        if sub_user.referrer_id != current_user.id:
            api_err(403, "只能修改自己直接邀请的下级用户", status.HTTP_403_FORBIDDEN)
            
        # 2. 验证比例是否合法（不能超过上级）
        if request.rebate_ratio > current_user.rebate_ratio:
            api_err(400, f"返佣比例不能超过您的比例 ({current_user.rebate_ratio}%)", status.HTTP_400_BAD_REQUEST)
            
        # 3. 验证下级用户返佣比例类型（1->系统 不允许修改）
        if sub_user.rebate_ratio_type == 1:
            api_err(403, "该用户返佣比例由系统设定，无法修改", status.HTTP_403_FORBIDDEN)
            
        # 4. 更新比例
        sub_user.rebate_ratio = request.rebate_ratio
        await session.commit()
        await session.refresh(sub_user)
        
        return api_ok(None, "返佣比例更新成功")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"修改返佣比例失败: {str(e)}")
        api_err(500, "修改返佣比例失败", status.HTTP_500_INTERNAL_SERVER_ERROR)


@router.get(
    "/exchange-api",
    summary="获取交易所API绑定信息",
    description="获取指定类型的交易所API绑定信息"
)
async def get_exchange_api(
    type: int = Query(..., description="交易所类型: 0->欧易; 1->火币; 2->Gate.io; 3->币安"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db)
):
    """
    获取交易所API绑定信息接口
    """
    try:
        stmt = select(UserExchangeApi).where(
            UserExchangeApi.user_id == current_user.id,
            UserExchangeApi.type == type
        )
        result = await session.execute(stmt)
        exchange_api = result.scalar_one_or_none()
        
        if not exchange_api:
            return api_ok(None)
            
        return api_ok(ExchangeApiResponse.model_validate(exchange_api))
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取交易所API信息失败: {str(e)}")
        api_err(500, "获取交易所API信息失败", status.HTTP_500_INTERNAL_SERVER_ERROR)


