"""
加密和签名验证工具模块

提供 Web3 钱包签名验证和登录消息生成功能
"""

from eth_account.messages import encode_defunct
from eth_account import Account
from typing import Optional


def verify_eth_signature(
    wallet_address: str,
    message: str,
    signature: str
) -> bool:
    """
    验证以太坊签名
    
    Args:
        wallet_address: 钱包地址
        message: 原始消息
        signature: 签名
    
    Returns:
        bool: 签名是否有效
    """
    try:
        # 编码消息
        message_hash = encode_defunct(text=message)
        # 恢复签名者地址
        recovered_address = Account.recover_message(
            message_hash,
            signature=signature
        )
        # 比较地址（不区分大小写）
        return recovered_address.lower() == wallet_address.lower()
    except Exception:
        return False


def generate_login_message(timestamp: str) -> str:
    """
    生成登录消息
    
    Args:
        timestamp: ISO 格式时间戳
    
    Returns:
        str: 登录消息
    """
    return f"Login to squirrel at {timestamp}"
