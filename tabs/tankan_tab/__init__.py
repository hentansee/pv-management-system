"""踏勘 Tab — 入口文件。

Phase 2.6: 拆分到以下 Mixin 模块：
- huyong_mixin.py: 户用模式
- gongshang_mixin.py: 工商业模式
- calculations.py: 纯函数计算
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QFrame,
    QRadioButton, QGroupBox, QLabel, QPushButton,
)
from PySide6.QtCore import Qt
from tabs.base_tab import BaseTab
from utils import show_warning_message, show_success_message
from event_bus import EventBus
from tabs.tankan_tab.huyong_mixin import HuyongMixin
from tabs.tankan_tab.gongshang_mixin import GongshangMixin


class TankanTab(HuyongMixin, GongshangMixin, BaseTab):
    """踏勘管理 Tab — 组合户用/工商业模式。"""

    def __init__(self, parent=None):
        super().__init__(parent=parent)

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        layout.addWidget(scroll)

        w = QWidget()
        main_layout = QVBoxLayout(w)
        scroll.setWidget(w)

        # 类型选择
        gb_type = QGroupBox("踏勘类型")
        type_layout = QHBoxLayout(gb_type)
        self.radio_huyong = QRadioButton("🏠 户用")
        self.radio_gongshang = QRadioButton("🏭 工商业")
        self.radio_huyong.setChecked(True)
        type_layout.addWidget(self.radio_huyong)
        type_layout.addWidget(self.radio_gongshang)
        type_layout.addStretch()

        self.huyong_widget = self._build_huyong_widget()
        self.gongshang_widget = self._build_gongshang_widget()

        self.btn_save_tankan = QPushButton("💾 保存踏勘信息")
        self.btn_save_tankan.setShortcut("Ctrl+Shift+S")

        main_layout.addWidget(gb_type)
        main_layout.addWidget(self.huyong_widget)
        main_layout.addWidget(self.gongshang_widget)
        main_layout.addWidget(self.btn_save_tankan)

        self._update_tankan_mode()

        self.radio_huyong.toggled.connect(self._update_tankan_mode)
        self.site_shape.currentTextChanged.connect(self._update_site_shape)
        self.btn_start_calc.clicked.connect(self._calc_commercial_with_layout)
        self.btn_clear_calc.clicked.connect(self._clear_commercial)
        self.btn_save_tankan.clicked.connect(self.save_tankan_info)

    # ── 模式切换 ─────────────────────────────────────────────────────

    def _update_tankan_mode(self):
        is_huyong = self.radio_huyong.isChecked()
        self.huyong_widget.setVisible(is_huyong)
        self.gongshang_widget.setVisible(not is_huyong)

    # ── 数据存取 ─────────────────────────────────────────────────────

    def save_tankan_info(self):
        if not self.project:
            show_warning_message(self, "选择项目", "请先选择项目！")
            return

        t = self.project.tankan
        t.survey_type = "户用" if self.radio_huyong.isChecked() else "工商业"
        t.survey_note = ""

        if t.survey_type == "户用":
            self._save_huyong_data(t)
        else:
            self._save_gongshang_data()

        bus = EventBus.instance()
        bus.save_data_requested.emit()
        show_success_message(self, "保存成功", "踏勘信息保存成功！")
        bus.sync_device_from_tankan.emit(True)

    def load_data(self):
        if not self.project:
            return
        t = self.project.tankan

        project_type = self.project.type
        if project_type == "工商业光伏":
            self.radio_gongshang.setChecked(True)
            t.survey_type = "工商业"
        else:
            self.radio_huyong.setChecked(True)
            t.survey_type = "户用"

        self._update_tankan_mode()

        if t.survey_type == "户用":
            self._load_huyong_data(t)
        else:
            self._load_gongshang_data()

    def set_project(self, project):
        self.project = project
        self.load_data()

    def update_mode(self):
        """公共接口：切换踏勘模式（供 EventBus 等外部调用）"""
        self._update_tankan_mode()

    def save_data(self):
        pass

    def clear(self):
        self._clear_huyong_fields()
        self._clear_commercial()
