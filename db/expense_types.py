# -*- coding: utf-8 -*-
"""
杂项费用类型管理 — misc_expense_types 表 CRUD
"""
import logging
from typing import List

from db.pool import get_connection

logger = logging.getLogger(__name__)

_DEFAULT_TYPES = ["差旅费", "交通费", "餐饮费", "住宿费", "办公费", "其他"]


def get_expense_types() -> List[str]:
    """获取所有杂项费用类型"""
    try:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT name FROM misc_expense_types ORDER BY sort_order, id"
            ).fetchall()
            return [r['name'] for r in rows] if rows else _DEFAULT_TYPES[:]
    except Exception as e:
        logger.error(f"查询费用类型失败: {e}")
        return _DEFAULT_TYPES[:]


def add_expense_type(name: str) -> bool:
    """添加新的杂项费用类型"""
    try:
        name = name.strip()
        if not name:
            return False
        with get_connection() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO misc_expense_types (name) VALUES (?)",
                (name,)
            )
            conn.commit()
            return True
    except Exception as e:
        logger.error(f"添加费用类型失败: {e}")
        return False
