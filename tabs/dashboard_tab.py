import logging
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton
)
from PySide6.QtCore import QTimer
from tabs.base_tab import BaseTab
from ui.widgets import DashboardWidget
from event_bus import EventBus

logger = logging.getLogger(__name__)

class DashboardTab(BaseTab):
    def __init__(self, parent=None):
        self._cached_projects: list = []  # 必须在 super().__init__() 之前初始化：
        # BaseTab.__init__ 内部会触发 set_project→load_data→_refresh_dashboard 读取该字段
        super().__init__(parent=parent)
        EventBus.instance().projects_updated.connect(self._on_projects_updated)

    def _on_projects_updated(self, projects: list):
        self._cached_projects = projects
        self._refresh_dashboard()
    
    def init_ui(self):
        root = QWidget()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        
        self.dashboard_widget = DashboardWidget()
        self.dashboard_widget.setMinimumHeight(400)
        
        bottom_row = QHBoxLayout()
        btn_export_report = QPushButton("📤 导出统计分析报表")
        btn_export_report.setMinimumHeight(32)
        btn_export_report.setStyleSheet("""
            QPushButton { background-color: #17a2b8; color: white;
                border: none; border-radius: 4px; padding: 6px 16px; font-weight: bold; }
            QPushButton:hover { background-color: #138496; }
        """)
        btn_export_report.clicked.connect(self.on_export_statistics_report)
        bottom_row.addStretch()
        bottom_row.addWidget(btn_export_report)
        
        layout.addWidget(self.dashboard_widget)
        layout.addLayout(bottom_row)
        
        timer = QTimer(self)
        timer.timeout.connect(self._refresh_dashboard)
        timer.start(30000)
        
        QTimer.singleShot(100, self._refresh_dashboard)
    
    def _refresh_dashboard(self):
        inv_stats = (0, 0)
        try:
            from db import get_materials_stats
            stats = get_materials_stats()
            inv_stats = (stats["total_stock"], stats["warn_count"])
        except Exception as e:
            logger.warning(f"获取库存统计数据失败: {e}", exc_info=True)
        
        kw_by_project = {}
        projects = self._cached_projects
        for p in projects:
            if p.device and hasattr(p.device, 'zhiliu_kw') and p.device.zhiliu_kw:
                kw_by_project[p.name] = p.device.zhiliu_kw

        self.dashboard_widget.refresh(projects if projects else [], inv_stats, kw_by_project)
    
    def on_export_statistics_report(self):
        EventBus.instance().export_statistics_report_requested.emit()
    
    def load_data(self):
        self._refresh_dashboard()

    def save_data(self):
        """数据看板为只读视图，无需保存"""
        pass

    def clear(self):
        """清空看板数据"""
        self.dashboard_widget.refresh([], (0, 0), {})