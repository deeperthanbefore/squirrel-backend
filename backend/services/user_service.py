"""
用户服务模块

提供用户相关的业务逻辑处理
"""
from typing import List, Optional, Tuple
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from passlib.context import CryptContext
from decimal import Decimal
from models.user import User
from models.user_exchange_api import UserExchangeApi
from models.user_statistics import UserStatistics
from models.team_path import TeamPath
from models.distribution_handle_queue import DistributionHandleQueue
from services.data_dictionary_service import DataDictionaryService
from utils.constants import Constants
from utils.jwt import create_jwt_token
from schemas.user import RegisterRequest, BindExchangeApiRequest
from models.user_reward import UserReward

class UserService:
    """用户服务类，处理用户相关的业务逻辑"""
    
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    
    async def get_user_by_id(
        self,
        user_id: int,
        session: AsyncSession
    ) -> Optional[User]:
        """
        根据用户 ID 查询用户
        
        Args:
            user_id: 用户 ID
            session: 数据库会话
        
        Returns:
            Optional[User]: 用户对象，如果不存在则返回 None
        """
        result = await session.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()
    
    async def get_user_by_wallet(
        self,
        wallet_address: str,
        session: AsyncSession
    ) -> Optional[User]:
        """
        根据钱包地址查询用户
        
        Args:
            wallet_address: 钱包地址（不区分大小写）
            session: 数据库会话
        
        Returns:
            Optional[User]: 用户对象，如果不存在则返回 None
        """
        # 将钱包地址转换为小写进行查询
        normalized_address = wallet_address.lower()
        result = await session.execute(
            select(User).where(
                func.lower(User.wallet_address) == normalized_address
            )
        )
        return result.scalar_one_or_none()
    

    async def get_user_by_referrer_code(
        self,
        referrer_code: str,
        session: AsyncSession
    ) -> Optional[User]:
        """
        根据邀请码查询用户
        
        Args:
            referrer_code: 邀请码
            session: 数据库会话
        
        Returns:
            Optional[User]: 用户对象，如果不存在则返回 None
        """
        result = await session.execute(
            select(User).where(User.referrer_code == referrer_code)
        )
        return result.scalar_one_or_none()


    async def create_user(
        self,
        wallet_address: str,
        referrer_code: Optional[str],
        session: AsyncSession
    ) -> User:
        """
        创建新用户
        
        Args:
            wallet_address: 钱包地址
            referrer_code: 邀请码（可选）
            session: 数据库会话
        
        Returns:
            User: 创建的用户对象
        
        Note:
            - 如果提供了 referrer_code，会验证邀请人是否存在
            - 如果邀请人不存在或 referrer_code 无效，将设置为 None
            - 确保 referrer_code 不能指向用户自己（虽然新用户还没有 ID）
        """
        # 验证邀请人是否存在
        validated_referrer_id = None
        if referrer_code is not None:
            referrer = await self.get_user_by_referrer_code(referrer_code, session)
            if referrer is not None:
                validated_referrer_id = referrer.id
        
        # 生成邀请码
        new_user_referrer_code = await self.generate_referrer_code(session)

        # Get default rebate ratio from data dictionary
        dd_service = DataDictionaryService()
        rebate_ratio = await dd_service.get_data_dictionary_value(session, "USER_INVITE_REWARD_RATIO", Decimal("0.0"))

        # 创建新用户，钱包地址转换为小写
        new_user = User(
            wallet_address=wallet_address.lower(),
            user_level=0,  # 默认等级为 0（新用户不参与分成）
            referrer_id=validated_referrer_id,
            referrer_code=new_user_referrer_code,
            rebate_ratio=rebate_ratio,
            rebate_ratio_type=0
        )
        
        session.add(new_user)
        await session.flush()  # 刷新以获取生成的 ID
        await session.refresh(new_user)  # 刷新对象以获取所有字段

        # 创建用户统计记录
        user_statistics = UserStatistics(
            user_id=new_user.id
        )
        session.add(user_statistics)# 

        if validated_referrer_id is not None:

                result = await session.execute(
                    select(TeamPath).where(TeamPath.user_id == validated_referrer_id)
                )
                inviter_team_path = result.scalar_one_or_none()

                if inviter_team_path is None:
                    all_parent_id = "/" + str(validated_referrer_id) + "/"
                else:
                    all_parent_id = "/"  + str(validated_referrer_id) +  inviter_team_path.all_parent_id

                # 创建teamPath表
                team_path = TeamPath(
                    user_id=new_user.id,
                    parent_id=validated_referrer_id,
                    all_parent_id=all_parent_id
                )
                session.add(team_path)

                # 创建分销处理队列表
                distribution_handle_queue = DistributionHandleQueue(
                    source_id=new_user.id,
                    type=Constants.HANDLE_TYPE["REGISTER"],
                    handle_status=Constants.HANDLE_STATUS["UNPROCESSED"]
                )
                session.add(distribution_handle_queue)    
        
        return new_user
    
    async def create_user_with_email(
        self,
        req: RegisterRequest,
        session: AsyncSession,
    ) -> User:
        exists = await session.execute(
            select(User.id).where(func.lower(User.email) == req.email.lower())
        )
        if exists.scalar_one_or_none():
            raise ValueError("EMAIL_EXISTS")
            
        # 验证邀请码是否存在
        ref = await session.execute(select(User).where(User.referrer_code == req.referrer_code))
        ref_user = ref.scalar_one_or_none()
        if not ref_user:
            raise ValueError("REFERRER_NOT_FOUND")
            
        validated_referrer_id = ref_user.id
        
        new_code = await self.generate_referrer_code(session)
        hashed = self.pwd_context.hash(req.password)
        
        # Get default rebate ratio from data dictionary
        dd_service = DataDictionaryService()
        rebate_ratio = await dd_service.get_data_dictionary_value(session, "USER_INVITE_REWARD_RATIO", Decimal("20"))

        user = User(
            email=req.email.lower(),
            password=hashed,
            nickname=req.nickname,
            user_level=0,
            user_level_type=0,
            referrer_id=validated_referrer_id,
            referrer_code=new_code,
            rebate_ratio=rebate_ratio,
            rebate_ratio_type=0,
            enable_status=1,
        )
        session.add(user)
        await session.flush()
        await session.refresh(user)

        # 创建用户奖励记录
        user_reward = UserReward(
            user_id=user.id,
            balance=Decimal("0"),
            frozen_balance=Decimal("0"),
        )
        session.add(user_reward)

        user_statistics = UserStatistics(user_id=user.id)
        session.add(user_statistics)
        if validated_referrer_id is not None:
            result = await session.execute(select(TeamPath).where(TeamPath.user_id == validated_referrer_id))
            inviter_team_path = result.scalar_one_or_none()
            if inviter_team_path is None:
                all_parent_id = "/" + str(validated_referrer_id) + "/"
            else:
                all_parent_id = "/" + str(validated_referrer_id) + inviter_team_path.all_parent_id
            team_path = TeamPath(
                user_id=user.id,
                parent_id=validated_referrer_id,
                all_parent_id=all_parent_id
            )
            session.add(team_path)
            distribution_handle_queue = DistributionHandleQueue(
                source_id=user.id,
                type=Constants.HANDLE_TYPE["REGISTER"],
                handle_status=Constants.HANDLE_STATUS["UNPROCESSED"]
            )
            session.add(distribution_handle_queue)
        return user
    
    async def authenticate_by_email(
        self,
        email: str,
        password: str,
        session: AsyncSession,
    ) -> Optional[User]:
        result = await session.execute(select(User).where(func.lower(User.email) == email.lower()))
        user = result.scalar_one_or_none()
        if not user or not user.password or not self.pwd_context.verify(password, user.password):
            return None
        return user
    
    async def reset_password_with_code(
        self,
        email: str,
        code: str,
        new_password: str,
        session: AsyncSession,
        redis_client,
    ) -> bool:
        result = await session.execute(select(User).where(func.lower(User.email) == email.lower()))
        user = result.scalar_one_or_none()
        if not user:
            raise ValueError("USER_NOT_FOUND")
        if not getattr(redis_client, "is_connected", False):
            raise RuntimeError("CODE_SERVICE_UNAVAILABLE")
        key = f"verify_code:{email.lower()}"
        cached = await redis_client.get(key)
        if not cached or cached != code:
            raise ValueError("INVALID_CODE")
        user.password = self.pwd_context.hash(new_password)
        await session.flush()
        await redis_client.delete(key)
        return True
    
    def create_access_token(self, user: User) -> str:
        return create_jwt_token(user_id=user.id, wallet_address=user.wallet_address or "")

    async def bind_exchange_api(
        self,
        user_id: int,
        req: BindExchangeApiRequest,
        session: AsyncSession,
    ) -> UserExchangeApi:
        result = await session.execute(
            select(UserExchangeApi).where(
                UserExchangeApi.user_id == user_id,
                UserExchangeApi.type == int(req.type),
            )
        )
        record = result.scalar_one_or_none()
        if record:
            record.api_key = req.api_key
            record.secret_key = req.secret_key
            record.password = req.password
            await session.flush()
            await session.refresh(record)
            return record
        new_record = UserExchangeApi(
            user_id=user_id,
            type=int(req.type),
            api_key=req.api_key,
            secret_key=req.secret_key,
            password=req.password,
        )
        session.add(new_record)
        await session.flush()
        await session.refresh(new_record)
        return new_record

    async def get_referrals(
        self,
        user_id: int,
        page: int,
        page_size: int,
        session: AsyncSession
    ) -> Tuple[List[User], int]:
        """
        获取用户的邀请列表（支持分页）
        
        Args:
            user_id: 用户 ID
            page: 页码（从 1 开始）
            page_size: 每页数量
            session: 数据库会话
        
        Returns:
            Tuple[List[User], int]: (用户列表, 总数)
        """
        # 计算偏移量
        offset = (page - 1) * page_size
        
        # 查询总数
        count_result = await session.execute(
            select(func.count(User.id)).where(User.referrer_id == user_id)
        )
        total = count_result.scalar_one()
        
        # 查询分页数据
        result = await session.execute(
            select(User)
            .where(User.referrer_id == user_id)
            .order_by(User.created_at.desc())  # 按创建时间倒序
            .limit(page_size)
            .offset(offset)
        )
        users = result.scalars().all()
        
        return list(users), total

    async def generate_referrer_code(
        self,
        session: AsyncSession,
    ) -> str:
        """
        生成唯一的 6 位邀请码（A-Z + 1-9），并确保数据库中不重复
        """
        import secrets

        model = "ABCDEFGHIJKLMNOPQRSTUVWXYZ123456789"
        chars = list(model)

        while True:
            code = "".join(secrets.choice(chars) for _ in range(6))
            result = await session.execute(select(User).where(User.referrer_code == code))
            exists = result.scalar_one_or_none()
            if exists is None:
                return code
