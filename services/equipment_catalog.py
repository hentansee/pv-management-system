"""
设备参数统一目录服务 — 选型联动引擎

整合光伏管理系统(源)的「设备参数库 + 选型自动填充」能力到光伏智云。
底层复用目标已有的 DeviceSpecLoader（覆盖 pv_specs 表 325+ 真实型号：116 逆变器 / 209 组件），
对外提供统一的查询 + 选型自动填充映射，供各 Tab（踏勘 / 项目信息）复用。

设计原则：
- 纯业务逻辑，不依赖 QWidget。
- 选型联动的「中文标签 → 值」映射集中在 auto_fill_fields()，避免各 UI 各自硬编码字段名。
- 源项目面板/逆变器选型联动的 UI 行为在此沉淀为可单测的纯逻辑。
"""

import logging
from typing import Any, Dict, List, Optional

from services.device_service import DeviceSpecLoader

logger = logging.getLogger(__name__)


def get_panel_presets() -> List[Dict[str, Any]]:
    """组件预设列表（组件选型的唯一数据源）"""
    loader = DeviceSpecLoader()
    presets = []
    for m in loader.get_modules():
        presets.append({
            "manufacturer": m.brand,
            "model": m.code,
            "power": m.power,
            "length": m.length,
            "width": m.width,
            "voc": m.voc,
            "isc": m.isc,
            "vmp": m.vmp,
            "imp": m.imp,
        })
    return presets


def get_inverter_presets() -> List[Dict[str, Any]]:
    """逆变器预设列表（目标库已有 116+ 型号，源项目 UI 此前无选择器，此为目标新增能力）"""
    loader = DeviceSpecLoader()
    presets = []
    for inv in loader.get_inverters():
        presets.append({
            "code": inv.code,
            "brand": inv.brand,
            "model": inv.model,
            "rated_power": inv.rated_power,
            "max_dc_voltage": inv.max_dc_voltage,
            "mppt_count": inv.mppt_count,
            "efficiency": inv.efficiency,
        })
    return presets


def format_panel_display(panel: Dict[str, Any]) -> str:
    """格式化组件显示文本（组件显示的唯一实现）"""
    try:
        return f"{panel['manufacturer']} {panel['model']} ({panel['power']}W)"
    except (KeyError, TypeError) as e:
        logger.warning(f"组件显示格式化失败: {panel} - {e}")
        return str(panel)


def format_inverter_display(inv: Dict[str, Any]) -> str:
    """格式化逆变器显示文本"""
    try:
        return f"{inv['brand']} {inv['model']} ({inv['rated_power']}kW)"
    except (KeyError, TypeError):
        return str(inv)


def auto_fill_fields(category: str, model: str) -> Dict[str, Any]:
    """根据设备类别与型号，返回可用于 UI 自动填充的「中文标签 → 值」映射。

    Args:
        category: 'pv_module' | 'inverter'
        model:    组件 code 或逆变器 code / model / 显示文本（用于匹配预设）
    返回: 未匹配返回空 dict。
    """
    if category == "pv_module":
        for p in get_panel_presets():
            if p["model"] == model or f"{p['manufacturer']} {p['model']}" == model:
                return {
                    "功率(W)": p["power"],
                    "开路电压(V)": p["voc"],
                    "最大功率点电压(V)": p["vmp"],
                    "最大功率点电流(A)": p["imp"],
                    "短路电流(A)": p["isc"],
                    "尺寸(长×宽 mm)": f"{p['length']}×{p['width']}",
                }
    elif category == "inverter":
        for inv in get_inverter_presets():
            if inv["model"] == model or inv["code"] == model or format_inverter_display(inv) == model:
                return {
                    "额定功率(kW)": inv["rated_power"],
                    "最大直流电压(V)": inv["max_dc_voltage"],
                    "MPPT数量": inv["mppt_count"],
                    "效率(%)": inv["efficiency"],
                }
    return {}
