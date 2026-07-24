"""
ProfitTab.save_data 落库回归测试（P1-①：修复收益参数永不持久化）。

验证：
1. save_data 把 UI 控件值写入 project.profit_data。
2. save_data 末尾 emit EventBus.save_data_requested（触发 main 全局落库）。

注意：
- ProfitTab.set_project → load_data → calculate_profit → save_data 会形成一次 emit，
  因此 helper 在 set_project 后 reset_mock，只断言后续显式 save_data 的 emit。
- calculate_profit 在 kw<=0 时会弹模态警告框（show_warning_message，会阻塞测试），
  故测试项目必须设 kw>0。
- EventBus.instance 是 classmethod，且 profit_tab 用 `from event_bus import EventBus`
  持有同一类对象，用 monkeypatch 替换 instance 即可正确拦截 emit。
"""
import pytest
from unittest.mock import MagicMock
from models import Project


@pytest.fixture
def patched_bus(qapp, monkeypatch):
    import event_bus
    bus = MagicMock()
    monkeypatch.setattr(event_bus.EventBus, "instance", lambda: bus)
    return bus


def _make_profit_tab(qapp, patched_bus):
    from tabs.profit_tab import ProfitTab
    tab = ProfitTab(parent=None)
    proj = Project(name="收益测试项目", type="户用光伏")
    proj.kw = 100.0  # 避免 calculate_profit 弹模态警告框阻塞
    tab.set_project(proj)
    # set_project 触发 load_data → calculate_profit → save_data → emit 一次（既有行为）
    # 清零，便于单独断言后续显式 save_data 的 emit
    patched_bus.save_data_requested.emit.reset_mock()
    return tab, proj


def test_save_data_sets_profit_data(qapp, patched_bus):
    """save_data 把控件值写入 project.profit_data"""
    tab, proj = _make_profit_tab(qapp, patched_bus)
    # 控件取值范围：sun(QSpinBox 800~1600 年等效日照h)、invest(0~9999)、maintain(0~10)
    tab.sun.setValue(1100)
    tab.invest.setValue(1234.0)
    tab.maintain.setValue(2.0)
    tab.project_years.setCurrentText("25")

    tab.save_data()

    assert proj.profit_data["sun_hours"] == 1100
    assert proj.profit_data["invest"] == 1234.0
    assert proj.profit_data["maintain"] == 2.0
    assert proj.profit_data["project_years"] == 25


def test_save_data_emits_save_data_requested(qapp, patched_bus):
    """save_data 末尾必须 emit save_data_requested，否则重载即丢（P1 核心）"""
    tab, proj = _make_profit_tab(qapp, patched_bus)
    tab.sun.setValue(1300)

    tab.save_data()

    patched_bus.save_data_requested.emit.assert_called_once()


def test_save_data_no_emit_when_no_project(qapp, patched_bus):
    """无项目时不 emit（防御：避免空保存）"""
    from tabs.profit_tab import ProfitTab
    tab = ProfitTab(parent=None)
    tab.set_project(None)

    tab.save_data()

    patched_bus.save_data_requested.emit.assert_not_called()
