"""居间人付款子 Tab — UI 构建与所有相关方法。

从 payment_tab.py 拆分（Phase 2.4）。以 Mixin 形式提供给 PaymentTab。
Phase 2.5: 使用 PaymentBatchHelper 消除与工程付款的 CRUD 重复。
"""

from __future__ import annotations

import os
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QFrame, QFormLayout,
    QDoubleSpinBox, QGroupBox, QLabel, QPushButton, QComboBox, QSpinBox,
    QTableWidget, QTableWidgetItem, QProgressBar, QHeaderView, QAbstractItemView,
    QDialog, QFileDialog, QLineEdit,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from utils import show_warning_message, show_success_message, show_error_message
from tabs.payment.dialogs import IntermediaryPaymentDialog
from tabs.payment.payment_batch_helper import PaymentBatchHelper
from tabs.payment.payment_excel_helper import (
    HAS_OPENPYXL, FONT_TITLE, FONT_BOLD, FONT_NORMAL,
    ALIGN_CENTER, ALIGN_LEFT, BORDER_ALL,
    make_header_fill, make_title_fill,
)


class IntermediaryPaymentMixin:
    """居间人付款子 Tab 的 UI 构建与业务逻辑。

    期望宿主类提供：
    - ``self.project`` — 当前项目对象
    - ``self._save_data()`` — 触发持久化保存
    """

    # ── UI 构建 ──────────────────────────────────────────────────────
    def _build_intermediary_payment_tab(self):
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

        # ── 居间人信息 ──
        gb_base = QGroupBox("居间人信息")
        fl_base = QFormLayout(gb_base)
        fl_base.setSpacing(8)

        self.inter_name = QLineEdit()
        self.inter_name.setPlaceholderText("居间人姓名")
        self.inter_phone = QLineEdit()
        self.inter_phone.setPlaceholderText("联系电话")
        self.inter_idcard = QLineEdit()
        self.inter_idcard.setPlaceholderText("身份证号")
        self.inter_bank = QLineEdit()
        self.inter_bank.setPlaceholderText("开户行")
        self.inter_bank_no = QLineEdit()
        self.inter_bank_no.setPlaceholderText("银行账号")

        fl_base.addRow("居间人姓名", self.inter_name)
        fl_base.addRow("联系电话", self.inter_phone)
        fl_base.addRow("身份证号", self.inter_idcard)
        fl_base.addRow("开户行", self.inter_bank)
        fl_base.addRow("银行账号", self.inter_bank_no)

        # ── 居间费计算 ──
        gb_calc = QGroupBox("居间费计算")
        fl_calc = QFormLayout(gb_calc)
        fl_calc.setSpacing(8)

        # 计费方式选择
        self.inter_fee_mode = QComboBox()
        self.inter_fee_mode.addItems(["按W计费", "按块计费"])
        self.inter_fee_mode.currentTextChanged.connect(self._on_inter_mode_changed)
        fl_calc.addRow("计费方式", self.inter_fee_mode)

        # 按W计费：单价(元/W) × 容量(kW) × 1000
        self.inter_unit_price = QDoubleSpinBox()
        self.inter_unit_price.setRange(0, 999)
        self.inter_unit_price.setDecimals(2)
        self.inter_unit_price.setToolTip("每瓦居间费（元/W）")
        self.inter_unit_price.setValue(0)
        self.inter_unit_price.setPrefix("¥ ")

        self.inter_capacity = QDoubleSpinBox()
        self.inter_capacity.setRange(0, 99999)
        self.inter_capacity.setDecimals(2)
        self.inter_capacity.setToolTip("项目总容量（kW）")
        self.inter_capacity.setValue(0)
        self.inter_capacity.setSuffix(" kW")

        # 按块计费：单价(元/块) × 板数
        self.inter_panel_price = QDoubleSpinBox()
        self.inter_panel_price.setRange(0, 9999)
        self.inter_panel_price.setDecimals(2)
        self.inter_panel_price.setToolTip("每块板居间费（元/块）")
        self.inter_panel_price.setValue(0)
        self.inter_panel_price.setPrefix("¥ ")

        self.inter_panel_count = QSpinBox()
        self.inter_panel_count.setRange(0, 999999)
        self.inter_panel_count.setToolTip("光伏板总数量（块）")
        self.inter_panel_count.setValue(0)
        self.inter_panel_count.setSuffix(" 块")

        # 默认隐藏按块计费字段，显示按W计费字段
        self.inter_panel_price_widget = QWidget()
        self.inter_panel_price_layout = QFormLayout(self.inter_panel_price_widget)
        self.inter_panel_price_layout.setContentsMargins(0, 0, 0, 0)
        self.inter_panel_price_layout.addRow("单价（元/块）", self.inter_panel_price)

        self.inter_panel_count_widget = QWidget()
        self.inter_panel_count_layout = QFormLayout(self.inter_panel_count_widget)
        self.inter_panel_count_layout.setContentsMargins(0, 0, 0, 0)
        self.inter_panel_count_layout.addRow("光伏板数量（块）", self.inter_panel_count)

        fl_calc.addRow("居间费单价（元/W）", self.inter_unit_price)
        fl_calc.addRow("项目容量（kW）", self.inter_capacity)
        fl_calc.addRow(self.inter_panel_price_widget)
        fl_calc.addRow(self.inter_panel_count_widget)

        self.inter_total_label = QLabel("居间费总额：0.00 元")
        self.inter_total_label.setStyleSheet("""
            font-size: 16px; font-weight: bold; color: #7c3aed;
            padding: 12px 16px;
            background: linear-gradient(135deg, #f3e8ff 0%, #e9d5ff 100%);
            border-radius: 10px; border: 2px solid #d8b4fe;
            min-height: 24px;
        """)

        fl_calc.addRow("💰 居间费总额", self.inter_total_label)

        # ── 居间费付款批次明细 ──
        gb_table = QGroupBox("居间费付款批次明细")
        table_layout = QVBoxLayout(gb_table)

        self.inter_payment_table = QTableWidget()
        self.inter_payment_table.setColumnCount(8)
        self.inter_payment_table.setHorizontalHeaderLabels([
            "付款批次", "支付比例(%)", "应付款金额(元)",
            "实际付款金额(元)", "付款日期", "备注",
            "剩余待付(元)", "状态"
        ])
        self.inter_payment_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.inter_payment_table.verticalHeader().setVisible(False)
        self.inter_payment_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.inter_payment_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.inter_payment_table.setAlternatingRowColors(True)
        self.inter_payment_table.setMinimumHeight(180)

        btn_row1 = QHBoxLayout()
        self.btn_inter_add_pay = QPushButton("➕ 新增批次")
        self.btn_inter_edit_pay = QPushButton("✏️ 编辑批次")
        self.btn_inter_del_pay = QPushButton("🗑️ 删除批次", objectName="danger")
        self.btn_inter_save_pay = QPushButton("💾 保存付款信息")
        btn_row1.addWidget(self.btn_inter_add_pay)
        btn_row1.addWidget(self.btn_inter_edit_pay)
        btn_row1.addWidget(self.btn_inter_del_pay)
        btn_row1.addStretch()
        btn_row1.addWidget(self.btn_inter_save_pay)
        table_layout.addWidget(self.inter_payment_table)
        table_layout.addLayout(btn_row1)

        # ── 居间费付款汇总 ──
        gb_summary = QGroupBox("居间费付款汇总")
        sum_layout = QHBoxLayout(gb_summary)

        self.inter_sum_total = QLabel("居间费总额：\n0.00 元")
        self.inter_sum_paid = QLabel("已付总计：\n0.00 元")
        self.inter_sum_remain = QLabel("待付总计：\n0.00 元")
        self.inter_sum_progress = QProgressBar()
        self.inter_sum_progress.setRange(0, 100)
        self.inter_sum_progress.setValue(0)
        self.inter_sum_progress.setFormat("已付 %p%")
        self.inter_sum_progress.setFixedHeight(24)

        for lbl in [self.inter_sum_total, self.inter_sum_paid, self.inter_sum_remain]:
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet("font-size:14px;font-weight:bold;color:#7c3aed;"
                              "background:#f3e8ff;border-radius:8px;padding:10px;")
            sum_layout.addWidget(lbl)

        sum_col = QVBoxLayout()
        sum_col.addWidget(QLabel("付款进度"))
        sum_col.addWidget(self.inter_sum_progress)
        sum_layout.addLayout(sum_col)

        btn_row2 = QHBoxLayout()
        self.btn_inter_export_pay = QPushButton("📊 导出居间费明细 Excel")
        btn_row2.addStretch()
        btn_row2.addWidget(self.btn_inter_export_pay)

        outer_layout.addWidget(gb_base)
        outer_layout.addWidget(gb_calc)
        outer_layout.addWidget(gb_table)
        outer_layout.addWidget(gb_summary)
        outer_layout.addLayout(btn_row2)

        # ── 初始化 PaymentBatchHelper（所有 widget 创建完毕后再初始化） ──
        self._inter_batch = PaymentBatchHelper(
            parent=self,
            records_key="inter_payments",
            table_widget=self.inter_payment_table,
            get_total=self._get_inter_total,
            summary_labels={
                "total": self.inter_sum_total,
                "paid": self.inter_sum_paid,
                "remain": self.inter_sum_remain,
            },
            progress_bar=self.inter_sum_progress,
            dialog_cls=IntermediaryPaymentDialog,
        )

        # 初始状态：显示按W计费
        self._on_inter_mode_changed("按W计费")

        # 信号连接
        self.inter_unit_price.valueChanged.connect(self._calc_inter_total)
        self.inter_capacity.valueChanged.connect(self._calc_inter_total)
        self.inter_panel_price.valueChanged.connect(self._calc_inter_total)
        self.inter_panel_count.valueChanged.connect(self._calc_inter_total)
        self.btn_inter_add_pay.clicked.connect(self._inter_batch.add_record)
        self.btn_inter_edit_pay.clicked.connect(self._inter_batch.edit_record)
        self.btn_inter_del_pay.clicked.connect(self._inter_batch.delete_record)
        self.btn_inter_save_pay.clicked.connect(self.save_inter_payment_info)
        self.btn_inter_export_pay.clicked.connect(self.export_inter_payment_excel)

        return root_w

    # ── 计费模式切换 ────────────────────────────────────────────────
    def _on_inter_mode_changed(self, mode):
        """切换按W/按块计费时显示/隐藏对应字段"""
        is_by_watt = (mode == "按W计费")
        self.inter_unit_price.setVisible(is_by_watt)
        self.inter_capacity.setVisible(is_by_watt)
        # 标签行：居间费单价、项目容量的 formRow 无法直接隐藏，用父 widget 控制
        self.inter_panel_price_widget.setVisible(not is_by_watt)
        self.inter_panel_count_widget.setVisible(not is_by_watt)
        self._calc_inter_total()

    # ── 计算与刷新 ──────────────────────────────────────────────────
    def _get_inter_total(self):
        if self.inter_fee_mode.currentText() == "按W计费":
            return self.inter_unit_price.value() * self.inter_capacity.value() * 1000
        else:
            return self.inter_panel_price.value() * self.inter_panel_count.value()

    def _calc_inter_total(self):
        total = self._get_inter_total()
        self.inter_total_label.setText(f"居间费总额：{total:,.2f} 元")
        self._inter_batch.refresh_summary()

    # ── 数据加载与保存 ──────────────────────────────────────────────
    def load_inter_payment_data(self):
        if not self.project:
            return
        p = self.project
        inter_info = getattr(p, 'inter_pay_info', {}) or {}

        inter_name = inter_info.get("name", "")
        if not inter_name and p.user:
            inter_name = p.user
        self.inter_name.setText(inter_name)
        self.inter_phone.setText(inter_info.get("phone", ""))
        self.inter_idcard.setText(inter_info.get("idcard", ""))
        self.inter_bank.setText(inter_info.get("bank", ""))
        self.inter_bank_no.setText(inter_info.get("bank_no", ""))

        # 恢复计费模式及对应字段值
        mode = inter_info.get("fee_mode", "按W计费")
        self.inter_fee_mode.setCurrentText(mode)
        self.inter_unit_price.setValue(inter_info.get("unit_price", 0.0))
        self.inter_capacity.setValue(inter_info.get("capacity", 0.0))
        self.inter_panel_price.setValue(inter_info.get("panel_price", 0.0))
        self.inter_panel_count.setValue(inter_info.get("panel_count", 0))

        self._calc_inter_total()
        self._inter_batch.refresh_table()

    def save_inter_payment_info(self):
        if not self.project:
            show_warning_message(self, "选择项目", "请先选择项目！")
            return
        p = self.project
        p.inter_pay_info = {
            "name": self.inter_name.text(),
            "phone": self.inter_phone.text(),
            "idcard": self.inter_idcard.text(),
            "bank": self.inter_bank.text(),
            "bank_no": self.inter_bank_no.text(),
            "fee_mode": self.inter_fee_mode.currentText(),
            "unit_price": self.inter_unit_price.value(),
            "capacity": self.inter_capacity.value(),
            "panel_price": self.inter_panel_price.value(),
            "panel_count": self.inter_panel_count.value(),
        }
        if not hasattr(p, 'inter_payments'):
            p.inter_payments = []
        self._save_data()
        show_success_message(self, "保存成功", "居间人付款信息已保存！")

    # ── Excel 导出 ──────────────────────────────────────────────────
    def export_inter_payment_excel(self):
        if not self.project:
            show_warning_message(self, "选择项目", "请先选择项目！")
            return
        if not HAS_OPENPYXL:
            show_error_message(self, "缺少依赖", "请先安装 openpyxl：pip install openpyxl")
            return

        p = self.project
        inter_info = getattr(p, 'inter_pay_info', {}) or {}
        proj_name = p.name
        fee_mode = inter_info.get("fee_mode", "按W计费")
        total = self._get_inter_total()
        records = getattr(p, 'inter_payments', [])

        path, _ = QFileDialog.getSaveFileName(
            self, "保存居间费明细",
            f"{proj_name}居间费支付记录.xlsx",
            "Excel (*.xlsx)"
        )
        if not path:
            return

        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "居间费明细"

            hf = make_header_fill("E9D5FF")
            tf = make_title_fill("7C3AED")
            thin = Side(style="thin", color="000000")
            border_all = Border(left=thin, right=thin, top=thin, bottom=thin)

            # 标题行
            ws.merge_cells("A1:I1")
            c = ws["A1"]
            c.value = "光伏项目居间费支付明细表"
            c.font = FONT_TITLE
            c.fill = tf
            c.alignment = ALIGN_CENTER
            ws.row_dimensions[1].height = 40

            info_row = 3
            ws.merge_cells(f"A{info_row}:B{info_row}")
            ws.cell(row=info_row, column=1, value="项目名称：").font = FONT_BOLD
            ws.cell(row=info_row, column=1).alignment = Alignment(horizontal="right", vertical="center")
            ws.merge_cells(f"C{info_row}:D{info_row}")
            ws.cell(row=info_row, column=3, value=proj_name).alignment = ALIGN_LEFT

            ws.cell(row=info_row, column=5, value="居间人姓名：").font = FONT_BOLD
            ws.cell(row=info_row, column=5).alignment = Alignment(horizontal="right", vertical="center")
            ws.merge_cells(f"F{info_row}:G{info_row}")
            ws.cell(row=info_row, column=6, value=inter_info.get("name", "")).alignment = ALIGN_LEFT

            ws.cell(row=info_row, column=8, value="居间费总额：").font = FONT_BOLD
            ws.cell(row=info_row, column=8).alignment = Alignment(horizontal="right", vertical="center")
            ws.cell(row=info_row, column=9, value=f"{total:,.2f} 元 ({fee_mode})").font = FONT_BOLD
            ws.cell(row=info_row, column=9).alignment = ALIGN_LEFT

            ws.row_dimensions[4].height = 8

            # 表头
            headers = ["序号", "付款批次", "支付比例(%)", "应付款金额(元)", "实际付款金额(元)",
                       "付款日期", "备注", "剩余待付金额(元)", "付款状态"]
            for i, h in enumerate(headers, 1):
                c = ws.cell(row=5, column=i, value=h)
                c.font = FONT_BOLD
                c.fill = hf
                c.alignment = ALIGN_CENTER
                c.border = border_all
            ws.row_dimensions[5].height = 28

            # 数据行
            for row_idx, rec in enumerate(records, start=6):
                ratio = rec.get("ratio", 0)
                due = total * ratio / 100
                paid = rec.get("paid_amount", 0) or 0
                remain = due - paid
                status = "已付清" if paid >= due and due > 0 else ("未付" if paid == 0 else "部分付")

                row_data = [
                    row_idx - 5, rec.get("batch_name", ""), ratio, due, paid,
                    rec.get("pay_date", ""), rec.get("remark", ""), remain, status,
                ]
                for col_idx, val in enumerate(row_data, start=1):
                    c = ws.cell(row=row_idx, column=col_idx, value=val)
                    c.font = FONT_NORMAL
                    c.alignment = ALIGN_CENTER
                    c.border = border_all
                    if col_idx in [4, 5, 8]:
                        c.number_format = '#,##0.00'

            # 合计行
            total_row = len(records) + 6
            ws.merge_cells(f"A{total_row}:B{total_row}")
            c = ws.cell(row=total_row, column=1, value="合计")
            c.font = FONT_BOLD
            c.fill = hf
            c.alignment = ALIGN_CENTER
            c.border = border_all

            paid_sum = sum(r.get("paid_amount", 0) or 0 for r in records)
            remain_sum = total - paid_sum

            ws.cell(row=total_row, column=5, value=paid_sum).font = FONT_BOLD
            ws.cell(row=total_row, column=5).alignment = ALIGN_CENTER
            ws.cell(row=total_row, column=5).border = border_all
            ws.cell(row=total_row, column=5).number_format = '#,##0.00'

            ws.cell(row=total_row, column=8, value=remain_sum).font = FONT_BOLD
            ws.cell(row=total_row, column=8).alignment = ALIGN_CENTER
            ws.cell(row=total_row, column=8).border = border_all
            ws.cell(row=total_row, column=8).number_format = '#,##0.00'

            for col in [3, 4, 6, 7, 9]:
                ws.cell(row=total_row, column=col).border = border_all
                ws.cell(row=total_row, column=col).fill = hf

            # 签字区
            sign_row = total_row + 2
            ws.row_dimensions[sign_row].height = 36

            ws.merge_cells(f"A{sign_row}:C{sign_row}")
            c_sign_l = ws[f"A{sign_row}"]
            inter_name_val = inter_info.get("name", "")
            c_sign_l.value = f"居间人签字：{inter_name_val}"
            c_sign_l.font = FONT_BOLD
            c_sign_l.alignment = Alignment(horizontal="left", vertical="bottom")
            c_sign_l.border = Border(left=thin, right=thin, top=thin, bottom=thin)

            ws.merge_cells(f"G{sign_row}:I{sign_row}")
            c_sign_r = ws[f"G{sign_row}"]
            c_sign_r.value = "项目经理签字："
            c_sign_r.font = FONT_BOLD
            c_sign_r.alignment = Alignment(horizontal="left", vertical="bottom")
            c_sign_r.border = Border(left=thin, right=thin, top=thin, bottom=thin)

            col_widths = {'A': 10, 'B': 20, 'C': 20, 'D': 25, 'E': 25,
                          'F': 20, 'G': 25, 'H': 25, 'I': 15}
            for col_letter, w in col_widths.items():
                ws.column_dimensions[col_letter].width = w

            wb.save(path)
            show_success_message(self, "导出成功", f"居间费明细已导出：\n{path}")
            os.startfile(path)
        except Exception as e:
            show_error_message(self, "导出失败", f"导出出错：{str(e)}")

    # ── Clear ────────────────────────────────────────────────────────
    def _clear_intermediary_payment(self):
        """清空居间人付款表单字段和表格"""
        self.inter_name.clear()
        self.inter_phone.clear()
        self.inter_idcard.clear()
        self.inter_bank.clear()
        self.inter_bank_no.clear()
        self.inter_fee_mode.setCurrentIndex(0)
        self.inter_unit_price.setValue(0.0)
        self.inter_capacity.setValue(0.0)
        self.inter_panel_price.setValue(0.0)
        self.inter_panel_count.setValue(0)
        self.inter_total_label.setText("居间费总额：0.00 元")
        self.inter_payment_table.setRowCount(0)
        self.inter_sum_total.setText("居间费总额：\n0.00 元")
        self.inter_sum_paid.setText("已付总计：\n0.00 元")
        self.inter_sum_remain.setText("待付总计：\n0.00 元")
        self.inter_sum_progress.setValue(0)
