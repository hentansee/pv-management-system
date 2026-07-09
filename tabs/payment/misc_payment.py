"""杂项付款子 Tab — UI 构建与所有相关方法。

从 payment_tab.py 拆分（Phase 2.4）。以 Mixin 形式提供给 PaymentTab。
"""
from __future__ import annotations

import os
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

    # ── 数据加载与保存 ──────────────────────────────────────────────
    def load_misc_payment_data(self):
        if not self.project:
            return
        self._refresh_misc_payment_table()

    def save_misc_payment_info(self):
        if not self.project:
            show_warning_message(self, "提示", "请先选择项目！")
            return
        self._save_data()
        show_success_message(self, "保存成功", "杂项付款信息已保存！")

    # ── CRUD ────────────────────────────────────────────────────────
    def add_misc_payment_record(self):
        if not self.project:
            show_warning_message(self, "提示", "请先选择项目！")
            return
        dialog = MiscPaymentDialog(parent=self)
        if dialog.exec():
            data = dialog.get_data()
            self.project.misc_payments.append(data)
            self._refresh_misc_payment_table()

    def edit_misc_payment_record(self):
        if not self.project:
            return
        selected = self.misc_payment_table.selectedItems()
        if not selected:
            show_warning_message(self, "提示", "请先选择一条记录！")
            return
        row = selected[0].row()
        records = self.project.misc_payments
        if row >= len(records):
            return
        dialog = MiscPaymentDialog(records[row], parent=self)
        if dialog.exec():
            records[row] = dialog.get_data()
            self._refresh_misc_payment_table()

    def delete_misc_payment_record(self):
        if not self.project:
            return
        selected = self.misc_payment_table.selectedItems()
        if not selected:
            show_warning_message(self, "提示", "请先选择一条记录！")
            return
        row = selected[0].row()
        records = self.project.misc_payments
        if row >= len(records):
            return
        if confirm_action(self, "确认删除", "确定要删除这条付款记录吗？"):
            records.pop(row)
            self._refresh_misc_payment_table()

    # ── 刷新表格 ────────────────────────────────────────────────────
    def _refresh_misc_payment_table(self):
        if not self.project:
            self.misc_payment_table.setRowCount(0)
            self.misc_total_label.setText("0.00")
            return

        records = self.project.misc_payments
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
        records = p.misc_payments

        path, _ = QFileDialog.getSaveFileName(
            self, "保存杂项付款明细",
            f"{proj_name}杂项付款记录.xlsx",
            "Excel (*.xlsx)"
        )
        if not path:
            return

        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "杂项付款明细"

            thin = Side(style="thin", color="000000")
            border_all = Border(left=thin, right=thin, top=thin, bottom=thin)
            header_fill = PatternFill("solid", start_color="DDEBF7")
            title_fill = PatternFill("solid", start_color="58A6FF")
            title_font = Font(name="微软雅黑", bold=True, size=16, color="FFFFFF")
            bold_font = Font(name="微软雅黑", bold=True, size=10)
            normal_font = Font(name="微软雅黑", size=10)
            center = Alignment(horizontal="center", vertical="center", wrap_text=True)

            ws.merge_cells("A1:E1")
            c = ws.cell(row=1, column=1, value=f"{proj_name} - 杂项付款明细")
            c.font = title_font
            c.fill = title_fill
            c.alignment = center
            ws.row_dimensions[1].height = 30

            headers = ["序号", "费用类型", "付款金额(元)", "付款日期", "备注"]
            for col, header in enumerate(headers, start=1):
                c = ws.cell(row=3, column=col, value=header)
                c.font = bold_font
                c.fill = header_fill
                c.alignment = center
                c.border = border_all

            for row_idx, rec in enumerate(records, start=4):
                row_data = [
                    row_idx - 3,
                    rec.get("expense_type", ""),
                    rec.get("amount", 0),
                    rec.get("pay_date", ""),
                    rec.get("remark", ""),
                ]
                for col_idx, val in enumerate(row_data, start=1):
                    c = ws.cell(row=row_idx, column=col_idx, value=val)
                    c.font = normal_font
                    c.alignment = center
                    c.border = border_all
                    if col_idx == 3:
                        c.number_format = '#,##0.00'

            total_row = len(records) + 5
            ws.merge_cells(f"A{total_row}:B{total_row}")
            c = ws.cell(row=total_row, column=1, value="合计")
            c.font = bold_font
            c.fill = header_fill
            c.alignment = center
            c.border = border_all

            total_amount = sum(r.get("amount", 0) for r in records)
            ws.cell(row=total_row, column=3, value=total_amount).font = bold_font
            ws.cell(row=total_row, column=3).alignment = center
            ws.cell(row=total_row, column=3).border = border_all
            ws.cell(row=total_row, column=3).number_format = '#,##0.00'

            ws.column_dimensions['A'].width = 10
            ws.column_dimensions['B'].width = 20
            ws.column_dimensions['C'].width = 20
            ws.column_dimensions['D'].width = 20
            ws.column_dimensions['E'].width = 30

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
