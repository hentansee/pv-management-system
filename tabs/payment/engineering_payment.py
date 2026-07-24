"""工程付款子 Tab — UI 构建与所有相关方法。

从 payment_tab.py 拆分（Phase 2.4）。以 Mixin 形式提供给 PaymentTab。
Phase 2.5: 使用 PaymentBatchHelper 消除与居间人付款的 CRUD 重复。
"""

from __future__ import annotations

import os
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QFrame, QFormLayout,
    QSpinBox, QDoubleSpinBox, QGroupBox, QLabel, QPushButton,
    QTableWidget, QProgressBar, QHeaderView, QAbstractItemView,
    QDialog, QFileDialog, QLineEdit,
)
from PySide6.QtCore import Qt

from utils import show_warning_message, show_success_message, show_error_message
from tabs.payment.dialogs import PaymentDialog
from tabs.payment.payment_batch_helper import PaymentBatchHelper
from tabs.payment.payment_excel_helper import (
    HAS_OPENPYXL, FONT_TITLE, FONT_BOLD, FONT_NORMAL,
    ALIGN_CENTER, ALIGN_LEFT, BORDER_ALL,
    make_header_fill, make_title_fill,
)


class EngineeringPaymentMixin:
    """工程付款子 Tab 的 UI 构建与业务逻辑。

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

        self._eng_outer_layout = QVBoxLayout(outer)
        self._eng_outer_layout.setContentsMargins(12, 12, 12, 12)
        self._eng_outer_layout.setSpacing(10)

        self._create_eng_widgets()
        self._eng_outer_layout.addWidget(self._build_eng_base_group())
        self._eng_outer_layout.addWidget(self._build_eng_table_group())
        self._eng_outer_layout.addWidget(self._build_eng_summary_group())
        self._eng_outer_layout.addLayout(self._build_eng_export_row())

        self._init_eng_batch_helper()
        self._connect_eng_signals()

        return root_w

    def _create_eng_widgets(self):
        """创建工程付款所有控件。"""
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

        self.btn_add_pay = QPushButton("➕ 新增批次")
        self.btn_edit_pay = QPushButton("✏️ 编辑批次")
        self.btn_del_pay = QPushButton("🗑️ 删除批次", objectName="danger")
        self.btn_save_pay = QPushButton("💾 保存付款信息")
        self.btn_export_pay = QPushButton("📊 导出付款明细 Excel")

        self.pay_sum_total = QLabel("合同总价：\n0.00 元")
        self.pay_sum_paid = QLabel("已付总计：\n0.00 元")
        self.pay_sum_remain = QLabel("待付总计：\n0.00 元")
        self.pay_sum_progress = QProgressBar()
        self.pay_sum_progress.setRange(0, 100)
        self.pay_sum_progress.setValue(0)
        self.pay_sum_progress.setFormat("已付 %p%")
        self.pay_sum_progress.setFixedHeight(24)

    def _build_eng_base_group(self) -> QGroupBox:
        gb = QGroupBox("付款基本信息")
        fl = QFormLayout(gb)
        fl.setSpacing(8)
        fl.addRow("项目名称", self.pay_proj_name)
        fl.addRow("光伏板数量（块）", self.pay_panel_count)
        fl.addRow("光伏板单价（元/块）", self.pay_unit_price)
        fl.addRow("💰 合同总价", self.pay_total_label)
        fl.addRow("收款公司名称", self.pay_company)
        fl.addRow("税号", self.pay_tax_no)
        fl.addRow("开户行", self.pay_bank)
        fl.addRow("银行账号", self.pay_bank_no)
        return gb

    def _build_eng_table_group(self) -> QGroupBox:
        gb = QGroupBox("付款批次明细（进度款 / 结算款 / 质保金）")
        layout = QVBoxLayout(gb)

        btn_row = QHBoxLayout()
        btn_row.addWidget(self.btn_add_pay)
        btn_row.addWidget(self.btn_edit_pay)
        btn_row.addWidget(self.btn_del_pay)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_save_pay)

        layout.addWidget(self.payment_table)
        layout.addLayout(btn_row)
        return gb

    def _build_eng_summary_group(self) -> QGroupBox:
        gb = QGroupBox("付款汇总")
        sum_layout = QHBoxLayout(gb)

        for lbl in [self.pay_sum_total, self.pay_sum_paid, self.pay_sum_remain]:
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet("font-size:14px;font-weight:bold;color:#1e40af;"
                              "background:#eff6ff;border-radius:8px;padding:10px;")
            sum_layout.addWidget(lbl)

        sum_col = QVBoxLayout()
        sum_col.addWidget(QLabel("付款进度"))
        sum_col.addWidget(self.pay_sum_progress)
        sum_layout.addLayout(sum_col)
        return gb

    def _build_eng_export_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(self.btn_export_pay)
        return row

    def _init_eng_batch_helper(self):
        """初始化 PaymentBatchHelper。"""
        self._pay_batch = PaymentBatchHelper(
            parent=self,
            payment_type="engineering",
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

    def _connect_eng_signals(self):
        """连接工程付款控件信号。"""
        self.pay_panel_count.valueChanged.connect(self._calc_pay_total)
        self.pay_unit_price.valueChanged.connect(self._calc_pay_total)
        self.btn_add_pay.clicked.connect(self._pay_batch.add_record)
        self.btn_edit_pay.clicked.connect(self._pay_batch.edit_record)
        self.btn_del_pay.clicked.connect(self._pay_batch.delete_record)
        self.btn_save_pay.clicked.connect(self.save_payment_info)
        self.btn_export_pay.clicked.connect(self.export_payment_excel)

    # ── 计算与刷新 ──────────────────────────────────────────────────
    def _get_pay_total(self):
        return self.pay_panel_count.value() * self.pay_unit_price.value()

    def _calc_pay_total(self):
        total = self._get_pay_total()
        self.pay_total_label.setText(f"合同总价：{total:,.2f} 元")
        self._pay_batch.refresh_summary()

    # ── 数据加载与保存 ──────────────────────────────────────────────
    def load_payment_data(self):
        self._assert_host_contract()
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

    def save_payment_info(self, silent=False):
        self._assert_host_contract()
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
        if not silent:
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
        from db import get_payments as _get_pay
        records = _get_pay(p.name, "engineering")

        path, _ = QFileDialog.getSaveFileName(
            self, "保存付款明细",
            f"{proj_name}工程款项支付记录.xlsx",
            "Excel (*.xlsx)"
        )
        if not path:
            return

        try:
            from tabs.payment.payment_excel_helper import (
                write_payment_sheet, PaymentSheetSpec,
                InfoRowSpec, InfoLabel, InfoFree, TotalSpec, SignatureSpec, SigCell,
            )
            import openpyxl

            wb = openpyxl.Workbook()
            ws = wb.active

            paid_sum = 0
            data_rows = []
            for idx, rec in enumerate(records, 1):
                ratio = rec.get("ratio", 0) / 100
                due = total * ratio
                paid = rec.get("paid_amount", 0) or 0
                paid_sum += paid
                status = "已付清" if paid >= due and due > 0 else ("未付" if paid == 0 else "部分付")
                data_rows.append([
                    idx, rec.get("batch_name", ""), ratio, due,
                    paid if paid > 0 else 0, rec.get("pay_date", ""), status, rec.get("remark", ""),
                ])

            spec = PaymentSheetSpec(
                sheet_name="付款明细",
                title_text="光伏项目施工队分批次付款明细表",
                title_fill="2F75B6",
                header_fill="BDD7EE",
                title_cols=8,
                title_height=40,
                header_row=5,
                info=InfoRowSpec(
                    row=3,
                    fields=[
                        InfoLabel("项目名称：", col=1, value=proj_name, value_col=2, value_merge_to=3),
                        InfoLabel("光伏板数量：", col=4, value=f"{panel_count} 块", value_col=5),
                        InfoLabel("单价：", col=6, value=f"{unit_price:.2f} 元/块", value_col=7),
                        InfoFree(f"总价：{total:,.2f} 元", col=8, bold=True),
                    ],
                    spacer_row=4,
                    spacer_height=8,
                ),
                headers=["序号", "付款批次", "支付比例", "应付款金额（元）",
                         "实际付款金额（元）", "付款日期", "付款状态", "备注"],
                rows=data_rows,
                data_number_formats={3: "0.00%", 4: "#,##0.00", 5: "#,##0.00"},
                total=TotalSpec(
                    values=[(4, total, "#,##0.00"), (5, paid_sum, "#,##0.00")],
                    fill_cols=list(range(1, 9)),
                ),
                signature=SignatureSpec(
                    blocks=[
                        (10, [
                            SigCell("公司名称：", 1, 1, align_h="right", border=False),
                            SigCell(company, 2, 4, align_h="left", border=True),
                            SigCell("税号：", 5, 5, align_h="right", border=False),
                            SigCell(tax_no, 6, 8, align_h="left", border=True),
                        ]),
                        (11, [
                            SigCell("开户行：", 1, 1, align_h="right", border=False),
                            SigCell(bank, 2, 4, align_h="left", border=True),
                            SigCell("银行账号：", 5, 5, align_h="right", border=False),
                            SigCell(bank_no, 6, 8, align_h="left", border=True),
                        ]),
                        (13, [
                            SigCell("工程公司签字：", 1, 2, align_h="left", border=False),
                            SigCell("施工经理签字：", 3, 4, align_h="left", border=False),
                            SigCell("项目经理签字：", 5, 8, align_h="left", border=False),
                        ]),
                    ],
                    row_heights={10: 25, 11: 25, 13: 30},
                ),
                col_widths=[6, 14, 12, 18, 16, 16, 10, 16],
            )
            write_payment_sheet(ws, spec)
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
