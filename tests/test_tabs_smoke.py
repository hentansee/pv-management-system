"""UI smoke 测试 — 验证所有 BaseTab 子类能安全完成生命周期（F7 护栏）。

聚焦"真会崩的集成点"：
- 实例化（含 BaseTab 初始化顺序：super().__init__() 内部触发 set_project→load_data）
- 绑定项目 set_project → load_data
- 保存契约 save_data

不测试内部细节（那是 pass-through 测试，mattpocock 反对），只验证"不抛异常"的不变量。
该护栏用于在后续结构收口（F1/F2/F3）时防止破坏 Tab 生命周期契约。
"""

import pytest
from unittest.mock import MagicMock

TAB_SPECS = [
    ("tabs.profit_tab", "ProfitTab"),
    ("tabs.dashboard_tab", "DashboardTab"),
    ("tabs.payment_tab", "PaymentTab"),
    ("tabs.cost_tab", "CostTab"),
    ("tabs.project_tab", "ProjectTab"),
    ("tabs.device_tab", "DeviceTab"),
    ("tabs.tankan_tab", "TankanTab"),
    ("tabs.kanban_tab", "KanbanTab"),
    ("tabs.inventory_tab", "InventoryTab"),
    ("tabs.overview_tab", "OverviewTab"),
    ("tabs.file_tab._main", "FileTab"),
]


@pytest.fixture
def isolated_bus(monkeypatch):
    """隔离 EventBus 单例，避免信号连接/emit 副作用干扰 smoke 测试。

    注意：profit_tab 等用 `from event_bus import EventBus` 持有类对象，
    故必须 monkeypatch 类方法 `EventBus.instance`，而非 patch 模块属性。
    """
    import event_bus
    mock = MagicMock()
    monkeypatch.setattr(event_bus.EventBus, "instance", lambda: mock)
    return mock


@pytest.mark.parametrize("mod,cls", TAB_SPECS)
def test_tab_lifecycle(qapp, no_message_box, sample_project, isolated_bus, mod, cls):
    """Tab 必须能：实例化 → set_project → save_data，全程不抛异常。"""
    module = __import__(mod, fromlist=[cls])
    klass = getattr(module, cls)
    tab = klass(parent=None)            # 实例化（含 BaseTab 生命周期）
    tab.set_project(sample_project)     # 绑定项目 → load_data
    tab.save_data()                     # 保存契约
