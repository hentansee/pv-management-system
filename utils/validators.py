"""
数据校验 — 从 utils/__init__.py 拆分（Phase 2.7）

保持 from utils import is_id_card_valid 等导入兼容
（通过 utils/__init__.py 的 re-export）
"""

import re


def is_id_card_valid(id_card: str) -> bool:
    """校验身份证号格式（支持空值不校验）"""
    if not id_card:
        return True
    if len(id_card) != 18:
        return False
    pattern = r'^[1-9]\d{5}(19|20)\d{2}((0[1-9])|(1[0-2]))(([0-2][1-9])|10|20|30|31)\d{3}[0-9Xx]$'
    return re.match(pattern, id_card) is not None


def is_bank_card_valid(bank_card: str) -> bool:
    """校验银行卡号格式（支持公司账户和个人账户）"""
    if not bank_card:
        return True
    if not bank_card.isdigit():
        return False
    return 6 <= len(bank_card) <= 30
