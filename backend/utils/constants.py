"""
项目常量定义模块

集中管理项目中使用的所有常量，按功能进行分类
"""


class Constants:
    """常量"""
    
    # 锁文件路径
    DISTRIBUTION_HANDLE_LOCK = "distribution_handle.lock"

    # 平台币符号
    PLATFORM_TOKEN_SYMBOL = "AXI"

    # 处理类型
    HANDLE_TYPE = {
        "REGISTER": 0,  # 注册
        "RECHARGE": 1,  # 充值
        "SETTLEMENT": 2,  # 结算
    }

    # 处理状态
    HANDLE_STATUS = {
        "UNPROCESSED": 0,  # 未处理
        "PROCESSED": 1     # 已处理
    }

    # 交易类型
    TRADE_TYPE = {
        "INCOME": 0,   # 收入
        "EXPENSE": 1   # 支出
    }

    # 交易项目（可根据业务需求扩展）
    TRADE_ITEM = {
        "DEPOSIT": 0,               # 充值
        "WITHDRAWAL": 1,            # 提现
        "INVITE_REWARD": 2,         # 邀请奖励
        "PROFIT_COMMISSION": 3,     # 盈利佣金
        "SYSTEM_ADJUSTMENT": 4,     # 系统调整
    }

    MAX_TEAM_LEVEL = 9  # 最大团队等级
