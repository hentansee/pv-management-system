"""付款相关对话框：PaymentDialog / IntermediaryPaymentDialog / MiscPaymentDialog。

从 payment_tab.py 拆分（Phase 2.4）。
"""

from __future__ import annotations

__all__ = ["PaymentDialog", "IntermediaryPaymentDialog", "MiscPaymentDialog"]

from PySide6.QtWidgets import (
    QDialog, QFormLayout, QHBoxLayout, QLineEdit, QDoubleSpinBox,
    QComboBox, QPushButton, QMessageBox, QDateEdit,
)
from PySide6.QtCore import QDate

from db import get_expense_types, add_expense_type


def _parse_date(date_str):
    """将 yyyy-MM-dd 字符串转换为 QDate（不兼容则返回今天）"""
    if date_str:
        parts = date_str.split("-")
        if len(parts) == 3:
            return QDate(int(parts[0]), int(parts[1]), int(parts[2]))
    return QDate.currentDate()


class PaymentDialog(QDialog):
    """工程付款批次编辑对话框。"""

    def __init__(self, total_amount, record=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("付款批次编辑")
        self.setMinimumWidth(400)
        self.total_amount = total_amount
        self.record = record or {}

        layout = QFormLayout(self)

        self.batch_name = QLineEdit()
        self.batch_name.setText(self.record.get("batch_name", ""))
        layout.addRow("付款批次名称", self.batch_name)

        self.ratio = QDoubleSpinBox()
        self.ratio.setRange(0, 100)
        self.ratio.setDecimals(2)
        self.ratio.setValue(self.record.get("ratio", 0))
        layout.addRow("支付比例(%)", self.ratio)

        self.paid_amount = QDoubleSpinBox()
        self.paid_amount.setRange(0, 99999999)
        self.paid_amount.setDecimals(2)
        self.paid_amount.setValue(self.record.get("paid_amount", 0))
        layout.addRow("实际付款金额(元)", self.paid_amount)

        self.pay_date = QDateEdit()
        self.pay_date.setCalendarPopup(True)
        self.pay_date.setDisplayFormat("yyyy-MM-dd")
        self.pay_date.setDate(_parse_date(self.record.get("pay_date", "")))
        layout.addRow("付款日期", self.pay_date)

        self.remark = QLineEdit()
        self.remark.setText(self.record.get("remark", ""))
        layout.addRow("备注", self.remark)

        btn_layout = QHBoxLayout()
        btn_ok = QPushButton("确定")
        btn_cancel = QPushButton("取消")
        btn_ok.clicked.connect(self._validate_and_accept)
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addStretch()
        btn_layout.addWidget(btn_ok)
        btn_layout.addWidget(btn_cancel)
        layout.addRow(btn_layout)

    def _validate_and_accept(self):
        """输入校验：批次名称非空、金额≥0、比例范围"""
        if not self.batch_name.text().strip():
            QMessageBox.warning(self, "校验失败", "付款批次名称不能为空")
            return
        if self.paid_amount.value() < 0:
            QMessageBox.warning(self, "校验失败", "付款金额不能为负数")
            return
        if self.ratio.value() < 0 or self.ratio.value() > 100:
            QMessageBox.warning(self, "校验失败", "支付比例必须在 0-100% 之间")
            return
        self.accept()

    def get_data(self):
        return {
            "batch_name": self.batch_name.text(),
            "ratio": self.ratio.value(),
            "paid_amount": self.paid_amount.value(),
            "pay_date": self.pay_date.text(),
            "remark": self.remark.text(),
        }


class IntermediaryPaymentDialog(PaymentDialog):
    """居间人付款批次编辑对话框——与工程付款对话框字段相同。"""

    pass


class MiscPaymentDialog(QDialog):
    """杂项付款编辑对话框——费用类型从数据库读取，支持随时添加新类型。"""

    def __init__(self, record=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("杂项付款编辑")
        self.setMinimumWidth(420)
        self.record = record or {}

        layout = QFormLayout(self)

        # 费用类型：可编辑下拉框 + 添加按钮
        type_layout = QHBoxLayout()
        self.expense_type = QComboBox()
        self.expense_type.setEditable(True)
        self.expense_type.setInsertPolicy(QComboBox.NoInsert)
        self._load_expense_types()
        if self.record.get("expense_type"):
            idx = self.expense_type.findText(self.record["expense_type"])
            if idx >= 0:
                self.expense_type.setCurrentIndex(idx)
            else:
                self.expense_type.setEditText(self.record["expense_type"])
        type_layout.addWidget(self.expense_type, 1)

        btn_add_type = QPushButton("+ 新增")
        btn_add_type.setFixedWidth(70)
        btn_add_type.clicked.connect(self._on_add_expense_type)
        type_layout.addWidget(btn_add_type)
        layout.addRow("费用类型", type_layout)

        self.amount = QDoubleSpinBox()
        self.amount.setRange(0, 9999999)
        self.amount.setDecimals(2)
        self.amount.setValue(self.record.get("amount", 0))
        layout.addRow("付款金额(元)", self.amount)

        self.pay_date = QDateEdit()
        self.pay_date.setCalendarPopup(True)
        self.pay_date.setDisplayFormat("yyyy-MM-dd")
        self.pay_date.setDate(_parse_date(self.record.get("pay_date", "")))
        layout.addRow("付款日期", self.pay_date)

        self.remark = QLineEdit()
        self.remark.setText(self.record.get("remark", ""))
        layout.addRow("备注", self.remark)

        btn_layout = QHBoxLayout()
        btn_ok = QPushButton("确定")
        btn_cancel = QPushButton("取消")
        btn_ok.clicked.connect(self._validate_and_accept)
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addStretch()
        btn_layout.addWidget(btn_ok)
        btn_layout.addWidget(btn_cancel)
        layout.addRow(btn_layout)

    def _validate_and_accept(self):
        """输入校验：金额≥0"""
        if self.amount.value() < 0:
            QMessageBox.warning(self, "校验失败", "付款金额不能为负数")
            return
        self.accept()

    def _load_expense_types(self):
        """从数据库加载费用类型列表"""
        self.expense_type.clear()
        types = get_expense_types()
        self.expense_type.addItems(types)

    def _on_add_expense_type(self):
        """添加新的费用类型并刷新下拉框"""
        text = self.expense_type.currentText().strip()
        if not text:
            QMessageBox.warning(self, "提示", "请输入费用类型名称")
            return
        if add_expense_type(text):
            self._load_expense_types()
            idx = self.expense_type.findText(text)
            if idx >= 0:
                self.expense_type.setCurrentIndex(idx)
        else:
            QMessageBox.warning(self, "提示", "该费用类型已存在")

    def get_data(self):
        return {
            "expense_type": self.expense_type.currentText(),
            "amount": self.amount.value(),
            "pay_date": self.pay_date.text(),
            "remark": self.remark.text(),
        }
