# -*- coding: utf-8 -*-
"""
向后兼容模块 — 已废弃的旧版类

所有内容仅供旧版测试和迁移使用，新代码请勿依赖。
"""

import sqlite3
import time
import logging
from contextlib import contextmanager
from typing import Optional, Dict, Any

from db.pool import DB_PATH

logger = logging.getLogger(__name__)


class ConnectionPool:
    """(已废弃) 旧版连接池 API 包装器

    新版使用模块级函数 get_connection() / close_all() / get_pool_stats()。
    此类保留仅用于向后兼容（如 test_db_pool.py）。
    新代码请勿使用。
    """

    def __init__(self, db_path: str = None, max_connections: int = 1,
                 timeout: float = 5.0, retry_count: int = 3,
                 retry_delay: float = 0.1, idle_timeout: float = 60.0):
        self._db_path = db_path or DB_PATH
        self._retry_delay = retry_delay
        self._stats = {
            "total_acquired": 0, "total_released": 0,
            "total_timeouts": 0, "total_retries": 0,
            "total_health_check_failed": 0, "peak_connections": 1,
        }

    def _make_conn(self):
        conn = sqlite3.connect(self._db_path, timeout=5.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def acquire(self):
        self._stats["total_acquired"] += 1
        return self._make_conn()

    def release(self, conn):
        self._stats["total_released"] += 1
        try:
            conn.close()
        except Exception:
            pass

    def __enter__(self):
        self._ctx_conn = self.acquire()
        return self._ctx_conn

    def __exit__(self, exc_type, exc_val, exc_tb):
        if hasattr(self, '_ctx_conn') and self._ctx_conn is not None:
            try:
                self._ctx_conn.close()
            except Exception:
                pass
            self._ctx_conn = None

    @contextmanager
    def connection(self):
        conn = self.acquire()
        try:
            yield conn
            conn.close()
        except Exception:
            conn.close()
            raise

    def execute_with_retry(self, func, *args, **kwargs):
        last_error = None
        for attempt in range(4):
            try:
                with self.connection() as conn:
                    return func(conn, *args, **kwargs)
            except sqlite3.OperationalError as e:
                last_error = e
                self._stats["total_retries"] += 1
                if attempt < 3:
                    time.sleep(0.01)
                else:
                    raise
        raise last_error

    def close_all(self):
        self._stats = {k: v if k.startswith("total_") else 0 for k, v in self._stats.items()}

    @property
    def stats(self):
        return {
            "db_path": self._db_path,
            "thread_connections": 0,
            "thread_active": 0,
            "thread_idle": 0,
            "max_connections": 1,
            **self._stats,
        }
