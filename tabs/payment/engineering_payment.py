"""工程付款子 Tab — UI 构建与所有相关方法。

从 payment_tab.py 拆分（Phase 2.4）。以 Mixin 形式提供给 PaymentTab。
Phase 2.5: 使用 PaymentBatchHelper 消除与居间人付款的 CRUD 重复。
"""

from __future__ import annotations

import os
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QFrame, QFormLayout,
    QSpinBox, QDoubleSpinBox, QGroupBox, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QProgressBar, QHeaderView, QAbstractItemView,
    QDialog, QFileDialog, QLineEdit,
)
from PySide6.QtCore import Qt

from utils import show_warning_message, show_success_message, show_error_message
from tabs.payment.dialogs import PaymentDialog
from tabs.payment.payment_batch_helper import PaymentBatchHelper
from tabs.payment.payment_excel_helper import (
    HAS_OPENPYXL, FONT_TITLE, FONT_BOLD, FONT_NORMAL,
    ALIGN_CENTER, ALIGN_LEFT, BORDER_ALL,
    make_header_fill, make_title_fill, apply_cell,
)


class EngineeringPaymentMixin:
    """工程付款子 Tab 的 UI 构建与业务逻辑。

    期望宿主类提供：
    - ``self.project`` — 当前项目对象
    - ``self._save_data()`` — 触发持久化保存
    """

    # ── UI 构建 ──────────────────────────────────────────────────────
    def _build_engineering_payment_tab(self):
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

        # ── 付款基本信息 ──
        gb_base = QGroupBox("付款基本信息")
        fl_base = QFormLayout(gb_base)
        fl_base.setSpacing(8)

        self.pay_proj_name = QLineEdit()
        self.pay_proj_name.setPlaceholderText("将自动同步当前项目名称")
        self.pay_panel_count = QSpinBox()
        self.pay_panel_count.setRange(0, 99999)
        self.pay_panel_count.setToolTip("光伏板总数量（块）")
        self.pay_unit_price = QDoubleSpinBox()
        self.pay_unit_price.setRange(0, 99999)
        self.pay_unit_price.setDecimals(2)
        self.pay_unit_price.setToolTip("光伏板单价（元/块）")

        self.pay_total_label = QLabel("合同总价：0.00 元")
        self.pay_total_label.setStyleSheet("""
            font-size: 16px; font-weight: bold; color: #dc2626;
            padding: 12px 16px;
            background: linear-gradient(135deg, #fef2f2 0%, #fee2e2 100%);
            border-radius: 10px; border: 2px solid #fecaca;
            min-height: 24px;
        """)

        self.pay_company = QLineEdit()
        self.pay_company.setPlaceholderText("澄观新能源")
        self.pay_company.setText("澄观新能源")
        self.pay_tax_no = QLineEdit()
        self.pay_tax_no.setPlaceholderText("税号")
        self.pay_bank = QLineEdit()
        self.pay_bank.setPlaceholderText("开户行")
        self.pay_bank_no = QLineEdit()
        self.pay_bank_no.setPlaceholderText("银行账号")

        fl_base.addRow("项目名称", self.pay_proj_name)
        fl_base.addRow("光伏板数量（块）", self.pay_panel_count)
        fl_base.addRow("光伏板单价（元/块）", self.pay_unit_price)
        fl_base.addRow("💰 合同总价", self.pay_total_label)
        fl_base.addRow("收款公司名称", self.pay_company)
        fl_base.addRow("税号", self.pay_tax_no)
        fl_base.addRow("开户行", self.pay_bank)
        fl_base.addRow("银行账号", self.pay_bank_no)

        # ── 付款批次明细 ──
        gb_table = QGroupBox("付款批次明细（进度款 / 结算款 / 质保金）")
        table_layout = QVBoxLayout(gb_table)

        self.payment_table = QTableWidget()
        self.payment_table.setColumnCount(8)
        self.payment_table.setHorizontalHeaderLabels([
            "付款批次", "支付比例(%)", "应付款金额(元)",
            "实际付款金额(元)", "付款日期", "备注",
            "剩余待付(元)", "状态"
        ])
        self.payment_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.payment_table.verticalHeader().setVisible(False)
        self.payment_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.payment_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.payment_table.setAlternatingRowColors(True)
        self.payment_table.setMinimumHeight(180)

        btn_row1 = QHBoxLayout()
        self.btn_add_pay = QPushButton("➕ 新增批次")
        self.btn_edit_pay = QPushButton("✏️ 编辑批次")
        self.btn_del_pay = QPushButton("🗑️ 删除批次", objectName="danger")
        self.btn_save_pay = QPushButton("💾 保存付款信息")
        btn_row1.addWidget(self.btn_add_pay)
        btn_row1.addWidget(self.btn_edit_pay)
        btn_row1.addWidget(self.btn_del_pay)
        btn_row1.addStretch()
        btn_row1.addWidget(self.btn_save_pay)
        table_layout.addWidget(self.payment_table)
        table_layout.addLayout(btn_row1)

        # ── 付款汇总 ──
        gb_summary = QGroupBox("付款汇总")
        sum_layout = QHBoxLayout(gb_summary)

        self.pay_sum_total = QLabel("合同总价：\n0.00 元")
        self.pay_sum_paid = QLabel("已付总计：\n0.00 元")
        self.pay_sum_remain = QLabel("待付总计：\n0.00 元")
        self.pay_sum_progress = QProgressBar()
        self.pay_sum_progress.setRange(0, 100)
        self.pay_sum_progress.setValue(0)
        self.pay_sum_progress.setFormat("已付 %p%")
        self.pay_sum_progress.setFixedHeight(24)

        for lbl in [self.pay_sum_total, self.pay_sum_paid, self.pay_sum_remain]:
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet("font-size:14px;font-weight:bold;color:#1e40af;"
                              "background:#eff6ff;border-radius:8px;padding:10px;")
            sum_layout.addWidget(lbl)

        sum_col = QVBoxLayout()
        sum_col.addWidget(QLabel("付款进度"))
        sum_col.addWidget(self.pay_sum_progress)
        sum_layout.addLayout(sum_col)

        btn_row2 = QHBoxLayout()
        self.btn_export_pay = QPushButton("📊 导出付款明细 Excel")
        btn_row2.addStretch()
        btn_row2.addWidget(self.btn_export_pay)

        outer_layout.addWidget(gb_base)
        outer_layout.addWidget(gb_table)
        outer_layout.addWidget(gb_summary)
        outer_layout.addLayout(btn_row2)

        # ── 初始化 PaymentBatchHelper ──
        self._pay_batch = PaymentBatchHelper(
            parent=self,
            records_key="payments",
            table_widget=self.payment_table,
            get_total=self._get_pay_total,
            summary_labels={
                "total": self.pay_sum_total,
                "paid": self.pay_sum_paid,
                "remain": self.pay_sum_remain,
            },
            progress_bar=self.pay_sum_progress,
            dialog_cls=PaymentDialog,
        )

        # 信号连接
        self.pay_panel_count.valueChanged.connect(self._calc_pay_total)
        self.pay_unit_price.valueChanged.connect(self._calc_pay_total)
        self.btn_add_pay.clicked.connect(self._pay_batch.add_record)
        self.btn_edit_pay.clicked.connect(self._pay_batch.edit_record)
        self.btn_del_pay.clicked.connect(self._pay_batch.delete_record)
        self.btn_save_pay.clicked.connect(self.save_payment_info)
        self.btn_export_pay.clicked.connect(self.export_payment_excel)

        return root_w

    # ── 计算与刷新 ──────────────────────────────────────────────────
    def _get_pay_total(self):
        return self.pay_panel_count.value() * self.pay_unit_price.value()

    def _calc_pay_total(self):
        total = self._get_pay_total()
        self.pay_total_label.setText(f"合同总价：{total:,.2f} 元")
        self._pay_batch.refresh_summary()

    # ── 数据加载与保存 ──────────────────────────────────────────────
    def load_payment_data(self):
        if not self.project:
            return
        p = self.project
        pay_info = getattr(p, 'pay_info', {}) or {}
        self.pay_proj_name.setText(pay_info.get("proj_name", "") or p.name)
        self.pay_panel_count.setValue(pay_info.get("panel_count", 0))
        self.pay_unit_price.setValue(pay_info.get("unit_price", 0.0))
        self.pay_company.setText(pay_info.get("company", ""))
        self.pay_tax_no.setText(pay_info.get("tax_no", ""))
        self.pay_bank.setText(pay_info.get("bank", ""))
        self.pay_bank_no.setText(pay_info.get("bank_no", ""))
        self._calc_pay_total()
        self._pay_batch.refresh_table()

    def save_payment_info(self):
        if not self.project:
            show_warning_message(self, "选择项目", "请先选择项目！")
            return
        p = self.project
        p.pay_info = {
            "proj_name": self.pay_proj_name.text(),
            "panel_count": self.pay_panel_count.value(),
            "unit_price": self.pay_unit_price.value(),
            "company": self.pay_company.text(),
            "tax_no": self.pay_tax_no.text(),
            "bank": self.pay_bank.text(),
            "bank_no": self.pay_bank_no.text(),
        }
        self._save_data()
        show_success_message(self, "保存成功", "付款信息已保存！")

    # ── Excel 导出 ──────────────────────────────────────────────────
    def export_payment_excel(self):
        if not self.project:
            show_warning_message(self, "选择项目", "请先选择项目！")
            return
        if not HAS_OPENPYXL:
            show_error_message(self, "缺少依赖", "请先安装 openpyxl：pip install openpyxl")
            return
        from openpyxl.utils import get_column_letter

        p = self.project
        pay_info = getattr(p, "pay_info", {}) or {}
        proj_name = pay_info.get("proj_name", "") or p.name
        panel_count = pay_info.get("panel_count", 0)
        unit_price = pay_info.get("unit_price", 0.0)
        company = pay_info.get("company", "")
        tax_no = pay_info.get("tax_no", "")
        bank = pay_info.get("bank", "")
        bank_no = pay_info.get("bank_no", "")
        total = panel_count * unit_price
        records = getattr(p, 'payments', [])

        path, _ = QFileDialog.getSaveFileName(
            self, "保存付款明细",
            f"{proj_name}工程款项支付记录.xlsx",
            "Excel (*.xlsx)"
        )
        if not path:
            return

        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "付款明细"

            hf = make_header_fill("BDD7EE")
            tf = make_title_fill("2F75B6")
            thin = Side(style="thin", color="000000")
            border_all = Border(left=thin, right=thin, top=thin, bottom=thin)

            # 标题行
            ws.merge_cells("A1:H1")
            c = ws["A1"]
            c.value = "光伏项目施工队分批次付款明细表"
            c.font = FONT_TITLE
            c.fill = tf
            c.alignment = ALIGN_CENTER
            ws.row_dimensions[1].height = 40

            # 项目信息行
            info_row = 3
            ws.cell(row=info_row, column=1, value="项目名称：").font = FONT_BOLD
            ws.cell(row=info_row, column=1).alignment = Alignment(horizontal="right", vertical="center")
            ws.merge_cells(f"B{info_row}:C{info_row}")
            ws.cell(row=info_row, column=2, value=proj_name).alignment = ALIGN_LEFT

            ws.cell(row=info_row, column=4, value="光伏板数量：").font = FONT_BOLD
            ws.cell(row=info_row, column=4).alignment = Alignment(horizontal="right", vertical="center")
            ws.cell(row=info_row, column=5, value=f"{panel_count} 块").alignment = ALIGN_LEFT

            ws.cell(row=info_row, column=6, value="单价：").font = FONT_BOLD
            ws.cell(row=info_row, column=6).alignment = Alignment(horizontal="right", vertical="center")
            ws.cell(row=info_row, column=7, value=f"{unit_price:.2f} 元/块").alignment = ALIGN_LEFT
            ws.cell(row=info_row, column=8, value=f"总价：{total:,.2f} 元").font = FONT_BOLD
            ws.row_dimensions[4].height = 8

            # 表头
            headers = ["序号", "付款批次", "支付比例", "应付款金额（元）",
                       "实际付款金额（元）", "付款日期", "付款状态", "备注"]
            for col, h in enumerate(headers, 1):
                c = ws.cell(row=5, column=col, value=h)
                c.font = FONT_BOLD
                c.fill = hf
                c.alignment = ALIGN_CENTER
                c.border = border_all
            ws.row_dimensions[5].height = 28

            # 数据行
            paid_sum = 0
            row_num = 6
            for idx, rec in enumerate(records, 1):
                ratio = rec.get("ratio", 0) / 100
                due = total * ratio
                paid = rec.get("paid_amount", 0) or 0
                paid_sum += paid
                status = "已付清" if paid >= due and due > 0 else ("未付" if paid == 0 else "部分付")

                vals = [
                    idx, rec.get("batch_name", ""), ratio, due,
                    paid if paid > 0 else 0, rec.get("pay_date", ""),
                    status, rec.get("remark", ""),
                ]
                for col, val in enumerate(vals, 1):
                    c = ws.cell(row=row_num, column=col, value=val)
                    c.font = FONT_NORMAL
                    c.border = border_all
                    c.alignment = ALIGN_CENTER
                    if col == 3:
                        c.number_format = "0.00%"
                    elif col in (4, 5):
                        c.number_format = '#,##0.00'
                row_num += 1

            # 合计行
            for col in range(1, 9):
                ws.cell(row=row_num, column=col).fill = hf
                ws.cell(row=row_num, column=col).border = border_all
            ws.cell(row=row_num, column=1, value="合计").font = FONT_BOLD
            ws.cell(row=row_num, column=1).alignment = ALIGN_CENTER
            ws.cell(row=row_num, column=4, value=total).font = FONT_BOLD
            ws.cell(row=row_num, column=4).number_format = "#,##0.00"
            ws.cell(row=row_num, column=4).alignment = ALIGN_CENTER
            ws.cell(row=row_num, column=5, value=paid_sum).font = FONT_BOLD
            ws.cell(row=row_num, column=5).number_format = "#,##0.00"
            ws.cell(row=row_num, column=5).alignment = ALIGN_CENTER
            row_num += 2

            # 签字区
            ws.row_dimensions[row_num].height = 25
            ws.cell(row=row_num, column=1, value="公司名称：").font = FONT_BOLD
            ws.cell(row=row_num, column=1).alignment = Alignment(horizontal="right", vertical="center")
            ws.merge_cells(f"B{row_num}:D{row_num}")
            ws.cell(row=row_num, column=2, value=company).alignment = ALIGN_LEFT
            ws.cell(row=row_num, column=2).border = border_all
            ws.cell(row=row_num, column=5, value="税号：").font = FONT_BOLD
            ws.cell(row=row_num, column=5).alignment = Alignment(horizontal="right", vertical="center")
            ws.merge_cells(f"F{row_num}:H{row_num}")
            ws.cell(row=row_num, column=6, value=tax_no).alignment = ALIGN_LEFT
            ws.cell(row=row_num, column=6).border = border_all

            row_num += 1
            ws.row_dimensions[row_num].height = 25
            ws.cell(row=row_num, column=1, value="开户行：").font = FONT_BOLD
            ws.cell(row=row_num, column=1).alignment = Alignment(horizontal="right", vertical="center")
            ws.merge_cells(f"B{row_num}:D{row_num}")
            ws.cell(row=row_num, column=2, value=bank).alignment = ALIGN_LEFT
            ws.cell(row=row_num, column=2).border = border_all
            ws.cell(row=row_num, column=5, value="银行账号：").font = FONT_BOLD
            ws.cell(row=row_num, column=5).alignment = Alignment(horizontal="right", vertical="center")
            ws.merge_cells(f"F{row_num}:H{row_num}")
            ws.cell(row=row_num, column=6, value=bank_no).alignment = ALIGN_LEFT
            ws.cell(row=row_num, column=6).border = border_all

            row_num += 2
            ws.merge_cells(f"A{row_num}:B{row_num}")
            ws.cell(row=row_num, column=1, value="工程公司签字：").font = FONT_BOLD
            ws.cell(row=row_num, column=1).alignment = ALIGN_LEFT
            ws.merge_cells(f"C{row_num}:D{row_num}")
            ws.cell(row=row_num, column=3, value="施工经理签字：").font = FONT_BOLD
            ws.cell(row=row_num, column=3).alignment = ALIGN_LEFT
            ws.merge_cells(f"E{row_num}:H{row_num}")
            ws.cell(row=row_num, column=5, value="项目经理签字：").font = FONT_BOLD
            ws.cell(row=row_num, column=5).alignment = ALIGN_LEFT
            ws.row_dimensions[row_num].height = 30

            col_widths = [6, 14, 12, 18, 16, 16, 10, 16]
            for i, w in enumerate(col_widths, 1):
                ws.column_dimensions[get_column_letter(i)].width = w

            wb.save(path)
            show_success_message(self, "导出成功", f"付款明细已导出：\n{path}")
            os.startfile(path)
        except Exception as e:
            show_error_message(self, "导出失败", f"导出出错：{str(e)}")

    # ── Clear ────────────────────────────────────────────────────────
    def _clear_engineering_payment(self):
        """清空工程付款表单字段和表格"""
        self.pay_proj_name.clear()
        self.pay_panel_count.setValue(0)
        self.pay_unit_price.setValue(0.0)
        self.pay_company.clear()
        self.pay_tax_no.clear()
        self.pay_bank.clear()
        self.pay_bank_no.clear()
        self.payment_table.setRowCount(0)
        self.pay_total_label.setText("合同总价：0.00 元")
        self.pay_sum_total.setText("合同总价：\n0.00 元")
        self.pay_sum_paid.setText("已付总计：\n0.00 元")
        self.pay_sum_remain.setText("待付总计：\n0.00 元")
        self.pay_sum_progress.setValue(0)
