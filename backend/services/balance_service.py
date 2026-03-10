"""
余额服务模块

提供用户资产余额相关的业务逻辑处理
"""
import logging
from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from models.user_balance import UserBalance
from models.user_balance_log import UserBalanceLog
from models.user_reward import UserReward
from models.user_reward_log import UserRewardLog
from utils.constants import Constants

logger = logging.getLogger(__name__)


class BalanceService:
    """余额服务类，处理用户资产余额相关的业务逻辑"""
    
    def __init__(self):
        """
        初始化余额服务
        """
    
    async def get_or_create_balance(
        self,
        user_id: int,
        session: AsyncSession,
        for_update: bool = False
    ) -> UserBalance:
        """
        获取或创建余额记录
        
        如果余额记录不存在，则创建一个初始余额为 0 的记录
        
        Args:
            user_id: 用户 ID
            session: 数据库会话
            for_update: 是否使用行级锁（用于并发安全的余额操作）
        
        Returns:
            UserBalance: 余额记录对象
        """
        # 构建查询
        query = select(UserBalance).where(
            UserBalance.user_id == user_id
        )
        
        # 如果需要行级锁，添加 FOR UPDATE
        if for_update:
            query = query.with_for_update()
        
        result = await session.execute(query)
        balance = result.scalar_one_or_none()
        
        # 如果不存在则创建
        if balance is None:
            balance = UserBalance(
                user_id=user_id,
                balance=Decimal("0"),
                frozen_balance=Decimal("0")
            )
            session.add(balance)
            await session.flush()
            await session.refresh(balance)
        
        return balance
    
    async def update_balance(
        self,
        user_id: int,
        amount: Decimal,
        session: AsyncSession
    ) -> UserBalance:
        """
        更新用户余额
        
        将指定金额添加到用户余额中（可以是正数或负数）
        
        Args:
            user_id: 用户 ID
            amount: 变更金额（正数为增加，负数为减少）
            session: 数据库会话
        
        Returns:
            UserBalance: 更新后的余额记录
        
        Raises:
            ValueError: 如果余额不足或操作导致余额为负
        """
        # 获取或创建余额记录（使用行级锁防止并发问题）
        balance = await self.get_or_create_balance(
            user_id, session,
            for_update=True
        )
        
        # 计算新余额
        new_balance = balance.balance + amount
        
        # 检查余额是否为负
        if new_balance < 0:
            raise ValueError(
                f"余额不足：当前余额 {balance.balance}，"
                f"尝试变更 {amount}，结果为 {new_balance}"
            )
        
        # 检查冻结余额是否超过新余额
        if balance.frozen_balance > new_balance:
            raise ValueError(
                f"冻结余额 {balance.frozen_balance} 超过新余额 {new_balance}"
            )
        
        # 更新余额
        balance.balance = new_balance
        await session.flush()
        await session.refresh(balance)
        
        return balance
    
    async def freeze_balance(
        self,
        user_id: int,
        amount: Decimal,
        session: AsyncSession
    ) -> UserBalance:
        """
        冻结指定金额的余额
        
        Args:
            user_id: 用户 ID
            amount: 冻结金额（必须为正数）
            session: 数据库会话
        
        Returns:
            UserBalance: 更新后的余额记录
        
        Raises:
            ValueError: 如果金额为负数、可用余额不足或冻结后超过总余额
        """
        if amount <= 0:
            raise ValueError(f"冻结金额必须为正数，当前值：{amount}")
        
        # 获取余额记录（使用行级锁防止并发问题）
        balance = await self.get_or_create_balance(
            user_id, session,
            for_update=True
        )
        
        # 计算可用余额
        available_balance = balance.balance - balance.frozen_balance
        
        # 检查可用余额是否足够
        if available_balance < amount:
            raise ValueError(
                f"可用余额不足：可用余额 {available_balance}，"
                f"尝试冻结 {amount}"
            )
        
        # 更新冻结余额
        balance.frozen_balance += amount
        await session.flush()
        await session.refresh(balance)
        
        return balance
    
    async def unfreeze_balance(
        self,
        user_id: int,
        amount: Decimal,
        session: AsyncSession
    ) -> UserBalance:
        """
        解冻指定金额的余额
        
        Args:
            user_id: 用户 ID
            amount: 解冻金额（必须为正数）
            session: 数据库会话
        
        Returns:
            UserBalance: 更新后的余额记录
        
        Raises:
            ValueError: 如果金额为负数或冻结余额不足
        """
        if amount <= 0:
            raise ValueError(f"解冻金额必须为正数，当前值：{amount}")
        
        # 获取余额记录（使用行级锁防止并发问题）
        balance = await self.get_or_create_balance(
            user_id, session,
            for_update=True
        )
        
        # 检查冻结余额是否足够
        if balance.frozen_balance < amount:
            raise ValueError(
                f"冻结余额不足：冻结余额 {balance.frozen_balance}，"
                f"尝试解冻 {amount}"
            )
        
        # 更新冻结余额
        balance.frozen_balance -= amount
        await session.flush()
        await session.refresh(balance)
        
        return balance

    async def add_user_balance(
        self,
        user_id: int,
        trade_item: int,
        title: str,
        amount: Decimal,
        source_id: int,
        session: AsyncSession
    ) -> UserBalance:
        """
        增加用户余额
        
        Args:
            user_id: 用户 ID
            trade_item: 交易项目
            title: 交易标题
            amount: 增加的金额（必须为正数）
            source_id: 交易来源 ID
            session: 数据库会话
        
        Returns:
            UserBalance: 更新后的余额记录
        
        Raises:
            ValueError: 如果增加的金额小于等于0
        """
        if amount <= 0:
            raise ValueError(f"增加的金额必须大于0，当前值：{amount}")
        
        # 获取余额记录
        balance = await self.get_or_create_balance(
            user_id, session
        )
        
        # 更新余额
        before_balance = balance.balance
        balance.balance += amount
        await session.flush()
        await session.refresh(balance)

        # 记录用户余额日志
        user_balance_log = UserBalanceLog(
            user_id=user_id,
            trade_type=Constants.TRADE_TYPE["INCOME"],  # 交易类型: 0->收入
            trade_item=trade_item,
            value=amount,
            before_balance=before_balance,
            after_balance=balance.balance,
            title=title,
            note="",
            source_id=source_id
        )
        session.add(user_balance_log)
        await session.flush()
        await session.refresh(user_balance_log)

        return balance

    async def deduct_user_balance(
        self,
        user_id: int,
        trade_item: int,
        title: str,
        amount: Decimal,
        source_id: int,
        session: AsyncSession
    ) -> UserBalance:
        """
        减少用户余额
        
        Args:
            user_id: 用户 ID
            trade_item: 交易项目
            title: 交易标题
            amount: 减少的金额（必须为正数）
            source_id: 交易来源 ID
            session: 数据库会话
        
        Returns:
            UserBalance: 更新后的余额记录
        
        Raises:
            ValueError: 如果减少的金额小于等于0
        """
        if amount <= 0:
            raise ValueError(f"减少的金额必须大于0，当前值：{amount}")
        
        # 获取余额记录
        balance = await self.get_or_create_balance(
            user_id, session
        )
        
        # 更新余额
        before_balance = balance.balance
        balance.balance -= amount
        await session.flush()
        await session.refresh(balance)

        # 记录用户余额日志
        user_balance_log = UserBalanceLog(
            user_id=user_id,
            trade_type=Constants.TRADE_TYPE["EXPENSE"],  # 交易类型: 1->支出
            trade_item=trade_item,
            value=amount,
            before_balance=before_balance,
            after_balance=balance.balance,
            title=title,
            note="",
            source_id=source_id
        )
        session.add(user_balance_log)
        await session.flush()
        await session.refresh(user_balance_log)

        return balance

    async def add_user_reward(
        self,
        user_id: int,
        trade_item: int,
        title: str,
        amount: Decimal,
        source_id: int,
        session: AsyncSession,
        note: str = "",
    ) -> UserReward:
        if amount <= 0:
            raise ValueError(f"增加的奖励金额必须大于0，当前值：{amount}")

        result = await session.execute(
            select(UserReward).where(UserReward.user_id == user_id)
        )
        user_reward = result.scalar_one_or_none()
        if user_reward is None:
            user_reward = UserReward(
                user_id=user_id,
                balance=Decimal("0"),
                frozen_balance=Decimal("0"),
            )
            session.add(user_reward)
            await session.flush()
            await session.refresh(user_reward)

        before_balance = user_reward.balance
        after_balance = before_balance + amount
        user_reward.balance = after_balance
        await session.flush()
        await session.refresh(user_reward)

        reward_log = UserRewardLog(
            user_id=user_id,
            trade_type=Constants.TRADE_TYPE["INCOME"], 
            trade_item=trade_item,
            value=amount,
            before_balance=before_balance,
            after_balance=after_balance,
            title=title,
            note=note or "",
            source_id=source_id,
        )
        session.add(reward_log)
        await session.flush()
        await session.refresh(reward_log)

        return user_reward

    async def deduct_user_reward(
        self,
        user_id: int,
        trade_item: int,
        title: str,
        amount: Decimal,
        source_id: int,
        session: AsyncSession,
        note: str = "",
    ) -> UserReward:
        if amount <= 0:
            raise ValueError(f"减少的奖励金额必须大于0，当前值：{amount}")

        result = await session.execute(
            select(UserReward).where(UserReward.user_id == user_id)
        )
        user_reward = result.scalar_one_or_none()
        if user_reward is None:
            raise ValueError("用户奖励账户不存在")

        if user_reward.balance < amount:
            raise ValueError("奖励余额不足")

        before_balance = user_reward.balance
        after_balance = before_balance - amount
        user_reward.balance = after_balance
        await session.flush()
        await session.refresh(user_reward)

        reward_log = UserRewardLog(
            user_id=user_id,
            trade_type=Constants.TRADE_TYPE["EXPENSE"], 
            trade_item=trade_item,
            value=amount,
            before_balance=before_balance,
            after_balance=after_balance,
            title=title,
            note=note or "",
            source_id=source_id,
        )
        session.add(reward_log)
        await session.flush()
        await session.refresh(reward_log)

        return user_reward
