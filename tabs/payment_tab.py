"""付款管理 Tab — 兼容导入层。

Phase 2.4: 实际实现已拆分到 tabs.payment 子包（Mixin 模式）。
原 PaymentTab / PaymentDialog / IntermediaryPaymentDialog / MiscPaymentDialog
仍可从本模块导入，保证向后兼容。
"""

from __future__ import annotations

from PySide6.QtWidgets import QWidget, QVBoxLayout, QTabWidget, QPushButton

from tabs.base_tab import BaseTab
from event_bus import EventBus

from tabs.payment.engineering_payment import EngineeringPaymentMixin
from tabs.payment.intermediary_payment import IntermediaryPaymentMixin
from tabs.payment.misc_payment import MiscPaymentMixin
from tabs.payment.dialogs import (
    PaymentDialog,
    IntermediaryPaymentDialog,
    MiscPaymentDialog,
)

__all__ = [
    "PaymentTab",
    "PaymentDialog",
    "IntermediaryPaymentDialog",
    "MiscPaymentDialog",
]


class PaymentTab(
    EngineeringPaymentMixin,
    IntermediaryPaymentMixin,
    MiscPaymentMixin,
    BaseTab,
):
    """付款管理主 Tab — 聚合工程/居间人/杂项三个子 Tab。

    通过 Mixin 模式将三个子模块的方法注入本类，保持原始 API 不变。
    """

    def __init__(self, parent=None):
        super().__init__(parent=parent)

    def init_ui(self):
        root_w = QWidget()
        root_vbox = QVBoxLayout(self)
        root_vbox.setContentsMargins(8, 8, 8, 8)

        self.payment_tabs = QTabWidget()
        self.payment_tabs.addTab(
            self._build_engineering_payment_tab(),
            "\U0001f3d7\ufe0f 工程付款",
        )
        self.payment_tabs.addTab(
            self._build_intermediary_payment_tab(),
            "\U0001f91d 居间人付款",
        )
        self.payment_tabs.addTab(
            self._build_misc_payment_tab(),
            "\U0001f4cb 杂项付款",
        )

        root_vbox.addWidget(self.payment_tabs)

    # ── 跨 Tab 公共方法 ──────────────────────────────────────────────

    def set_project(self, project):
        self.project = project
        self.load_data()

    def load_data(self):
        self.load_payment_data()
        self.load_inter_payment_data()
        self.load_misc_payment_data()

    def save_data(self):
        self.save_payment_info()
        self.save_inter_payment_info()
        self.save_misc_payment_info()

    def _save_data(self):
        EventBus.instance().save_data_requested.emit()

    def clear(self):
        """切换项目时清空所有付款表单"""
        self._clear_engineering_payment()
        self._clear_intermediary_payment()
        self._clear_misc_payment()
