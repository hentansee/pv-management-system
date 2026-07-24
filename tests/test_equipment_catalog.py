"""equipment_catalog 统一设备目录服务测试（Phase 2 从光伏管理系统提取的选型联动）"""

from services.equipment_catalog import (
    get_panel_presets, get_inverter_presets, auto_fill_fields,
    format_panel_display, format_inverter_display,
)


def _reset_loader_and_seed(temp_db):
    from services.device_service import DeviceSpecLoader
    from db import specs as specs_mod
    specs_mod.ensure_pv_specs_loaded()
    DeviceSpecLoader._instance = None  # 清空缓存，强制从当前(temp)DB 重载


def test_panel_presets_loaded(temp_db):
    _reset_loader_and_seed(temp_db)
    presets = get_panel_presets()
    assert len(presets) > 0
    p = presets[0]
    assert {"manufacturer", "model", "power", "length", "width",
            "voc", "isc", "vmp", "imp"} <= set(p.keys())


def test_inverter_presets_loaded(temp_db):
    _reset_loader_and_seed(temp_db)
    invs = get_inverter_presets()
    assert len(invs) > 0
    inv = invs[0]
    assert {"code", "brand", "model", "rated_power", "max_dc_voltage",
            "mppt_count", "efficiency"} <= set(inv.keys())


def test_format_displays(temp_db):
    _reset_loader_and_seed(temp_db)
    p = get_panel_presets()[0]
    assert format_panel_display(p) == f"{p['manufacturer']} {p['model']} ({p['power']}W)"
    inv = get_inverter_presets()[0]
    assert format_inverter_display(inv) == f"{inv['brand']} {inv['model']} ({inv['rated_power']}kW)"


def test_format_panel_display_invalid():
    # 非法输入（非 dict）回退为 str(panel)，不抛异常
    assert format_panel_display("not_a_dict") == "not_a_dict"


def test_auto_fill_panel(temp_db):
    _reset_loader_and_seed(temp_db)
    p = get_panel_presets()[0]
    fill = auto_fill_fields("pv_module", p["model"])
    assert fill.get("功率(W)") == p["power"]
    assert "开路电压(V)" in fill
    assert "尺寸(长×宽 mm)" in fill


def test_auto_fill_inverter(temp_db):
    _reset_loader_and_seed(temp_db)
    inv = get_inverter_presets()[0]
    fill = auto_fill_fields("inverter", inv["model"])
    assert fill.get("额定功率(kW)") == inv["rated_power"]
    assert fill.get("MPPT数量") == inv["mppt_count"]
    assert "效率(%)" in fill


def test_auto_fill_matches_by_display_text(temp_db):
    _reset_loader_and_seed(temp_db)
    inv = get_inverter_presets()[0]
    fill = auto_fill_fields("inverter", format_inverter_display(inv))
    assert fill.get("额定功率(kW)") == inv["rated_power"]


def test_auto_fill_no_match():
    assert auto_fill_fields("pv_module", "不存在的型号XYZ") == {}
    assert auto_fill_fields("unknown_category", "x") == {}
