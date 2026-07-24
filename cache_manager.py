import time
from collections import OrderedDict
from typing import Any, Dict, Optional, Callable


class LRUCache:
    """
    LRU（最近最少使用）缓存实现
    当缓存达到最大容量时，自动淘汰最久未使用的条目
    """
    
    def __init__(self, max_size: int = 128):
        """
        初始化LRU缓存
        :param max_size: 最大缓存条目数，默认128
        """
        self._cache: OrderedDict[str, tuple] = OrderedDict()
        self._max_size = max_size
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存值，不存在或过期返回None"""
        if key not in self._cache:
            return None
        
        value, expire_time = self._cache[key]
        
        if expire_time > 0 and time.time() >= expire_time:
            del self._cache[key]
            return None
        
        self._cache.move_to_end(key)
        return value
    
    def set(self, key: str, value: Any, ttl: int = 0) -> None:
        """
        设置缓存值
        :param key: 缓存键
        :param value: 缓存值
        :param ttl: 过期时间（秒），0表示永不过期
        """
        if self._max_size <= 0:
            return  # max_size<=0 时不缓存
        if key in self._cache:
            del self._cache[key]
        elif len(self._cache) >= self._max_size:
            self._cache.popitem(last=False)
        
        expire_time = time.time() + ttl if ttl > 0 else 0
        self._cache[key] = (value, expire_time)
    
    def delete(self, key: str) -> None:
        """删除指定缓存"""
        self._cache.pop(key, None)
    
    def clear(self) -> None:
        """清空所有缓存"""
        self._cache.clear()
    
    def size(self) -> int:
        """返回缓存条目数"""
        return len(self._cache)
    
    def __contains__(self, key: str) -> bool:
        """检查键是否存在"""
        if key not in self._cache:
            return False
        
        value, expire_time = self._cache[key]
        if expire_time > 0 and time.time() >= expire_time:
            del self._cache[key]
            return False
        return True


class CacheManager:
    """
    统一缓存管理器
    支持多种缓存策略：LRU、临时缓存等
    """
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init()
        return cls._instance
    
    def _init(self):
        self._lru_cache = LRUCache(max_size=256)
        self._temp_cache = {}  # 临时缓存，程序退出即失效
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存"""
        return self._lru_cache.get(key)
    
    def set(self, key: str, value: Any, ttl: int = 300) -> None:
        """
        设置缓存
        :param key: 缓存键
        :param value: 缓存值
        :param ttl: 过期时间（秒），默认5分钟
        """
        self._lru_cache.set(key, value, ttl)
    
    def set_temp(self, key: str, value: Any) -> None:
        """设置临时缓存（程序运行期间有效）"""
        self._temp_cache[key] = value
    
    def get_temp(self, key: str) -> Optional[Any]:
        """获取临时缓存"""
        return self._temp_cache.get(key)
    
    def delete(self, key: str) -> None:
        """删除指定缓存"""
        self._lru_cache.delete(key)
        self._temp_cache.pop(key, None)
    
    def clear(self) -> None:
        """清空所有缓存"""
        self._lru_cache.clear()
        self._temp_cache.clear()
    
    def size(self) -> int:
        """返回缓存条目数"""
        return self._lru_cache.size() + len(self._temp_cache)


def cache(ttl: int = 300):
    """
    装饰器：缓存函数返回值

    :param ttl: 缓存过期时间（秒），默认5分钟。
                 传 0 表示使用临时缓存（程序运行期间有效，不过期）。
    """
    def decorator(func: Callable) -> Callable:
        def wrapper(*args, **kwargs):
            # 每次取「当前」单例，而非装饰期捕获的引用。
            # 否则外部（如某测试 autouse fixture）把 CacheManager._instance 置 None 后，
            # 重建的新单例虽被 temp_db.clear() 清空，装饰器手里仍是旧实例，
            # 旧缓存永不失效 → 跨测试缓存污染（见 test_device_tab_ui 全量跑 rowCount=0）。
            cm = CacheManager()
            key_parts = [f"{func.__module__}.{func.__qualname__}"]
            for arg in args:
                key_parts.append(str(arg))
            for k, v in sorted(kwargs.items()):
                key_parts.append(f"{k}={v}")
            cache_key = "_".join(key_parts)

            if ttl > 0:
                cached_value = cm.get(cache_key)
                if cached_value is not None:
                    return cached_value
                result = func(*args, **kwargs)
                cm.set(cache_key, result, ttl)
            else:
                cached_value = cm.get_temp(cache_key)
                if cached_value is not None:
                    return cached_value
                result = func(*args, **kwargs)
                cm.set_temp(cache_key, result)
            return result

        return wrapper
    return decorator