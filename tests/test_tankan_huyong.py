"""
踏勘 Tab — 户用模式设备参数库接入测试。

验证：户用模式此前未接入设备参数库（仅工商业有选型联动），
现补上后，组件/逆变器下拉框应从 pv_specs 填充，且选中触发联动回填。
"""
import pytest
from PySide6.QtWidgets import QApplication

from tabs.tankan_tab import TankanTab
from services.equipment_catalog import get_panel_presets, get_inverter_presets


def _ensure_app():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_huyong_widget_has_device_presets(qtbot):
    """户用控件应接入设备库：组件/逆变器下拉均从 pv_specs 填充（+「其他」占位项）。"""
    _ensure_app()
    tab = TankanTab()
    qtbot.addWidget(tab)

    n_panel = len(get_panel_presets())
    n_inv = len(get_inverter_presets())

    assert tab.hy_panel_model.count() == n_panel + 1, "户用组件型号未从设备库填充"
    assert tab.hy_inverter_model.count() == n_inv + 1, "户用逆变器型号未从设备库填充"


def test_huyong_panel_selection_fills_specs(qtbot):
    """选中真实组件型号应联动回填长/宽/功率，并重算装机容量。"""
    _ensure_app()
    tab = TankanTab()
    qtbot.addWidget(tab)

    presets = get_panel_presets()
    if len(presets) < 2:
        pytest.skip("设备库组件数据不足")

    tab.panel_count.setValue(10)
    tab.hy_panel_model.setCurrentIndex(1)  # 切到真实型号，触发 currentIndexChanged
    p = presets[1]
    assert tab.hy_panel_length.value() == pytest.approx(p["length"] / 1000.0), "选中组件后未回填单块板长度"
    assert tab.hy_panel_width.value() == pytest.approx(p["width"] / 1000.0), "选中组件后未回填单块板宽度"
    assert tab.hy_panel_power.value() == p["power"], "选中组件后未回填单块板容量"
    expected_power = 10 * p["power"] / 1000.0
    assert tab.install_power.value() == pytest.approx(expected_power), "组件型号变更后未自动计算装机容量"


def test_huyong_panel_count_recalc_install_power(qtbot):
    """组件数量变化时应自动根据当前单块板容量重算装机容量。"""
    _ensure_app()
    tab = TankanTab()
    qtbot.addWidget(tab)

    presets = get_panel_presets()
    if len(presets) < 2:
        pytest.skip("设备库组件数据不足")

    tab.hy_panel_model.setCurrentIndex(1)
    power = tab.hy_panel_power.value()
    tab.panel_count.setValue(40)
    assert tab.install_power.value() == pytest.approx(40 * power / 1000.0), "组件数量变化后未自动计算装机容量"


def test_huyong_load_saved_panel_model_by_text(qtbot):
    """加载旧数据时，应依据保存的型号文本定位下拉项并触发联动回填。"""
    _ensure_app()
    tab = TankanTab()
    qtbot.addWidget(tab)

    presets = get_panel_presets()
    if not presets:
        pytest.skip("设备库无组件数据")

    target = presets[0]
    display = f"{target['manufacturer']} {target['model']} ({target['power']}W)"

    class FakeTankan:
        pass
    tankan = FakeTankan()
    for attr, val in [
        ("panel_count", 20),
        ("panel_model", display),
        ("panel_spec", display),
        ("inverter_model", ""),
        ("longitude", ""), ("latitude", ""), ("house_floor", ""), ("house_direction", ""),
        ("have_obstacle", ""), ("roof_type_detail", ""), ("roof_panel_type", ""),
    ]:
        setattr(tankan, attr, val)
    for attr in ["install_area", "panel_length", "panel_width", "panel_power",
                 "inverter_power", "inverter_max_dc_voltage", "inverter_mppt_count",
                 "inverter_efficiency", "install_power", "grid_distance", "roof_length", "roof_width"]:
        setattr(tankan, attr, 0.0)

    tab._load_huyong_data(tankan)
    assert tab.hy_panel_length.value() == pytest.approx(target["length"] / 1000.0), "按文本加载旧型号后未回填长度"
    assert tab.hy_panel_width.value() == pytest.approx(target["width"] / 1000.0), "按文本加载旧型号后未回填宽度"
    assert tab.hy_panel_power.value() == target["power"], "按文本加载旧型号后未回填功率"
    assert tab.install_power.value() == pytest.approx(20 * target["power"] / 1000.0), "加载旧数据后未重算装机容量"


def test_gongshang_panel_selection_unit_mm_to_m(qtbot):
    """工商模式选中组件型号，长宽应把 pv_specs 的 mm 转为 m 显示（与户用对齐）。"""
    _ensure_app()
    tab = TankanTab()
    qtbot.addWidget(tab)

    presets = get_panel_presets()
    if len(presets) < 2:
        pytest.skip("设备库组件数据不足")

    tab._on_panel_model_changed(1)
    p = presets[1]
    assert tab.comm_panel_length.value() == pytest.approx(p["length"] / 1000.0), "工商选中组件后未把 mm 转为 m"
    assert tab.comm_panel_width.value() == pytest.approx(p["width"] / 1000.0), "工商选中组件后宽度未把 mm 转为 m"
    assert tab.comm_panel_power.value() == p["power"], "工商选中组件后未回填单块板容量"


def test_huyong_inverter_selection_fills_specs(qtbot):
    """选中真实逆变器型号应联动回填额定功率。"""
    _ensure_app()
    tab = TankanTab()
    qtbot.addWidget(tab)

    invs = get_inverter_presets()
    if len(invs) < 2:
        pytest.skip("设备库逆变器数据不足")

    tab.hy_inverter_model.setCurrentIndex(1)
    expected = f"{invs[1]['rated_power']} kW"
    assert tab.hy_inv_power_label.text() == expected, "选中逆变器后未回填额定功率"
