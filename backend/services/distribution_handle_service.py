"""
分销处理模块

提供分销相关的业务逻辑处理
"""
from typing import List, Optional, Tuple
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal, ROUND_DOWN
import threading
import time
from datetime import datetime

from models.user import User
from models.team_path import TeamPath
from models.user_statistics import UserStatistics
from models.team_level_param import TeamLevelParam
from models.team_relation import TeamRelation
from models.distribution_handle_queue import DistributionHandleQueue
from models.recharge_record import RechargeRecord
from services.balance_service import BalanceService
from services.data_dictionary_service import DataDictionaryService
from utils.constants import Constants

# 全局锁对象
_distribution_lock = threading.Lock()


class DistributionHandleService:
    """
    分销处理服务类
    """

    async def handle(self, db: AsyncSession) -> None:
        """
        处理分销队列
        
        参数:
            db: 数据库会话
        """
        
        # 使用Python原生的threading.Lock实现锁
        lock_acquired = _distribution_lock.acquire(timeout=1200)  # 20分钟超时
        
        if lock_acquired:
            try:
                # 查询待处理的队列
                result = await db.execute(
                    select(DistributionHandleQueue).where(DistributionHandleQueue.handle_status == Constants.HANDLE_STATUS["UNPROCESSED"])
                )
                handle_queue_list = result.scalars().all()
                
                team_path = None
                team_relation = None
                all_parent_id_str = None
                all_parent_id = None
                user_statistics = None
                
                for handle_queue in handle_queue_list:

                    print(f"Distribution handle sourceId: {str(handle_queue.source_id)}, type: {str(handle_queue.type)}")

                    # 处理类型: 0->注册; 1->充值; 2->结算
                    if handle_queue.type == Constants.HANDLE_TYPE["REGISTER"]:
                        # 查询TeamPath记录
                        result = await db.execute(
                            select(TeamPath).where(TeamPath.user_id == handle_queue.source_id)
                        )
                        team_path = result.scalar_one_or_none()
                        
                        if team_path:
                            # 解析所有上级ID
                            all_parent_id_str = team_path.all_parent_id[1:-1]  # 去除首尾的'/'
                            all_parent_id = all_parent_id_str.split("/")
                            
                            for i, parent_id_str in enumerate(all_parent_id):
                                parent_id = int(parent_id_str)
                                
                                # 查询用户统计信息
                                result = await db.execute(
                                    select(UserStatistics).where(UserStatistics.user_id == parent_id)
                                )
                                user_statistics = result.scalar_one_or_none()
                                
                                if user_statistics:
                                    if i == 0:
                                        user_statistics.direct_count += 1  # 直推人数
                                    elif i == 1:
                                        user_statistics.indirect_count += 1  # 间推人数
                                    
                                    user_statistics.team_count += 1  # 团队人数
                                    
                                    # 创建团队关系
                                    team_relation = TeamRelation()
                                    team_relation.user_id = parent_id
                                    team_relation.subordinate_id = team_path.user_id
                                    team_relation.level = i + 1
                                    
                                    db.add(team_relation)
                    
                    if handle_queue.type == Constants.HANDLE_TYPE["RECHARGE"]:
                        result = await db.execute(
                            select(RechargeRecord).where(RechargeRecord.id == handle_queue.source_id)
                        )
                        recharge_record = result.scalar_one_or_none()
                        if recharge_record:
                            result_user = await db.execute(
                                select(User).where(User.id == recharge_record.user_id)
                            )
                            recharge_user = result_user.scalar_one_or_none()
                            if recharge_user:
                                result_path = await db.execute(
                                    select(TeamPath).where(TeamPath.user_id == recharge_user.id)
                                )
                                team_path = result_path.scalar_one_or_none()
                                if team_path:
                                    all_parent_id_str = team_path.all_parent_id[1:-1]
                                    all_parent_id = all_parent_id_str.split("/") if all_parent_id_str else []
                                    base_amount = Decimal(recharge_record.value)
                                    child_ratio = Decimal("0")
                                    balance_service = BalanceService()
                                    data_dictionary_service = DataDictionaryService()
                                    max_ratio = await data_dictionary_service.get_data_dictionary_value(
                                        session=db,
                                        name="USER_INVITE_REWARD_RATIO",
                                        default=Decimal("20")
                                    )
                                    for parent_id_str in all_parent_id:
                                        parent_id = int(parent_id_str)
                                        result_parent = await db.execute(
                                            select(User).where(User.id == parent_id)
                                        )
                                        parent_user = result_parent.scalar_one_or_none()
                                        if not parent_user:
                                            continue
                                        parent_ratio = Decimal(parent_user.rebate_ratio or max_ratio)

                                        if parent_ratio > child_ratio:
                                            delta = parent_ratio - child_ratio
                                            if delta <= 0:
                                                break
                                            commission = (delta * Decimal("0.01")) * base_amount
                                            await balance_service.add_user_reward(
                                                user_id=parent_user.id,
                                                trade_item=Constants.TRADE_ITEM["INVITE_REWARD"],
                                                title="推荐佣金",
                                                amount=commission,
                                                source_id=recharge_record.id,
                                                session=db,
                                            )
                                            child_ratio = parent_ratio

                    # 更新处理状态
                    handle_queue.handle_status = Constants.HANDLE_STATUS["PROCESSED"]
                    handle_queue.update_time = datetime.now()
                    
                    await db.commit()
            except Exception as e:
                await db.rollback()
                print(f"Distribution handle error: {str(e)}")
                import traceback
                traceback.print_exc()
                raise RuntimeError(f"Distribution handle error: {str(e)}")
            finally:
                _distribution_lock.release()
        else:
            print("Distribution get lock failed")
    async def find_team_user_by_team_level(
        self, 
        db: AsyncSession, 
        user_id: int, 
        level: int
    ) -> Optional[User]:
        """
        根据团队级别查找团队用户
        
        参数:
            db: 数据库会话
            user_id: 用户ID
            level: 团队级别
            
        返回:
            符合条件的用户对象，如果没有找到则返回None
        """
        # 查询TeamPath记录
        result = await db.execute(
            select(TeamPath).where(TeamPath.user_id == user_id)
        )
        team_path = result.scalar_one_or_none()
        
        if team_path:
            # 解析所有上级ID
            all_parent_id_str = team_path.all_parent_id[1:-1]  # 去除首尾的'/'
            all_parent_id = all_parent_id_str.split("/")
            
            for parent_id_str in all_parent_id:
                parent_id = int(parent_id_str)
                
                # 查询成员信息
                result = await db.execute(
                    select(User).where(User.id == parent_id)
                )
                user = result.scalar_one_or_none()
                
                if user:
                    # 检查团队级别是否匹配
                    if user.user_level >= level:
                        return user
        return None
        
    async def compute_level_reward(
        self, 
        db: AsyncSession, 
        team_level_user: User, 
        range_reward: Optional[Decimal], 
        base_amount: Decimal, 
        source_id: int
    ) -> None:
        """
        计算团队等级奖励
        
        参数:
            db: 数据库会话
            team_level_user: 团队等级用户
            range_reward: 范围奖励
            base_amount: 基础金额
            source_id: 源ID
        """
        if base_amount <= Decimal('0'):
            return
        
        percent = Decimal('0.01')
        
        # 获取团队等级参数
        result = await db.execute(
            select(TeamLevelParam).where(TeamLevelParam.level == team_level_user.user_level)
        )
        level_param = result.scalar_one_or_none()
        
        if not level_param:
            return
        
        team_reward = Decimal('0')
        
        if range_reward is not None:
            temp_big = level_param.reward_ratio - range_reward
            team_reward = temp_big * percent * base_amount
        else:
            team_reward = level_param.reward_ratio * percent * base_amount
        
        # 查询团队关系
        result = await db.execute(
            select(TeamRelation).where(
                TeamRelation.user_id == team_level_user.id, 
                TeamRelation.subordinate_id == source_id
            )
        )
        team_relation = result.scalar_one_or_none()
        
        if team_relation:
            title = f"Team Level {team_relation.level} Reward"
        else:
            title = f"Team Reward"

        # 调用balance_service增加用户余额
        balance_service = BalanceService()
        await balance_service.add_user_balance(
            user_id=team_level_user.id,
            trade_item=Constants.TRADE_ITEM["TEAM_REWARD"],
            title=title,
            amount=team_reward,
            source_id=source_id,
            session=db
        )

        # 计算平级奖励
        result_inviter = await db.execute(
            select(User).where(User.id == team_level_user.referrer_id)
        )
        inviter = result_inviter.scalar_one_or_none()
        if inviter and inviter.user_level == team_level_user.user_level:
            
            # 平级奖励为上级奖励金额的10%
            flat_reward = team_reward * Decimal('0.1')
            
            # 调用balance_service增加用户余额
            await balance_service.add_user_balance(
                user_id=inviter.id,
                trade_item=Constants.TRADE_ITEM["FLAT_REWARD"],
                title=f"Flat Reward",
                amount=flat_reward,
                source_id=source_id,
                session=db
            )
        
        # 如果等级不是最大团队等级，则递归查找更高等级
        if level_param.level != Constants.MAX_TEAM_LEVEL:
            # 查找更高级别的团队用户
            higher_level_user = await self.find_team_user_by_team_level(
                db, team_level_user.id, level_param.level + 1
            )
            
            if higher_level_user:
                await self.compute_level_reward(
                    db, higher_level_user, level_param.reward_ratio, base_amount, source_id
                )
    
    async def compute_team_reward(
        self,
        db: AsyncSession,
        user_id: int,
        base_amount: Decimal,
        source_id: int
    ) -> None:
        """
        计算团队级差奖励
        
        参数:
            db: 数据库会话
            user_id: 用户ID
            base_amount: 基础金额
            source_id: 源ID
        """
        # 向上查询第一个满足团队等级的会员
        team_level_member = await self.find_team_user_by_team_level(db, user_id, 1)
        if team_level_member is not None:
            await self.compute_level_reward(
                db, team_level_member, None, base_amount, source_id
            )
    
    async def update_user_statistics(
        self,
        db: AsyncSession,
        user_id: int,
        value: Decimal
    ) -> None:
        """
        更新用户统计数据
        
        参数:
            db: 数据库会话
            user_id: 用户ID
            value: 金额值
        """
        # 查询用户统计信息
        result = await db.execute(
            select(UserStatistics).where(UserStatistics.user_id == user_id)
        )
        statistics = result.scalar_one_or_none()
        
        if statistics:
            # 更新个人业绩，保留6位小数，使用向下取整
            current_personal = Decimal(statistics.personal_value)
            new_personal = (current_personal + value).quantize(Decimal('0.000000'), rounding=ROUND_DOWN)
            statistics.personal_value = str(new_personal)
        
        # 查询团队路径
        result = await db.execute(
            select(TeamPath).where(TeamPath.user_id == user_id)
        )
        team_path = result.scalar_one_or_none()
        
        if team_path:
            # 解析所有上级ID（去除首尾的'/'）
            all_parent_id_str = team_path.all_parent_id[1:-1]
            if all_parent_id_str:
                all_parent_id = all_parent_id_str.split("/")
                
                for parent_id_str in all_parent_id:
                    parent_id = int(parent_id_str)
                    
                    # 查询上级用户统计信息
                    result = await db.execute(
                        select(UserStatistics).where(UserStatistics.user_id == parent_id)
                    )
                    parent_statistics = result.scalar_one_or_none()
                    
                    if parent_statistics:
                        # 更新团队业绩，保留6位小数，使用向下取整
                        current_team = Decimal(parent_statistics.team_value)
                        new_team = (current_team + value).quantize(Decimal('0.000000'), rounding=ROUND_DOWN)
                        parent_statistics.team_value = str(new_team)
    
    async def update_team_level(
        self,
        db: AsyncSession,
        user: User
    ) -> None:
        """
        更新用户团队等级
        
        参数:
            db: 数据库会话
            user: 用户对象
        """

        old_level = user.user_level
        # 将用户等级初始设置为0
        user.user_level = 0
        
        # 查询用户统计信息
        result = await db.execute(
            select(UserStatistics).where(UserStatistics.user_id == user.id)
        )
        statistics = result.scalar_one_or_none()
        
        if statistics:
            # 获取个人业绩和团队业绩
            personal_value = Decimal(statistics.personal_value)
            team_value = Decimal(statistics.team_value)
            
            # 查询所有团队等级参数
            result = await db.execute(select(TeamLevelParam))
            params = result.scalars().all()
            
            for param in params:
                # 解析条件值（格式："条件1,条件2"）
                conditions = param.requisite.split(",")
                one_condition = Decimal(conditions[0])
                two_condition = Decimal(conditions[1])
                
                # 检查是否满足条件
                if personal_value.compare(one_condition) >= 0 and team_value.compare(two_condition) >= 0:
                    user.user_level = param.level
            
            if (user.user_level_type == 1 and user.user_level < old_level):
                user.user_level = old_level
            
            await db.flush()
    
    async def update_team_level_recursive(
        self,
        db: AsyncSession,
        user_id: int
    ) -> None:
        """
        递归更新团队成员等级
        
        参数:
            db: 数据库会话
            user_id: 用户ID
        """
        # 查询团队路径
        result = await db.execute(
            select(TeamPath).where(TeamPath.user_id == user_id)
        )
        team_path = result.scalar_one_or_none()
        
        if team_path is not None:
            # 提取所有上级ID字符串（去除首尾的'/'）
            all_parent_id_str = team_path.all_parent_id[1:-1]
            all_parent_id = all_parent_id_str.split("/")
            
            for parent_id_str in all_parent_id:
                parent_id = int(parent_id_str)
                
                # 查询成员信息
                result = await db.execute(
                    select(User).where(User.id == parent_id)
                )
                user = result.scalar_one_or_none()
                
                if user:
                    # 调用update_team_level方法更新等级
                    await self.update_team_level(db, user)
    







