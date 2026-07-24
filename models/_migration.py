"""
付款与踏勘数据迁移辅助函数 — 从 Project.from_dict 中分离的遗留兼容逻辑

职责：
- tankan "commercial" → "sites" 旧格式迁移（旧版 JSON 反序列化兼容）
"""
import logging
from typing import Dict, Any, List

from models.tankan import _make_default_site

logger = logging.getLogger(__name__)


def migrate_commercial_to_sites(tankan_dict: Dict[str, Any], tankan_filtered: Dict[str, Any]) -> None:
    """将旧版 ``commercial`` 字段迁移为 ``sites`` 列表（就地修改 tankan_filtered）。

    旧格式：:
        {"commercial": {"site_shape": "矩形", "site_length": 10, ...}}

    新格式：:
        {"sites": [SiteData(name="场地1", site_shape="矩形", ...)]}

    如果既没有 ``commercial`` 也没有 ``sites``，生成一个默认 ``SiteData("场地1")``。

    Args:
        tankan_dict: 原始踏勘数据 dict（含可能的 ``commercial`` 键）
        tankan_filtered: 已过滤合法字段的踏勘数据 dict，``sites`` 键可能缺失
    """
    if tankan_dict.get("commercial") and "sites" not in tankan_filtered:
        old_commercial = tankan_dict["commercial"]
        if isinstance(old_commercial, dict) and old_commercial.get("site_shape"):
            old_commercial["name"] = "场地1"
            tankan_filtered["sites"] = [old_commercial]
        else:
            tankan_filtered["sites"] = [_make_default_site("场地1")]
    elif "sites" not in tankan_filtered:
        tankan_filtered["sites"] = [_make_default_site("场地1")]
