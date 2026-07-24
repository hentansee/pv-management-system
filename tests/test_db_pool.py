"""
数据库连接管理测试

覆盖 db.pool 的公开 API：
- get_connection 上下文管理器（提交 / 异常回滚）
- close_all 关闭连接
- get_pool_stats 返回状态字典
- get_pool / close_pool 兼容入口
"""

import os
import sys
import sqlite3
import tempfile
import pytest

# 确保项目根目录在 path 中
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import db.pool as pool_mod


@pytest.fixture
def temp_pool(monkeypatch):
    """把 db.pool 重定向到临时数据库，避免触碰真实 pv_data.db"""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    monkeypatch.setattr(pool_mod, "DB_PATH", path)
    monkeypatch.setattr(pool_mod, "_conn", None)
    monkeypatch.setattr(pool_mod, "_db_initialized", False)
    yield path
    for suffix in ("", "-wal", "-shm"):
        try:
            os.unlink(path + suffix)
        except OSError:
            pass


def test_get_connection_yields_usable_conn(temp_pool):
    """get_connection 返回可用的 sqlite3 连接"""
    with pool_mod.get_connection() as conn:
        assert isinstance(conn, sqlite3.Connection)
        assert conn.execute("SELECT 1").fetchone()[0] == 1


def test_get_connection_commits_on_success(temp_pool):
    """正常退出上下文时提交写入"""
    with pool_mod.get_connection() as conn:
        conn.execute("CREATE TABLE t1 (id INTEGER)")
        conn.execute("INSERT INTO t1 VALUES (1)")
    with pool_mod.get_connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM t1").fetchone()[0] == 1


def test_get_connection_propagates_exception(temp_pool):
    """上下文内抛异常时向上传播，且连接之后仍可正常使用"""
    with pytest.raises(ValueError):
        with pool_mod.get_connection() as conn:
            conn.execute("SELECT 1")
            raise ValueError("boom")
    # 回滚路径执行后连接仍可复用
    with pool_mod.get_connection() as conn:
        assert conn.execute("SELECT 1").fetchone()[0] == 1


def test_close_all_closes_connection(temp_pool):
    """close_all 后连接状态为未连接"""
    with pool_mod.get_connection() as conn:
        pass
    assert pool_mod.get_pool_stats()["connected"] is True
    pool_mod.close_all()
    assert pool_mod.get_pool_stats()["connected"] is False


def test_get_pool_stats_keys(temp_pool):
    """get_pool_stats 返回预期的状态键"""
    stats = pool_mod.get_pool_stats()
    assert set(stats.keys()) >= {"db_path", "connected", "alive"}


def test_get_pool_and_close_pool_compat(temp_pool):
    """get_pool 建立连接、close_pool 关闭连接（兼容旧 API）"""
    pool_mod.get_pool()
    pool_mod.close_pool()
    assert pool_mod.get_pool_stats()["connected"] is False


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
