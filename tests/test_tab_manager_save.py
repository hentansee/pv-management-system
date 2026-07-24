"""
TabManager 切换前保存回归测试（P1-②：避免未保存编辑被静默丢弃）。

验证：
1. 切到另一个 Tab 时，上一个可见 Tab 的 save_data 被调用一次。
2. 同一 Tab 重复触发 currentChanged 不误保存。
3. 切项目前保存当前可见 Tab（on_project_changed 路径）。
"""
import pytest
from unittest.mock import MagicMock
from tabs.tab_manager import TabManager


class _FakeTab:
    def __init__(self):
        self.saved = 0
        self.project = None

    def save_data(self):
        self.saved += 1

    def set_project(self, p):
        self.project = p


@pytest.fixture
def mgr(qapp):
    main = MagicMock()
    main.current_project = None
    tm = TabManager(main)
    # 注意：不调用 setup()——setup 给 QTabWidget 加首个占位 tab 会触发
    # currentChanged(0) → _on_tab_changed → _load_tab 实例化真实 Tab（需真实 main
    # 窗口）。本测试只验证 _save_previous_tab 逻辑，预置实例并标记已加载即可，
    # 这样 _on_tab_changed 会跳过 _load_tab，不会触碰 _tab_widget。
    tm._instances['overview'] = _FakeTab()
    tm._instances['kanban'] = _FakeTab()
    tm._loaded = {'overview', 'kanban'}
    return tm


def test_saves_previous_tab_on_switch(mgr):
    """切到 kanban 时，上一个 overview 的 save_data 应被调用一次"""
    mgr._on_tab_changed(0)  # 首次切到 overview，无上一个 tab，不保存
    assert mgr._last_index == 0
    mgr._on_tab_changed(1)  # 切到 kanban，应保存 overview
    assert mgr._instances['overview'].saved == 1
    assert mgr._instances['kanban'].saved == 0  # 刚切到自身未保存


def test_no_save_when_same_tab(mgr):
    """同一 Tab 重复触发 currentChanged 不应误保存"""
    mgr._on_tab_changed(0)
    mgr._on_tab_changed(0)
    assert mgr._instances['overview'].saved == 0


def test_saves_on_project_changed(mgr):
    """切项目前保存当前可见 Tab（on_project_changed 路径）"""
    mgr._on_tab_changed(0)  # 当前可见 overview
    mgr.on_project_changed(MagicMock())  # 切项目
    assert mgr._instances['overview'].saved == 1
