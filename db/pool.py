"""
数据库连接管理 — 单连接管理器（桌面单用户应用）

提供 `get_connection()` 上下文管理器作为统一入口。
比旧版 ConnectionPool 更简单直接，移除了伪连接池抽象。

设计要点：
- 单连接共享（SQLite 单用户桌面应用无需多连接）
- WAL 模式提升并发读取性能
- 延迟初始化（首次调用 get_connection 时才连接）
"""
import sqlite3
import os
import time
import logging
from contextlib import contextmanager
from typing import Optional, Dict, Any, Generator

from config import PROJECT_ROOT, DB_NAME

logger = logging.getLogger(__name__)

DB_PATH = os.path.join(PROJECT_ROOT, DB_NAME)

_conn: Optional[sqlite3.Connection] = None
_db_initialized: bool = False


def _get_connection() -> sqlite3.Connection:
    """获取或创建数据库连接（单例）"""
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(
            DB_PATH,
            timeout=5.0,
            check_same_thread=False,
        )
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute("PRAGMA foreign_keys=ON")
        logger.info(f"数据库连接已建立: {DB_PATH}")
    return _conn


@contextmanager
def get_connection() -> Generator[sqlite3.Connection, None, None]:
    """获取数据库连接（上下文管理器）

    使用方式：
        with get_connection() as conn:
            cursor = conn.execute("SELECT * FROM materials")
            rows = cursor.fetchall()

    说明：
    - 连接为单例，第一次调用时初始化
    - 退出上下文时自动 commit（异常时回滚）
    """
    global _db_initialized
    conn = _get_connection()

    # 首次访问时执行数据库初始化
    if not _db_initialized:
        _db_initialized = True
        _init_database()

    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    else:
        conn.commit()


def close_all():
    """关闭数据库连接

    先 checkpoint WAL 以收缩日志文件，再关闭连接。
    适用于应用退出或数据库维护操作。
    """
    global _conn
    if _conn is not None:
        try:
            _conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        except Exception:
            pass
        try:
            _conn.close()
            logger.info("数据库连接已关闭")
        except Exception as e:
            logger.warning(f"关闭数据库连接时发生异常: {e}")
        finally:
            _conn = None


def get_pool_stats() -> Dict[str, Any]:
    """获取连接状态（兼容旧版 ConnectionPool.stats）"""
    return {
        "db_path": DB_PATH,
        "connected": _conn is not None,
        "alive": _conn is not None,
    }


def init_database():
    """初始化数据库表并迁移旧数据（显式调用入口，等价于 _init_database）"""
    _init_database()


def _init_database():
    """首次连接时初始化数据库表并迁移旧数据"""
    from db.schema import init_tables, migrate_from_old_format
    from db.project_payments import migrate_all_project_payments
    conn = _get_connection()
    cursor = conn.cursor()
    init_tables(cursor)
    conn.commit()
    # migrate_from_old_format 不传参时自动使用模块级连接
    migrate_from_old_format()
    # 付款 blob → 独立表迁移须在旧数据导入之后执行（旧 projects.json 此时才入表），
    # 按项目幂等，可重复安全调用。
    migrate_all_project_payments()


# ─── 兼容层 — 旧版 _state API ─────────────────────────────


def get_pool():
    """(已简化) 返回池对象 — 兼容旧版 _state.get_pool()"""
    _get_connection()
    return get_pool  # 返回自身以兼容 .connection() 调用


def close_pool():
    """关闭连接池（兼容旧版 _state.close_pool()）"""
    close_all()
