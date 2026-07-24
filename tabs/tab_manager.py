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

# Tab 配置表：[(name, label, module_path, class_name), ...]
# 单一数据源，运行时派生 _TAB_NAMES / _TAB_LABELS / _TAB_REGISTRY
_TAB_CONFIG = [
    ('overview',  "🌐 全局概览", 'tabs.overview_tab', 'OverviewTab'),
    ('kanban',    "🗂️ 项目看板", 'tabs.kanban_tab', 'KanbanTab'),
    ('project',   "📌 项目信息", 'tabs.project_tab', 'ProjectTab'),
    ('tankan',    "🔍 踏勘信息", 'tabs.tankan_tab', 'TankanTab'),
    ('files',     "📁 资料管理", 'tabs.file_tab', 'FileTab'),
    ('device',    "📋 物料清单", 'tabs.device_tab', 'DeviceTab'),
    ('profit',    "💰 收益测算", 'tabs.profit_tab', 'ProfitTab'),
    ('payment',   "🏗️ 项目付款", 'tabs.payment_tab', 'PaymentTab'),
    ('inventory', "📦 总库存",   'tabs.inventory_tab', 'InventoryTab'),
    ('cost',      "💵 成本总览", 'tabs.cost_tab', 'CostTab'),
]

_TAB_NAMES: list = [t[0] for t in _TAB_CONFIG]
_TAB_LABELS: list = [t[1] for t in _TAB_CONFIG]
_TAB_REGISTRY: dict = {t[0]: (t[2], t[3]) for t in _TAB_CONFIG}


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
        self._last_index: Optional[int] = None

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
        # 切走前先保存上一个可见 Tab 的未保存编辑（P1 止血：避免静默丢弃）
        self._save_previous_tab(index)
        tab_name = _TAB_NAMES[index]
        if tab_name not in self._loaded and not self._is_loading:
            self._load_tab(tab_name, index)
        if self._main.current_project and self._instances.get(tab_name):
            self._instances[tab_name].set_project(self._main.current_project)
        self._last_index = index

    def _save_tab_at(self, index: Optional[int]) -> None:
        """保存指定索引处 Tab 的编辑（防御性：契约缺失/异常都不影响调用方）。

        契约：任何实现 ITab.save_data 的 Tab 都应在此时把内存改动落到项目对象；
        落库由 Tab 自身 emit save_data_requested 触发（见 profit_tab）。
        """
        if index is None or not (0 <= index < len(_TAB_NAMES)):
            return
        tab = self._instances.get(_TAB_NAMES[index])
        if tab is not None and hasattr(tab, 'save_data'):
            try:
                tab.save_data()
            except Exception as e:  # 保存失败不应阻断 UI 切换/切项目
                logger.error(f"保存 Tab({_TAB_NAMES[index]})失败: {e}", exc_info=True)

    def _save_previous_tab(self, new_index: int) -> None:
        """Tab 切换时保存上一个可见 Tab（prev != new 才保存，避免重复保存自身）"""
        prev = self._last_index
        if prev is None or prev == new_index:
            return
        self._save_tab_at(prev)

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
            self._instances[tab_name] = tab_class(parent=self._main)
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
        # 切项目前先保存当前可见 Tab 的编辑（P1 止血：避免未保存编辑被新项目覆盖）
        # 注意：此处必须直接保存当前可见 Tab，不能用 _save_previous_tab（其守卫
        # prev==new 会把自己抵消掉，导致切项目不保存）。
        self._save_tab_at(self._last_index)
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
