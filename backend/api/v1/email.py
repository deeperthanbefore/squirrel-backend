import json
import secrets
import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import logging

from api.deps import get_db, get_current_user, get_redis_client
from schemas.email import ForgotCodeRequest, RegisterCodeRequest
from models.user import User
from redis_client import RedisClient

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/email", tags=["邮箱验证码"])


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


async def send_email_code(email: str, code: str):
    """
    发送邮件验证码 (调用 SendCloud API)
    """
    url = "https://api2.sendcloud.net/api/mail/send"
    html_content = f"""<html>
<body style='font-family: Arial, sans-serif;'>
<h2>尊敬的用户，您好！</h2>
<p style='font-size: 15px;'>您的验证码是：<strong>{code}</strong>。10分钟内有效，请尽快验证。请勿泄露您的验证码。</p>
<p style='color: #007bff;'>欢迎您关注松鼠AI量化：</p>
<ul>
<li>松鼠AI量化，带领我们穿越熊市!</li>
<li>实现稳定、持续、长久收益!</li>
</ul>
<br>
<p>此致<br><strong style='font-size: 15px;'>松鼠AI量化团队</strong></p>
</body>
</html>"""
    
    data = {
        "apiUser": "squirrel_app",
        "apiKey": "8b939c75ad4dfc7a3b8e169ab51098e9",
        "to": email,
        "from": "squirrel@email.squirrel-ai.info",
        "fromName": "松鼠AI量化",
        "subject": "验证码",
        "html": html_content,
        "respEmailId": "true"
    }

    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(url, data=data)
            if response.status_code == 200:
                resp_json = response.json()
                if resp_json.get("result"):
                    logger.info(f"邮件发送成功: {email}")
                    return True
                else:
                    logger.error(f"邮件发送失败: {resp_json.get('message')}")
                    return False
            else:
                logger.error(f"邮件请求失败: {response.status_code} - {response.text}")
                return False
        except Exception as e:
            logger.error(f"邮件发送异常: {e}")
            return False


@router.post(
    "/forgot-code",
    status_code=status.HTTP_200_OK,
    summary="获取忘记密码验证码",
    description="用户输入注册邮箱，系统生成验证码并存入缓存"
)
async def get_forgot_password_code(
    req: ForgotCodeRequest,
    session: AsyncSession = Depends(get_db),
    redis_client: RedisClient = Depends(get_redis_client),
):
    result = await session.execute(select(User.id).where(User.email == req.email.lower()))
    exists = result.scalar_one_or_none()
    if not exists:
        api_err(404, "邮箱未注册", status.HTTP_404_NOT_FOUND)

    code = "".join(secrets.choice("0123456789") for _ in range(6))
    key = f"verify_code:{req.email.lower()}"
    ok = await redis_client.set(key, code, expire=600)
    if not ok:
        api_err(500, "验证码服务不可用", status.HTTP_500_INTERNAL_SERVER_ERROR)

    # 发送邮件
    send_result = await send_email_code(req.email.lower(), code)
    if not send_result:
        api_err(500, "邮件发送失败，请稍后重试", status.HTTP_500_INTERNAL_SERVER_ERROR)

    return api_ok({"status": "ok", "code": code})


@router.post(
    "/register-code",
    status_code=status.HTTP_200_OK,
    summary="获取注册验证码",
    description="用户输入邮箱，系统检测未注册后生成验证码并存入缓存"
)
async def get_register_code(
    req: RegisterCodeRequest,
    session: AsyncSession = Depends(get_db),
    redis_client: RedisClient = Depends(get_redis_client),
):
    # 检查邮箱是否已注册
    result = await session.execute(select(User.id).where(User.email == req.email.lower()))
    exists = result.scalar_one_or_none()
    if exists:
        api_err(400, "该邮箱已注册，请直接登录", status.HTTP_400_BAD_REQUEST)

    code = "".join(secrets.choice("0123456789") for _ in range(6))
    key = f"register_code:{req.email.lower()}"
    ok = await redis_client.set(key, code, expire=600)
    if not ok:
        api_err(500, "验证码服务不可用", status.HTTP_500_INTERNAL_SERVER_ERROR)

    # 发送邮件
    send_result = await send_email_code(req.email.lower(), code)
    if not send_result:
        api_err(500, "邮件发送失败，请稍后重试", status.HTTP_500_INTERNAL_SERVER_ERROR)

    return api_ok({"status": "ok", "code": code})


@router.post(
    "/withdraw-code",
    status_code=status.HTTP_200_OK,
    summary="获取提现申请验证码",
    description="会员登录后获取提现验证码，系统生成并存入缓存"
)
async def get_withdraw_code(
    current_user: User = Depends(get_current_user),
    redis_client: RedisClient = Depends(get_redis_client),
):
    if not current_user.email:
        api_err(400, "当前会员未绑定邮箱", status.HTTP_400_BAD_REQUEST)

    code = "".join(secrets.choice("0123456789") for _ in range(6))
    key = f"withdraw_code:{current_user.email.lower()}"
    ok = await redis_client.set(key, code, expire=600)
    if not ok:
        api_err(500, "验证码服务不可用", status.HTTP_500_INTERNAL_SERVER_ERROR)

    # 发送邮件
    send_result = await send_email_code(current_user.email.lower(), code)
    if not send_result:
        api_err(500, "邮件发送失败，请稍后重试", status.HTTP_500_INTERNAL_SERVER_ERROR)

    return api_ok({"status": "ok"})
