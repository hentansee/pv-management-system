"""居间人付款子 Tab — UI 构建与所有相关方法。

从 payment_tab.py 拆分（Phase 2.4）。以 Mixin 形式提供给 PaymentTab。
Phase 2.5: 使用 PaymentBatchHelper 消除与工程付款的 CRUD 重复。
"""

from __future__ import annotations

import os
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QFrame, QFormLayout,
    QDoubleSpinBox, QGroupBox, QLabel, QPushButton, QComboBox, QSpinBox,
    QTableWidget, QHeaderView, QAbstractItemView,
    QDialog, QFileDialog, QLineEdit,
    QProgressBar,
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

    def _assert_host_contract(self):
        """运行时检查宿主是否满足 Mixin 契约。"""
        assert hasattr(self, 'project'), (
            f"{type(self).__name__} 宿主必须提供 project 属性"
        )
        assert hasattr(self, '_save_data'), (
            f"{type(self).__name__} 宿主必须提供 _save_data() 方法"
        )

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

        self._inter_outer_layout = QVBoxLayout(outer)
        self._inter_outer_layout.setContentsMargins(12, 12, 12, 12)
        self._inter_outer_layout.setSpacing(10)

        self._create_inter_widgets()
        self._inter_outer_layout.addWidget(self._build_inter_base_group())
        self._inter_outer_layout.addWidget(self._build_inter_calc_group())
        self._inter_outer_layout.addWidget(self._build_inter_table_group())
        self._inter_outer_layout.addWidget(self._build_inter_summary_group())
        self._inter_outer_layout.addLayout(self._build_inter_export_row())

        self._init_inter_batch_helper()
        self._connect_inter_signals()

        # 初始状态：显示按W计费
        self._on_inter_mode_changed("按W计费")

        return root_w

    def _create_inter_widgets(self):
        """创建居间人付款所有控件。"""
        # 居间人信息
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

        # 计费模式
        self.inter_fee_mode = QComboBox()
        self.inter_fee_mode.addItems(["按W计费", "按块计费"])

        # 按W计费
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

        # 按块计费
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

        self.inter_panel_price_widget = QWidget()
        self.inter_panel_price_layout = QFormLayout(self.inter_panel_price_widget)
        self.inter_panel_price_layout.setContentsMargins(0, 0, 0, 0)
        self.inter_panel_price_layout.addRow("单价（元/块）", self.inter_panel_price)

        self.inter_panel_count_widget = QWidget()
        self.inter_panel_count_layout = QFormLayout(self.inter_panel_count_widget)
        self.inter_panel_count_layout.setContentsMargins(0, 0, 0, 0)
        self.inter_panel_count_layout.addRow("光伏板数量（块）", self.inter_panel_count)

        self.inter_total_label = QLabel("居间费总额：0.00 元")
        self.inter_total_label.setStyleSheet("""
            font-size: 16px; font-weight: bold; color: #7c3aed;
            padding: 12px 16px;
            background: linear-gradient(135deg, #f3e8ff 0%, #e9d5ff 100%);
            border-radius: 10px; border: 2px solid #d8b4fe;
            min-height: 24px;
        """)

        # 表格与按钮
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

        self.btn_inter_add_pay = QPushButton("➕ 新增批次")
        self.btn_inter_edit_pay = QPushButton("✏️ 编辑批次")
        self.btn_inter_del_pay = QPushButton("🗑️ 删除批次", objectName="danger")
        self.btn_inter_save_pay = QPushButton("💾 保存付款信息")
        self.btn_inter_export_pay = QPushButton("📊 导出居间费明细 Excel")

        # 汇总
        self.inter_sum_total = QLabel("居间费总额：\n0.00 元")
        self.inter_sum_paid = QLabel("已付总计：\n0.00 元")
        self.inter_sum_remain = QLabel("待付总计：\n0.00 元")
        self.inter_sum_progress = QProgressBar()
        self.inter_sum_progress.setRange(0, 100)
        self.inter_sum_progress.setValue(0)
        self.inter_sum_progress.setFormat("已付 %p%")
        self.inter_sum_progress.setFixedHeight(24)

    def _build_inter_base_group(self) -> QGroupBox:
        gb = QGroupBox("居间人信息")
        fl = QFormLayout(gb)
        fl.setSpacing(8)
        fl.addRow("居间人姓名", self.inter_name)
        fl.addRow("联系电话", self.inter_phone)
        fl.addRow("身份证号", self.inter_idcard)
        fl.addRow("开户行", self.inter_bank)
        fl.addRow("银行账号", self.inter_bank_no)
        return gb

    def _build_inter_calc_group(self) -> QGroupBox:
        gb = QGroupBox("居间费计算")
        fl = QFormLayout(gb)
        fl.setSpacing(8)
        fl.addRow("计费方式", self.inter_fee_mode)
        fl.addRow("居间费单价（元/W）", self.inter_unit_price)
        fl.addRow("项目容量（kW）", self.inter_capacity)
        fl.addRow(self.inter_panel_price_widget)
        fl.addRow(self.inter_panel_count_widget)
        fl.addRow("💰 居间费总额", self.inter_total_label)
        return gb

    def _build_inter_table_group(self) -> QGroupBox:
        gb = QGroupBox("居间费付款批次明细")
        layout = QVBoxLayout(gb)

        btn_row = QHBoxLayout()
        btn_row.addWidget(self.btn_inter_add_pay)
        btn_row.addWidget(self.btn_inter_edit_pay)
        btn_row.addWidget(self.btn_inter_del_pay)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_inter_save_pay)

        layout.addWidget(self.inter_payment_table)
        layout.addLayout(btn_row)
        return gb

    def _build_inter_summary_group(self) -> QGroupBox:
        gb = QGroupBox("居间费付款汇总")
        sum_layout = QHBoxLayout(gb)

        for lbl in [self.inter_sum_total, self.inter_sum_paid, self.inter_sum_remain]:
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet("font-size:14px;font-weight:bold;color:#7c3aed;"
                              "background:#f3e8ff;border-radius:8px;padding:10px;")
            sum_layout.addWidget(lbl)

        sum_col = QVBoxLayout()
        sum_col.addWidget(QLabel("付款进度"))
        sum_col.addWidget(self.inter_sum_progress)
        sum_layout.addLayout(sum_col)
        return gb

    def _build_inter_export_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(self.btn_inter_export_pay)
        return row

    def _init_inter_batch_helper(self):
        """初始化 PaymentBatchHelper（所有 widget 创建完毕后再初始化）"""
        self._inter_batch = PaymentBatchHelper(
            parent=self,
            payment_type="intermediary",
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

    def _connect_inter_signals(self):
        """连接居间人付款控件信号。"""
        self.inter_fee_mode.currentTextChanged.connect(self._on_inter_mode_changed)
        self.inter_unit_price.valueChanged.connect(self._calc_inter_total)
        self.inter_capacity.valueChanged.connect(self._calc_inter_total)
        self.inter_panel_price.valueChanged.connect(self._calc_inter_total)
        self.inter_panel_count.valueChanged.connect(self._calc_inter_total)
        self.btn_inter_add_pay.clicked.connect(self._inter_batch.add_record)
        self.btn_inter_edit_pay.clicked.connect(self._inter_batch.edit_record)
        self.btn_inter_del_pay.clicked.connect(self._inter_batch.delete_record)
        self.btn_inter_save_pay.clicked.connect(self.save_inter_payment_info)
        self.btn_inter_export_pay.clicked.connect(self.export_inter_payment_excel)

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
        self._assert_host_contract()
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

    def save_inter_payment_info(self, silent=False):
        self._assert_host_contract()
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
        self._save_data()
        if not silent:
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
        from db import get_payments as _get_pay
        records = _get_pay(p.name, "intermediary")

        path, _ = QFileDialog.getSaveFileName(
            self, "保存居间费明细",
            f"{proj_name}居间费支付记录.xlsx",
            "Excel (*.xlsx)"
        )
        if not path:
            return

        try:
            from tabs.payment.payment_excel_helper import (
                write_payment_sheet, PaymentSheetSpec,
                InfoRowSpec, InfoLabel, TotalSpec, SignatureSpec, SigCell,
            )
            import openpyxl

            wb = openpyxl.Workbook()
            ws = wb.active

            paid_sum = 0
            data_rows = []
            for idx, rec in enumerate(records, 1):
                ratio = rec.get("ratio", 0)
                due = total * ratio / 100
                paid = rec.get("paid_amount", 0) or 0
                remain = due - paid
                paid_sum += paid
                status = "已付清" if paid >= due and due > 0 else ("未付" if paid == 0 else "部分付")
                data_rows.append([
                    idx, rec.get("batch_name", ""), ratio, due, paid,
                    rec.get("pay_date", ""), rec.get("remark", ""), remain, status,
                ])
            remain_sum = total - paid_sum

            spec = PaymentSheetSpec(
                sheet_name="居间费明细",
                title_text="光伏项目居间费支付明细表",
                title_fill="7C3AED",
                header_fill="E9D5FF",
                title_cols=9,
                title_height=40,
                header_row=5,
                info=InfoRowSpec(
                    row=3,
                    fields=[
                        InfoLabel("项目名称：", col=1, value=proj_name, label_merge_to=2, value_col=3, value_merge_to=4),
                        InfoLabel("居间人姓名：", col=5, value=inter_info.get("name", ""), value_col=6, value_merge_to=7),
                        InfoLabel("居间费总额：", col=8, value=f"{total:,.2f} 元 ({fee_mode})", value_col=9, bold_value=True),
                    ],
                    spacer_row=4,
                    spacer_height=8,
                ),
                headers=["序号", "付款批次", "支付比例(%)", "应付款金额(元)", "实际付款金额(元)",
                         "付款日期", "备注", "剩余待付金额(元)", "付款状态"],
                rows=data_rows,
                data_number_formats={4: "#,##0.00", 5: "#,##0.00", 8: "#,##0.00"},
                total=TotalSpec(
                    values=[(5, paid_sum, "#,##0.00"), (8, remain_sum, "#,##0.00")],
                    label_merge_to=2,
                    fill_cols=[3, 4, 6, 7, 9],
                ),
                signature=SignatureSpec(
                    blocks=[
                        (9, [
                            SigCell(f"居间人签字：{inter_info.get('name', '')}", 1, 3, align_h="left", align_v="bottom", border=True),
                            SigCell("项目经理签字：", 7, 9, align_h="left", align_v="bottom", border=True),
                        ]),
                    ],
                    row_heights={9: 36},
                ),
                col_widths={'A': 10, 'B': 20, 'C': 20, 'D': 25, 'E': 25,
                            'F': 20, 'G': 25, 'H': 25, 'I': 15},
            )
            write_payment_sheet(ws, spec)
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
