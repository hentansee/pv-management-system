"""
缓存模块测试 — test_cache_manager.py

测试覆盖：
1. LRUCache 基础操作（get/set/delete/clear）
2. LRU 淘汰策略
3. 过期机制（TTL）
4. CacheManager 单例模式
5. @cache 装饰器
6. 边界条件
"""

import pytest
import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cache_manager import LRUCache, CacheManager, cache


@pytest.fixture(autouse=True)
def reset_cache_manager():
    """每个测试前重置 CacheManager 单例，避免测试间互相影响"""
    CacheManager._instance = None


# ====================== 1. LRUCache 基础操作 ======================

class TestLRUCacheBasic:
    """LRU 缓存基础操作测试"""

    def test_set_and_get(self):
        c = LRUCache(max_size=10)
        c.set("key1", "value1")
        assert c.get("key1") == "value1"

    def test_get_nonexistent(self):
        c = LRUCache(max_size=10)
        assert c.get("nonexistent") is None

    def test_get_expired(self):
        c = LRUCache(max_size=10)
        c.set("key1", "value1", ttl=0.1)  # 0.1 秒过期
        assert c.get("key1") == "value1"
        time.sleep(0.15)
        assert c.get("key1") is None

    def test_overwrite_key(self):
        c = LRUCache(max_size=10)
        c.set("key1", "old_value")
        c.set("key1", "new_value")
        assert c.get("key1") == "new_value"


class TestLRUCacheDelete:
    """删除操作测试"""

    def test_delete_existing(self):
        c = LRUCache(max_size=10)
        c.set("key1", "value1")
        c.delete("key1")
        assert c.get("key1") is None

    def test_delete_nonexistent(self):
        c = LRUCache(max_size=10)
        c.delete("nonexistent")  # 不应报错


class TestLRUCacheClear:
    """清空操作测试"""

    def test_clear(self):
        c = LRUCache(max_size=10)
        c.set("a", 1)
        c.set("b", 2)
        c.clear()
        assert c.size() == 0

    def test_clear_empty(self):
        c = LRUCache(max_size=10)
        c.clear()
        assert c.size() == 0


class TestLRUCacheSize:
    """缓存大小测试"""

    def test_size_tracking(self):
        c = LRUCache(max_size=10)
        assert c.size() == 0
        c.set("a", 1)
        assert c.size() == 1
        c.set("b", 2)
        assert c.size() == 2
        c.delete("a")
        assert c.size() == 1


# ====================== 2. LRU 淘汰策略 ======================

class TestLRUEviction:
    """LRU 淘汰策略测试"""

    def test_evicts_oldest_when_full(self):
        c = LRUCache(max_size=3)
        c.set("a", 1)
        c.set("b", 2)
        c.set("c", 3)
        c.set("d", 4)  # 应淘汰 "a"
        assert c.get("a") is None
        assert c.get("b") == 2
        assert c.get("c") == 3
        assert c.get("d") == 4

    def test_access_updates_order(self):
        """访问过的 key 不会先被淘汰"""
        c = LRUCache(max_size=3)
        c.set("a", 1)
        c.set("b", 2)
        c.set("c", 3)
        c.get("a")  # 访问 "a"，使其成为最近使用
        c.set("d", 4)  # 应淘汰 "b"（最久未使用）
        assert c.get("a") == 1  # "a" 还在
        assert c.get("b") is None  # "b" 被淘汰
        assert c.get("d") == 4


class TestLRUEdgeCases:
    """LRU 边界条件测试"""

    def test_max_size_zero(self):
        """max_size=0 时不应缓存任何内容"""
        c = LRUCache(max_size=0)
        c.set("a", 1)
        assert c.get("a") is None

    def test_max_size_one(self):
        """容量为1时，每次 set 都淘汰旧值"""
        c = LRUCache(max_size=1)
        c.set("a", 1)
        assert c.get("a") == 1
        c.set("b", 2)
        assert c.get("a") is None
        assert c.get("b") == 2

    def test_set_same_key_not_evicted(self):
        """重复设置同一 key 不应该触发淘汰"""
        c = LRUCache(max_size=2)
        c.set("a", 1)
        c.set("a", 2)
        c.set("b", 3)
        assert c.get("a") == 2
        assert c.get("b") == 3
        # 还有位置
        c.set("c", 4)
        # "a" 或 "b" 之一被淘汰
        assert c.size() == 2


# ====================== 3. 过期机制 ======================

class TestTTL:
    """TTL 过期机制测试"""

    def test_zero_ttl_never_expires(self):
        c = LRUCache(max_size=10)
        c.set("key", "value", ttl=0)
        assert c.get("key") == "value"

    def test_ttl_expiration(self):
        c = LRUCache(max_size=10)
        c.set("key", "value", ttl=0.05)
        time.sleep(0.08)
        assert c.get("key") is None

    def test_ttl_not_expired_yet(self):
        c = LRUCache(max_size=10)
        c.set("key", "value", ttl=10)
        assert c.get("key") == "value"  # 未过期

    def test_contains_with_expired(self):
        c = LRUCache(max_size=10)
        c.set("key", "value", ttl=0.05)
        time.sleep(0.08)
        assert ("key" in c) is False

    def test_contains_with_valid(self):
        c = LRUCache(max_size=10)
        c.set("key", "value", ttl=10)
        assert "key" in c


# ====================== 4. CacheManager 单例 ======================

class TestCacheManagerSingleton:
    """CacheManager 单例测试"""

    def test_singleton_instance(self):
        cm1 = CacheManager()
        cm2 = CacheManager()
        assert cm1 is cm2

    def test_singleton_state_persists(self):
        CacheManager._instance = None
        cm1 = CacheManager()
        cm1.set("test_key", "test_value")
        cm2 = CacheManager()
        assert cm2.get("test_key") == "test_value"

    def test_set_and_get(self):
        CacheManager._instance = None
        cm = CacheManager()
        cm.set("key", "value", ttl=60)
        assert cm.get("key") == "value"


class TestCacheManagerTemp:
    """临时缓存测试"""

    def test_temp_cache(self):
        CacheManager._instance = None
        cm = CacheManager()
        cm.set_temp("temp_key", "temp_value")
        assert cm.get_temp("temp_key") == "temp_value"

    def test_temp_cache_delete(self):
        CacheManager._instance = None
        cm = CacheManager()
        cm.set_temp("tk", "tv")
        cm.delete("tk")
        assert cm.get_temp("tk") is None


class TestCacheManagerDelete:
    """删除操作测试"""

    def test_delete_removes_from_both(self):
        CacheManager._instance = None
        cm = CacheManager()
        cm.set("k1", "v1", ttl=60)
        cm.set_temp("k2", "v2")
        assert cm.get("k1") == "v1"
        assert cm.get_temp("k2") == "v2"
        cm.delete("k1")
        assert cm.get("k1") is None
        assert cm.get_temp("k2") == "v2"  # 不影响 temp


class TestCacheManagerClear:
    """清空操作测试"""

    def test_clear_removes_all(self):
        CacheManager._instance = None
        cm = CacheManager()
        cm.set("k1", "v1", ttl=60)
        cm.set_temp("k2", "v2")
        cm.clear()
        assert cm.size() == 0

    def test_size_after_operations(self):
        CacheManager._instance = None
        cm = CacheManager()
        assert cm.size() == 0
        cm.set("k1", "v1")
        cm.set_temp("k2", "v2")
        assert cm.size() == 2


# ====================== 5. @cache 装饰器 ======================

class TestCacheDecorator:
    """@cache 装饰器测试"""

    def test_caches_result(self):
        call_count = [0]

        @cache(ttl=60)
        def compute(x):
            call_count[0] += 1
            return x * x

        assert compute(4) == 16
        assert call_count[0] == 1
        # 第二次调用应走缓存
        assert compute(4) == 16
        assert call_count[0] == 1

    def test_different_args_different_cache(self):
        call_count = [0]

        @cache(ttl=60)
        def compute(x):
            call_count[0] += 1
            return x * x

        assert compute(4) == 16
        assert compute(5) == 25
        assert call_count[0] == 2  # 两个不同的参数

    def test_temp_cache_mode(self):
        """ttl=0 应使用临时缓存"""
        call_count = [0]

        @cache(ttl=0)
        def get_data():
            call_count[0] += 1
            return "data"

        assert get_data() == "data"
        assert call_count[0] == 1
        assert get_data() == "data"
        assert call_count[0] == 1  # 走缓存


class TestCacheDecoratorEdge:
    """@cache 装饰器边界测试"""

    def test_with_kwargs(self):
        call_count = [0]

        @cache(ttl=60)
        def compute(a, b=1):
            call_count[0] += 1
            return a + b

        assert compute(1, b=2) == 3
        assert call_count[0] == 1
        assert compute(1, b=2) == 3
        assert call_count[0] == 1  # 走缓存
        assert compute(1, b=3) == 4
        assert call_count[0] == 2  # 不同参数

    def test_string_args(self):
        call_count = [0]

        @cache(ttl=60)
        def greet(name):
            call_count[0] += 1
            return f"Hello, {name}!"

        assert greet("World") == "Hello, World!"
        assert call_count[0] == 1
        assert greet("World") == "Hello, World!"
        assert call_count[0] == 1

    def test_decorator_survives_singleton_reset(self):
        """GUARD（跨测试污染根因）：@cache 装饰器必须在每次调用时取「当前」单例，
        不能攥着装饰期捕获的旧实例。否则某测试 autouse fixture 把
        ``CacheManager._instance`` 置 None 后，temp_db.clear() 清掉的是新单例，
        旧缓存永不失效 → 全量跑 test_device_tab_ui 出现 rowCount=0 的假失败。"""
        call_count = [0]

        @cache(ttl=120)
        def cached_fn(x):
            call_count[0] += 1
            return x * 2

        assert cached_fn(5) == 10       # 首次执行
        assert call_count[0] == 1
        # 模拟 test_cache_manager.py 的 autouse fixture 把单例置空
        CacheManager._instance = None
        # 修复后：装饰器取「当前」新单例（空缓存），应重新执行
        assert cached_fn(5) == 10
        assert call_count[0] == 2
