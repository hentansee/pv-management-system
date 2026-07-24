"""
DB 层错误处理装饰器 — 消除 30+ 处重复 try/except 模板。

用法：
    @_db_error_handler(default_return=False)
    def some_db_op(...):
        ...

支持三种 default 类型：
    - False:      写入类操作（save/delete/update），失败返回 False
    - None:       查询单条（load），失败返回 None
    - []:         查询列表（list），失败返回 []
"""
import functools
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# DB 层最近一次被吞掉的异常信息，用于上层区分「真无数据」vs「加载失败」。
# 由 _db_error_handler 在 except 分支写入，由调用方在加载后读取并清除。
_last_db_error: Optional[str] = None


def set_last_db_error(msg: str) -> None:
    global _last_db_error
    _last_db_error = msg


def get_last_db_error() -> Optional[str]:
    return _last_db_error


def clear_last_db_error() -> None:
    global _last_db_error
    _last_db_error = None


def _db_error_handler(default_return=False):
    """DB 层统一错误处理装饰器

    Args:
        default_return: 异常时的返回值。False / None / [] 之一。
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                msg = f"{func.__name__} 失败: {e}"
                logger.error(msg, exc_info=True)
                set_last_db_error(msg)
                return default_return
        return wrapper
    return decorator
