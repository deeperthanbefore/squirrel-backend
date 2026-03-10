# models.py - 数据模型定义
from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum


class ExchangeType(str, Enum):
    """支持的交易所枚举"""
    OKX = "okx"
    BINANCE = "binance"
    HTX = "htx"
    GATE = "gate"


class StrategyType(str, Enum):
    """策略类型枚举"""
    CYCLE = "cycle"  # 循环单
    SINGLE = "single"  # 单次单


class SystemStatus(str, Enum):
    """系统状态枚举"""
    STOPPED = "stopped"
    RUNNING = "running"
    PAUSED = "paused"
    WAITING_ENTRY = "waiting_entry"
    WAITING_PROFIT = "waiting_profit"


# ==================== API 请求模型 ====================

class StrategyConfig(BaseModel):
    """
    策略配置（由后端上传）
    包含策略的所有参数配置
    """
    user_id: int = Field(..., description="用户ID")
    strategy_id: int = Field(..., description="策略ID")
    exchange: ExchangeType = Field(..., description="交易所")
    symbol: str = Field(..., description="交易对，如 BTC/USDT")

    # 交易参数
    first_position: float = Field(..., description="首单仓位(USDT)")
    position_multiplier: float = Field(default=2.0, description="补仓倍数")
    max_add_position_times: int = Field(default=10, description="最大补仓次数")
    add_position_drop_list: List[float] = Field(
        default=[0.03, 0.06, 0.09, 0.12, 0.15, 0.18, 0.21, 0.24, 0.27, 0.30],
        description="补仓跌幅列表"
    )

    up_adjust_ratio: float = Field(default=0.005, description="上调比例")
    take_profit_ratio: float = Field(default=0.015, description="止盈比例")
    down_adjust_ratio: float = Field(default=0.001, description="下调比例")
    max_cycle_times: int = Field(default=10, description="最大循环次数")
    strategy_type: StrategyType = Field(default=StrategyType.CYCLE, description="策略类型(循环/单次)")
    stop_buy_drop_ratio: float = Field(default=0.3, description="停止买入跌幅")
    cycle_entry_drop: float = Field(default=0.04, description="循环入单跌幅")
    cycle_entry_callback: float = Field(default=0.005, description="循环入单回调")

    # API密钥
    api_key: str = Field(..., description="交易所API Key")
    api_secret: str = Field(..., description="交易所API Secret")
    passphrase: Optional[str] = Field(default=None, description="OKX密码")
    sandbox: bool = Field(default=False, description="是否使用测试网/模拟盘")

    # 积分相关
    profit_points_ratio: float = Field(default=0.3, description="盈利所需积分比例，如0.3表示需要盈利的30%积分")


class StrategyState(BaseModel):
    """
    策略运行状态（由后端上传/服务端返回）
    用于恢复策略或保存当前状态
    """
    status: SystemStatus = Field(default=SystemStatus.WAITING_ENTRY, description="当前状态")
    is_paused: bool = Field(default=False, description="是否暂停")
    is_add_paused: bool = Field(default=False, description="是否暂停补仓")
    current_cycle: int = Field(default=0, description="当前循环次数")
    current_add_position_times: int = Field(default=0, description="当前补仓次数")
    initial_price: Optional[float] = Field(default=None, description="初始价格")
    avg_position_price: Optional[float] = Field(default=None, description="持仓均价")
    total_position_amount: float = Field(default=0.0, description="总持仓数量")
    total_position_cost: float = Field(default=0.0, description="总持仓成本")
    last_position_amount: float = Field(default=0.0, description="上次仓位金额")
    # 新增字段 - 用于状态持久化恢复
    highest_price: Optional[float] = Field(default=None, description="最高价（用于止盈判断）")
    lowest_price: Optional[float] = Field(default=None, description="最低价（用于补仓判断）")
    pending_order_id: Optional[str] = Field(default=None, description="当前挂单ID")


class StartStrategyRequest(BaseModel):
    """启动策略请求"""
    config: StrategyConfig = Field(..., description="策略配置")
    state: Optional[StrategyState] = Field(default=None, description="策略状态（恢复时传入）")


class StopStrategyRequest(BaseModel):
    """停止策略请求"""
    user_id: int = Field(..., description="用户ID")
    strategy_id: int = Field(..., description="策略ID")


class PauseStrategyRequest(BaseModel):
    """暂停策略请求"""
    user_id: int = Field(..., description="用户ID")
    strategy_id: int = Field(..., description="策略ID")


class ResumeStrategyRequest(BaseModel):
    """恢复策略请求"""
    user_id: int = Field(..., description="用户ID")
    strategy_id: int = Field(..., description="策略ID")


class GetStatusRequest(BaseModel):
    """获取状态请求"""
    user_id: int = Field(..., description="用户ID")
    strategy_id: int = Field(..., description="策略ID")


class ModifyStrategyRequest(BaseModel):
    """
    修改策略请求
    只能修改部分参数，不能修改交易所、交易对、首单仓位
    """
    user_id: int = Field(..., description="用户ID")
    strategy_id: int = Field(..., description="策略ID")
    # 可修改的参数
    position_multiplier: Optional[float] = Field(default=None, description="补仓倍数")
    add_position_drop_list: Optional[List[float]] = Field(default=None, description="补仓跌幅列表")
    max_add_position_times: Optional[int] = Field(default=None, description="最大补仓次数")
    up_adjust_ratio: Optional[float] = Field(default=None, description="上调比例")
    take_profit_ratio: Optional[float] = Field(default=None, description="止盈比例")
    down_adjust_ratio: Optional[float] = Field(default=None, description="下调比例")
    strategy_type: Optional[StrategyType] = Field(default=None, description="策略类型")
    max_cycle_times: Optional[int] = Field(default=None, description="最大循环次数")
    stop_buy_drop_ratio: Optional[float] = Field(default=None, description="停止买入跌幅")
    cycle_entry_drop: Optional[float] = Field(default=None, description="循环入单跌幅")
    cycle_entry_callback: Optional[float] = Field(default=None, description="循环入单回调")


class DeleteStrategyRequest(BaseModel):
    """删除策略请求"""
    user_id: int = Field(..., description="用户ID")
    strategy_id: int = Field(..., description="策略ID")


class PauseAddPositionRequest(BaseModel):
    """暂停补仓请求"""
    user_id: int = Field(..., description="用户ID")
    strategy_id: int = Field(..., description="策略ID")


class ResumeAddPositionRequest(BaseModel):
    """恢复补仓请求"""
    user_id: int = Field(..., description="用户ID")
    strategy_id: int = Field(..., description="策略ID")


class ManualAddPositionRequest(BaseModel):
    """一键补仓请求"""
    user_id: int = Field(..., description="用户ID")
    strategy_id: int = Field(..., description="策略ID")


class ManualClosePositionRequest(BaseModel):
    """一键平仓请求"""
    user_id: int = Field(..., description="用户ID")
    strategy_id: int = Field(..., description="策略ID")


class GetBalanceRequest(BaseModel):
    """查询余额请求"""
    exchange: ExchangeType = Field(..., description="交易所(okx/binance/htx/gate)")
    api_key: str = Field(..., description="交易所API Key")
    api_secret: str = Field(..., description="交易所API Secret")
    passphrase: Optional[str] = Field(default=None, description="OKX密码(仅OKX需要)")
    sandbox: bool = Field(default=False, description="是否使用测试网/模拟盘")


class GetAccountInfoRequest(BaseModel):
    """查询交易所账户信息请求"""
    exchange: ExchangeType = Field(..., description="交易所(okx/binance/htx/gate)")
    api_key: str = Field(..., description="交易所API Key")
    api_secret: str = Field(..., description="交易所API Secret")
    passphrase: Optional[str] = Field(default=None, description="OKX密码(仅OKX需要)")
    sandbox: bool = Field(default=False, description="是否使用测试网/模拟盘")


# ==================== API 响应模型 ====================

class StrategyStatusResponse(BaseModel):
    """策略状态响应"""
    success: bool
    user_id: int
    strategy_id: int
    state: StrategyState
    latest_price: Optional[float] = None
    message: Optional[str] = None


class StrategyListResponse(BaseModel):
    """策略列表响应"""
    success: bool
    count: int
    strategies: List[dict]


class BaseResponse(BaseModel):
    """基础响应"""
    success: bool
    message: str
    user_id: Optional[int] = None
    strategy_id: Optional[int] = None


# ==================== 内部使用模型 ====================
class KlineData(BaseModel):
    """K线数据"""
    timestamp: int
    open: float
    high: float
    low: float
    close: float
    volume: float
