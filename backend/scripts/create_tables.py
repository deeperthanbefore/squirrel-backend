import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from database import async_engine, Base
from models.withdraw_record import WithdrawRecord
from models.recharge_record import RechargeRecord
from models.data_dictionary import DataDictionary
from models.message import Message
from models.message_category import MessageCategory
from models.coin_info import CoinInfo
from models.user import User
from models.distribution_handle_queue import DistributionHandleQueue
from models.team_level_param import TeamLevelParam
from models.team_path import TeamPath
from models.team_relation import TeamRelation
from models.user_balance import UserBalance
from models.user_balance_log import UserBalanceLog
from models.user_statistics import UserStatistics
from models.user_exchange_api import UserExchangeApi
from models.strategy_config import StrategyConfig
from models.user_strategy import UserStrategy
from models.user_position import UserPosition
from models.user_position_detail import UserPositionDetail
from models.user_reward import UserReward
from models.user_reward_log import UserRewardLog


async def main():
    async with async_engine.begin() as conn:
        def _create(sync_conn):
            Base.metadata.create_all(
                bind=sync_conn,
                tables=[
                    WithdrawRecord.__table__,
                    RechargeRecord.__table__,
                    DataDictionary.__table__,
                    Message.__table__,
                    MessageCategory.__table__,
                    CoinInfo.__table__,
                    User.__table__,
                    DistributionHandleQueue.__table__,
                    TeamLevelParam.__table__,
                    TeamPath.__table__,
                    TeamRelation.__table__,
                    UserBalance.__table__,
                    UserBalanceLog.__table__,
                    UserStatistics.__table__,
                    UserExchangeApi.__table__,
                    StrategyConfig.__table__,
                    UserStrategy.__table__,
                    UserPosition.__table__,
                    UserPositionDetail.__table__,
                    UserReward.__table__,
                    UserRewardLog.__table__,
                ],
            )

        await conn.run_sync(_create)


if __name__ == "__main__":
    asyncio.run(main())
