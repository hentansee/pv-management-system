"""杂项付款子 Tab — UI 构建与所有相关方法。

从 payment_tab.py 拆分（Phase 2.4）。以 Mixin 形式提供给 PaymentTab。
v2: 读写从 project.misc_payments → project_payments 独立表。
"""
from __future__ import annotations

import os
from typing import Dict, Any, List

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QFrame, QFormLayout,
    QGroupBox, QLabel, QPushButton,
    QHeaderView, QAbstractItemView,
    QFileDialog,
)
from PySide6.QtCore import Qt

from utils import show_warning_message, show_success_message, show_error_message, confirm_action
from tabs.payment.dialogs import MiscPaymentDialog
from ui.widgets import create_standard_table, populate_table
from db import get_payments, add_payment, update_payment, delete_payment

HAS_OPENPYXL = True
try:
    import openpyxl
except ImportError:
    HAS_OPENPYXL = False


class MiscPaymentMixin:
    """杂项付款子 Tab 的 UI 构建与业务逻辑。

    期望宿主类提供：
    - ``self.project`` — 当前项目对象
    - ``self._save_data()`` — 触发持久化保存
    """

    def _assert_host_contract(self):
        """运行时检查宿主是否满足 Mixin 契约。"""
        assert hasattr(self, 'project'), (
            f"{type(self).__name__} 宿主必须提供 project 属性"
        )
        assert hasattr(self, '_save_data'), (
            f"{type(self).__name__} 宿主必须提供 _save_data() 方法"
        )

    # ── UI 构建 ──────────────────────────────────────────────────────
    def _build_misc_payment_tab(self):
        root_w = QWidget()
        root_vbox = QVBoxLayout(root_w)
        root_vbox.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        outer = QWidget()
        scroll.setWidget(outer)
        root_vbox.addWidget(scroll)

        outer_layout = QVBoxLayout(outer)
        outer_layout.setContentsMargins(12, 12, 12, 12)
        outer_layout.setSpacing(10)

        gb_table = QGroupBox("杂项付款明细")
        table_layout = QVBoxLayout(gb_table)

        self.misc_payment_table = create_standard_table(
            ["费用类型", "付款金额(元)", "付款日期", "备注", "状态", "操作"],
            rows=0, cols=6)
        self.misc_payment_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.misc_payment_table.setMinimumHeight(200)

        table_layout.addWidget(self.misc_payment_table)

        btn_row1 = QHBoxLayout()
        self.btn_misc_add = QPushButton("➕ 新增付款")
        self.btn_misc_edit = QPushButton("✏️ 编辑付款")
        self.btn_misc_del = QPushButton("🗑️ 删除付款", objectName="danger")
        self.btn_misc_save = QPushButton("💾 保存付款信息")
        self.btn_misc_export = QPushButton("📊 导出Excel")
        btn_row1.addWidget(self.btn_misc_add)
        btn_row1.addWidget(self.btn_misc_edit)
        btn_row1.addWidget(self.btn_misc_del)
        btn_row1.addWidget(self.btn_misc_save)
        btn_row1.addWidget(self.btn_misc_export)
        btn_row1.addStretch()

        gb_summary = QGroupBox("付款统计")
        summary_layout = QFormLayout(gb_summary)
        summary_layout.setSpacing(8)

        self.misc_total_label = QLabel("0.00")
        self.misc_total_label.setStyleSheet("font-weight:bold;color:#58a6ff;font-size:16px;")
        summary_layout.addRow("杂项付款总计（元）", self.misc_total_label)

        outer_layout.addWidget(gb_table)
        outer_layout.addLayout(btn_row1)
        outer_layout.addWidget(gb_summary)
        outer_layout.addStretch()

        # 信号连接
        self.btn_misc_add.clicked.connect(self.add_misc_payment_record)
        self.btn_misc_edit.clicked.connect(self.edit_misc_payment_record)
        self.btn_misc_del.clicked.connect(self.delete_misc_payment_record)
        self.btn_misc_save.clicked.connect(self.save_misc_payment_info)
        self.btn_misc_export.clicked.connect(self.export_misc_payment_excel)

        return root_w

    # ── 辅助 ──────────────────────────────────────────────────────────

    @property
    def _misc_project_id(self) -> str:
        p = getattr(self, "project", None)
        return p.name if p else ""

    def _get_misc_records(self) -> List[Dict[str, Any]]:
        """从 project_payments 表读取杂项付款记录"""
        pid = self._misc_project_id
        if not pid:
            return []
        return get_payments(pid, "misc")

    # ── 数据加载与保存 ──────────────────────────────────────────────
    def load_misc_payment_data(self):
        self._assert_host_contract()
        if not self.project:
            return
        self._refresh_misc_payment_table()

    def save_misc_payment_info(self, silent=False):
        self._assert_host_contract()
        if not self.project:
            show_warning_message(self, "提示", "请先选择项目！")
            return
        self._save_data()
        if not silent:
            show_success_message(self, "保存成功", "杂项付款信息已保存！")

    # ── CRUD ────────────────────────────────────────────────────────
    def add_misc_payment_record(self):
        if not self.project:
            show_warning_message(self, "提示", "请先选择项目！")
            return
        dialog = MiscPaymentDialog(parent=self)
        if dialog.exec():
            data = dialog.get_data()
            add_payment(self._misc_project_id, "misc", data)
            self._refresh_misc_payment_table()

    def edit_misc_payment_record(self):
        if not self.project:
            return
        selected = self.misc_payment_table.selectedItems()
        if not selected:
            show_warning_message(self, "提示", "请先选择一条记录！")
            return
        row = selected[0].row()
        records = self._get_misc_records()
        if row >= len(records):
            return
        rec = records[row]
        dialog = MiscPaymentDialog(rec, parent=self)
        if dialog.exec():
            rec_id = rec.get("id")
            if rec_id:
                update_payment(rec_id, dialog.get_data())
                self._refresh_misc_payment_table()

    def delete_misc_payment_record(self):
        if not self.project:
            return
        selected = self.misc_payment_table.selectedItems()
        if not selected:
            show_warning_message(self, "提示", "请先选择一条记录！")
            return
        row = selected[0].row()
        records = self._get_misc_records()
        if row >= len(records):
            return
        rec = records[row]
        if confirm_action(self, "确认删除", "确定要删除这条付款记录吗？"):
            rec_id = rec.get("id")
            if rec_id:
                delete_payment(rec_id)
                self._refresh_misc_payment_table()

    # ── 刷新表格 ────────────────────────────────────────────────────
    def _refresh_misc_payment_table(self):
        if not self.project:
            self.misc_payment_table.setRowCount(0)
            self.misc_total_label.setText("0.00")
            return

        records = self._get_misc_records()
        total_amount = sum(r.get("amount", 0) or 0 for r in records)

        populate_table(self.misc_payment_table, records, [
            (0, "expense_type"),
            (1, "amount"),
            (2, "pay_date"),
            (3, "remark"),
            (4, "_status"),
            (5, "_action"),
        ], format_map={
            "amount": lambda v, r: f"{v:,.2f}" if v else "0.00",
            "_status": lambda v, r: "✅ 已付款" if (r.get("amount", 0) or 0) > 0 else "⏳ 未付款",
            "_action": lambda v, r: "已记录",
        })

        self.misc_total_label.setText(f"{total_amount:,.2f}")

    # ── Excel 导出 ──────────────────────────────────────────────────
    def export_misc_payment_excel(self):
        if not self.project:
            show_warning_message(self, "选择项目", "请先选择项目！")
            return
        if not HAS_OPENPYXL:
            show_error_message(self, "缺少依赖", "请先安装 openpyxl：pip install openpyxl")
            return

        p = self.project
        proj_name = p.name
        records = self._get_misc_records()

        path, _ = QFileDialog.getSaveFileName(
            self, "保存杂项付款明细",
            f"{proj_name}杂项付款记录.xlsx",
            "Excel (*.xlsx)"
        )
        if not path:
            return

        try:
            from tabs.payment.payment_excel_helper import (
                write_payment_sheet, PaymentSheetSpec, TotalSpec,
            )
            import openpyxl

            wb = openpyxl.Workbook()
            ws = wb.active

            total_amount = sum(r.get("amount", 0) for r in records)
            data_rows = [
                [idx, r.get("expense_type", ""), r.get("amount", 0),
                 r.get("pay_date", ""), r.get("remark", "")]
                for idx, r in enumerate(records, 1)
            ]

            spec = PaymentSheetSpec(
                sheet_name="杂项付款明细",
                title_text=f"{proj_name} - 杂项付款明细",
                title_fill="58A6FF",
                header_fill="DDEBF7",
                title_cols=5,
                title_height=30,
                header_row=3,
                header_height=None,
                headers=["序号", "费用类型", "付款金额(元)", "付款日期", "备注"],
                rows=data_rows,
                data_number_formats={3: "#,##0.00"},
                total=TotalSpec(
                    values=[(3, total_amount, "#,##0.00")],
                    label_merge_to=2,
                    gap=1,
                ),
                col_widths={'A': 10, 'B': 20, 'C': 20, 'D': 20, 'E': 30},
            )
            write_payment_sheet(ws, spec)
            wb.save(path)
            show_success_message(self, "导出成功", f"杂项付款明细已导出：\n{path}")
            os.startfile(path)
        except Exception as e:
            show_error_message(self, "导出失败", f"导出出错：{str(e)}")

    # ── Clear ────────────────────────────────────────────────────────
    def _clear_misc_payment(self):
        """清空杂项付款表单字段和表格"""
        self.misc_payment_table.setRowCount(0)
        self.misc_total_label.setText("0.00")
