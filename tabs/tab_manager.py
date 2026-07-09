"""
Tab 懒加载管理器 — 从 main.py PVAllInOne 拆分

职责：
- 管理 10 个业务 Tab 的懒加载生命周期
- 按需动态导入 Tab 类并挂载到 QTabWidget
- 切换 Tab 时自动刷新项目数据
"""
import importlib
import logging
from typing import Dict, Set, Optional, Any

from PySide6.QtWidgets import QWidget, QTabWidget

logger = logging.getLogger(__name__)

# Tab 注册表：(模块路径, 类名)
_TAB_REGISTRY: Dict[str, tuple] = {
    'dashboard': ('tabs.dashboard_tab', 'DashboardTab'),
    'project': ('tabs.project_tab', 'ProjectTab'),
    'tankan': ('tabs.tankan_tab', 'TankanTab'),
    'files': ('tabs.file_tab', 'FileTab'),
    'device': ('tabs.device_tab', 'DeviceTab'),
    'profit': ('tabs.profit_tab', 'ProfitTab'),
    'payment': ('tabs.payment_tab', 'PaymentTab'),
    'report': ('tabs.report_tab', 'ReportTab'),
    'inventory': ('tabs.inventory_tab', 'InventoryTab'),
    'cost': ('tabs.cost_tab', 'CostTab'),
}

_TAB_NAMES = ['dashboard', 'project', 'tankan', 'files', 'device',
              'profit', 'payment', 'report', 'inventory', 'cost']

_TAB_LABELS = [
    "📊 数据看板", "📌 项目信息", "🔍 踏勘信息", "📁 资料管理",
    "📋 物料清单", "💰 收益测算", "🏗️ 项目付款", "📄 导出报告",
    "📦 总库存", "💵 成本总览",
]


class TabManager:
    """Tab 懒加载管理器

    用法:
        tab_mgr = TabManager(main_window)
        tab_widget = tab_mgr.setup()  # 创建 QTabWidget
        tab_mgr.on_project_changed(project)  # 切换项目时
    """

    def __init__(self, main_window: Any):
        self._main = main_window
        self._tab_widget: Optional[QTabWidget] = None
        self._instances: Dict[str, Optional[QWidget]] = {
            name: None for name in _TAB_NAMES
        }
        self._loaded: Set[str] = set()
        self._is_loading = False

    @property
    def tab_widget(self) -> QTabWidget:
        assert self._tab_widget is not None, "TabManager.setup() 必须优先调用"
        return self._tab_widget

    @property
    def instances(self) -> Dict[str, Optional[QWidget]]:
        return self._instances

    def setup(self) -> QTabWidget:
        """创建并返回 QTabWidget（占位 Tab + 懒加载事件绑定）"""
        self._tab_widget = QTabWidget()
        self._tab_widget.currentChanged.connect(self._on_tab_changed)
        for label in _TAB_LABELS:
            self._tab_widget.addTab(QWidget(), label)
        return self._tab_widget

    def _on_tab_changed(self, index: int) -> None:
        """Tab 切换事件：懒加载 + 刷新项目数据"""
        if index < 0 or index >= len(_TAB_NAMES):
            return
        tab_name = _TAB_NAMES[index]
        if tab_name not in self._loaded and not self._is_loading:
            self._load_tab(tab_name, index)
        if self._main.current_project and self._instances.get(tab_name):
            self._instances[tab_name].set_project(self._main.current_project)

    def _load_tab(self, tab_name: str, index: int) -> None:
        """动态加载指定 Tab"""
        entry = _TAB_REGISTRY.get(tab_name)
        if not entry:
            return
        module_path, class_name = entry
        module = importlib.import_module(module_path)
        tab_class = getattr(module, class_name)
        if self._instances[tab_name] is not None:
            return
        self._is_loading = True
        try:
            self._instances[tab_name] = tab_class(self._main)
            tab_text = self._tab_widget.tabText(index)
            self._tab_widget.blockSignals(True)
            self._tab_widget.removeTab(index)
            self._tab_widget.insertTab(index, self._instances[tab_name], tab_text)
            self._tab_widget.setCurrentIndex(index)
            self._tab_widget.blockSignals(False)
            self._loaded.add(tab_name)
        finally:
            self._is_loading = False

    def on_project_changed(self, project) -> None:
        """切换当前项目时刷新所有已加载 Tab"""
        for tab in self._instances.values():
            if tab:
                tab.set_project(project)

    def on_project_cleared(self) -> None:
        """项目清空（删除/未选中）"""
        for tab in self._instances.values():
            if tab:
                tab.clear()

    def get_instance(self, tab_name: str):
        """获取已加载的 Tab 实例"""
        return self._instances.get(tab_name)
