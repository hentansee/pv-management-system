# -*- coding: utf-8 -*-
"""
设备参数服务 — 从 pv_specs 数据库表加载光伏组件/逆变器/线缆数据

提供 DeviceSpecLoader 单例作为统一访问入口，
替代原有 config.py 中的模块级可变列表。
"""
import logging
from typing import List, Dict, Tuple, Optional

from models import PVModule, InverterInfo

logger = logging.getLogger(__name__)


class DeviceSpecLoader:
    """设备参数加载器（单例）

    惰性加载设备型号库，首次访问时从数据库查询并缓存。
    提供细粒度查询方法，避免调用方感知数据库细节。

    用法:
        loader = DeviceSpecLoader()
        modules = loader.get_modules()
        inverters = loader.get_inverters()
        dc_cables, ac_cables = loader.get_all_cables()
    """

    _instance: Optional['DeviceSpecLoader'] = None

    def __new__(cls) -> 'DeviceSpecLoader':
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._loaded = False
        return cls._instance

    def __init__(self) -> None:
        if getattr(self, '_loaded', False):
            return
        self._pv_module_list: List[PVModule] = []
        self._pv_modules_by_brand: Dict[str, list] = {}
        self._inverter_list: List[InverterInfo] = []
        self._inverters_by_brand: Dict[str, list] = {}
        self._dc_cable_list: List[str] = []
        self._ac_cable_list: List[str] = []

    # ── 公开查询方法 ─────────────────────────────────

    def get_modules(self) -> List[PVModule]:
        """获取全部光伏组件列表"""
        self._ensure_loaded()
        return list(self._pv_module_list)

    def get_modules_by_brand(self) -> Dict[str, list]:
        """获取按品牌分组的光伏组件编码列表"""
        self._ensure_loaded()
        return dict(self._pv_modules_by_brand)

    def get_inverters(self) -> List[InverterInfo]:
        """获取全部逆变器列表"""
        self._ensure_loaded()
        return list(self._inverter_list)

    def get_inverters_by_brand(self) -> Dict[str, list]:
        """获取按品牌分组的逆变器编码列表"""
        self._ensure_loaded()
        return dict(self._inverters_by_brand)

    def get_dc_cables(self) -> List[str]:
        """获取直流电缆列表"""
        self._ensure_loaded()
        return list(self._dc_cable_list)

    def get_ac_cables(self) -> List[str]:
        """获取交流电缆列表"""
        self._ensure_loaded()
        return list(self._ac_cable_list)

    def get_all_cables(self) -> Tuple[List[str], List[str]]:
        """获取 (直流电缆列表, 交流电缆列表)"""
        self._ensure_loaded()
        return list(self._dc_cable_list), list(self._ac_cable_list)

    # ── 内部加载 ─────────────────────────────────

    def _ensure_loaded(self) -> None:
        """惰性加载设备型号库"""
        if self._loaded:
            return
        self._loaded = True
        try:
            self._load_modules()
            self._load_inverters()
            self._load_cables()
        except Exception as e:
            logger.warning(f"从数据库加载设备参数失败，使用默认配置: {e}")

    def _load_modules(self) -> None:
        """加载光伏组件"""
        from db import get_pv_specs
        pv_raw = get_pv_specs(category="pv_module")
        for item in pv_raw:
            self._pv_module_list.append(PVModule(
                code=item['id'],
                brand=item['brand'],
                model=item['model'],
                power=item.get('power', 0),
                length=item.get('length', 0),
                width=item.get('width', 0),
                voc=item.get('voc', 0),
                isc=item.get('isc', 0),
                vmp=item.get('vmp', 0),
                imp=item.get('imp', 0),
            ))
        for m in self._pv_module_list:
            self._pv_modules_by_brand.setdefault(m.brand, []).append(m.code)

    def _load_inverters(self) -> None:
        """加载逆变器"""
        from db import get_pv_specs
        inv_raw = get_pv_specs(category="inverter")
        for item in inv_raw:
            inv = InverterInfo(
                code=item['id'],
                brand=item['brand'],
                model=item['model'],
                rated_power=item.get('rated_power', 0),
                max_dc_voltage=item.get('max_dc_voltage', 0),
                mppt_count=item.get('mppt_count', 0),
                efficiency=item.get('efficiency', 0),
            )
            self._inverter_list.append(inv)
            self._inverters_by_brand.setdefault(inv.brand, []).append(inv.code)

    def _load_cables(self) -> None:
        """加载线缆（含内置默认值）"""
        from db import get_pv_specs

        # 内置默认直流电缆（铜线）
        self._dc_cable_list = [
            "4mm²(铜线)", "6mm²(铜线)", "10mm²(铜线)", "16mm²(铜线)",
            "25mm²(铜线)", "35mm²(铜线)", "50mm²(铜线)",
        ]
        # 内置默认交流电缆（铝线）
        self._ac_cable_list = [
            "16mm²(铝线)", "25mm²(铝线)", "35mm²(铝线)", "50mm²(铝线)",
            "70mm²(铝线)", "95mm²(铝线)", "120mm²(铝线)", "150mm²(铝线)",
            "185mm²(铝线)", "240mm²(铝线)", "300mm²(铝线)", "400mm²(铝线)",
        ]

        cable_raw = get_pv_specs(category="cable")
        if cable_raw:
            for c in cable_raw:
                spec_str = f"{c.get('section', '')}({c.get('material', '')}线)"
                if c.get('type') == '直流电缆':
                    self._dc_cable_list.append(spec_str)
                else:
                    self._ac_cable_list.append(spec_str)


# ── 向后兼容的顶层函数 ─────────────────────────────

_loader = DeviceSpecLoader()


def load_pv_module_list() -> List[PVModule]:
    """从数据库加载光伏组件列表（向后兼容）"""
    return _loader.get_modules()


def load_inverter_list() -> List[InverterInfo]:
    """从数据库加载逆变器列表（向后兼容）"""
    return _loader.get_inverters()


def load_cable_lists() -> tuple:
    """从数据库加载线缆列表，返回 (dc_cable_list, ac_cable_list)（向后兼容）"""
    return _loader.get_all_cables()
