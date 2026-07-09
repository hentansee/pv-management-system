"""
事件总线（EventBus）：单例模式，基于 QObject + pyqtSignal，
用于替代 Tab 中通过 self.parent() 回调主窗口的反模式。

用法：
  from event_bus import EventBus
  bus = EventBus.instance()

  # 发送信号
  bus.save_data_requested.emit()

  # 连接信号
  bus.save_data_requested.connect(self.save_data)
"""

from PySide6.QtCore import QObject, Signal


class EventBus(QObject):
    """应用级事件总线单例。负责所有跨模块事件通信。"""

    # ── 状态栏信号 ──
    status_message = Signal(str, int)   # message, timeout_ms (0 = persistent)
    status_clear = Signal()

    # ── 数据持久化信号 ──
    save_data_requested = Signal()
    project_list_refresh_needed = Signal()

    # ── 跨 Tab 协调信号 ──
    sync_device_from_tankan = Signal(bool)   # silent
    update_tankan_mode_needed = Signal()

    # ── 导出信号 ──
    export_statistics_report_requested = Signal()
    # export_type: full_report / pdf_report / zip_archive / profit_report /
    #              projects_excel / design_drawings
    export_requested = Signal(str)

    # ── 缓存信号 ──
    cache_clear_requested = Signal()

    # ── 项目列表变更信号（替代 projects_list 直接属性） ──
    projects_updated = Signal(list)

    # ── 单例管理 ──
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, '_initialized'):
            super().__init__()
            self._initialized = True
            # 项目列表（内部存储，通过 property 访问）
            self._projects_list: list = []

    @property
    def projects_list(self) -> list:
        """项目列表引用（用于 Tab 填充下拉框，不承载状态管理）"""
        return self._projects_list

    @projects_list.setter
    def projects_list(self, value: list):
        self._projects_list = value
        self.projects_updated.emit(value)

    @classmethod
    def instance(cls):
        """获取 EventBus 单例。"""
        return cls()