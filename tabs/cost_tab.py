# -*- coding: utf-8 -*-
"""
项目成本总览 — 只读视图

聚合以下成本数据：
- 材料成本（project_materials 表，来自施工领料记录）
- 工程付款（payments）
- 居间人付款（inter_payments）
- 杂项付款（misc_payments）
"""
import logging
import os
from typing import Optional
from datetime import datetime

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGroupBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QScrollArea,
    QPushButton, QFrame, QFileDialog,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from tabs.base_tab import BaseTab
from models import Project
from utils import show_success_message, show_warning_message
from ui.widgets import create_standard_table, set_col_widths, populate_table, add_total_row
from utils.excel_style import (
    BORDER_THIN, BORDER_THIN_GRAY,
    FONT_TITLE, FONT_SECTION, FONT_SUBTITLE, FONT_BOLD_11,
    FONT_BOLD, FONT_NORMAL, FONT_TOTAL, FONT_CAT,
    FILL_HEADER_BLUE, FILL_HEADER_GREEN, FILL_TOTAL_GREEN,
    ALIGN_CENTER, ALIGN_LEFT, ALIGN_RIGHT,
    write_headers, write_data_row, merge_title, set_col_widths, set_cell,
)

logger = logging.getLogger(__name__)


class CostTab(BaseTab):
    """项目成本总览 Tab（只读）"""

    def __init__(self, parent=None):
        super().__init__(parent=parent)

    def init_ui(self):
        """构建 UI — 所有组件在 load_data 时填充，此处只建容器"""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)

        self._content = QWidget()
        self._content_layout = QVBoxLayout(self._content)
        self._content_layout.setSpacing(12)
        self._content_layout.setContentsMargins(12, 12, 12, 12)

        scroll.setWidget(self._content)
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll)

    def set_project(self, project: Optional[Project]):
        super().set_project(project)

    def load_data(self):
        """加载项目成本数据并刷新界面"""
        self._clear_layout()
        # 强制处理待删除 widget，防止新旧控件渲染叠加
        from PySide6.QtWidgets import QApplication
        QApplication.processEvents()

        if not self.project:
            self._content_layout.addWidget(QLabel("请先选择项目"))
            return

        self._rebuild(self.project)

    def save_data(self):
        """成本总览为只读视图"""
        pass

    def clear(self):
        """清空视图"""
        self._clear_layout()

    # ────────── 内部方法 ──────────

    def _clear_layout(self):
        """清除布局中所有内容 — 立即移除 widget 防止渲染叠加。"""
        while self._content_layout.count() > 0:
            item = self._content_layout.takeAt(0)
            if item.widget():
                w = item.widget()
                w.hide()
                w.setParent(self)
                w.deleteLater()
            elif item.layout():
                self._clear_sub_layout(item.layout())

    def _clear_sub_layout(self, layout):
        """递归清除子布局中的所有 widget。"""
        while layout.count() > 0:
            item = layout.takeAt(0)
            if item.widget():
                w = item.widget()
                w.hide()
                w.setParent(self)
                w.deleteLater()
            elif item.layout():
                self._clear_sub_layout(item.layout())

    def _rebuild(self, project):
        """完全重建界面 — 先清除再构建，确保不叠加。"""
        self._clear_layout()
        self._build_header(project)
        self._build_summary_row(project)
        self._build_material_section(project)
        self._build_payment_section("工程付款", project.payments)
        self._build_payment_section("居间人付款", project.inter_payments)
        self._build_payment_section("杂项付款", project.misc_payments)
        self._content_layout.addStretch()

    def _build_header(self, project):
        """标题行 + 导出按钮"""
        header_row = QHBoxLayout()
        title = QLabel(f"项目成本总览 — {project.name}")
        title.setStyleSheet("font-size:16px; font-weight:bold; color:#1a237e; padding:4px 0;")
        header_row.addWidget(title)
        header_row.addStretch()
        btn_export = QPushButton("📤 导出Excel")
        btn_export.setStyleSheet(
            "background:#2E7D32; color:white; font-weight:bold; padding:6px 18px; "
            "border-radius:4px; font-size:12px;"
        )
        btn_export.clicked.connect(self._export_to_excel)
        header_row.addWidget(btn_export)
        self._content_layout.addLayout(header_row)

    def _build_summary_row(self, project):
        """顶部的汇总卡片行"""
        mat_total = self._calc_material_total(project)
        pay_total = self._calc_payment_total(project.payments)
        inter_total = self._calc_payment_total(project.inter_payments)
        misc_total = self._calc_payment_total(project.misc_payments)
        grand_total = mat_total + pay_total + inter_total + misc_total

        card_style = (
            "min-width:120px; padding:12px; border-radius:8px;"
        )

        row = QHBoxLayout()
        row.setSpacing(12)

        cards = [
            ("材料成本", f"¥{mat_total:,.2f}", "#E3F2FD", "#1565C0"),
            ("工程付款", f"¥{pay_total:,.2f}", "#E8F5E9", "#2E7D32"),
            ("居间费用", f"¥{inter_total:,.2f}", "#FFF3E0", "#E65100"),
            ("杂项费用", f"¥{misc_total:,.2f}", "#FCE4EC", "#C62828"),
        ]

        for label, value, bg, color in cards:
            card = QFrame()
            card.setStyleSheet(
                f"background:{bg}; border-radius:8px; padding:12px;"
            )
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(8, 4, 8, 4)
            card_layout.setSpacing(4)
            lbl = QLabel(label)
            lbl.setStyleSheet(f"color:{color}; font-size:11px;")
            val = QLabel(value)
            val.setStyleSheet(f"color:{color}; font-size:20px; font-weight:bold;")
            card_layout.addWidget(lbl)
            card_layout.addWidget(val)
            row.addWidget(card)

        # 总计
        total_card = QFrame()
        total_card.setStyleSheet("background:#1a237e; border-radius:8px; padding:12px;")
        total_layout = QVBoxLayout(total_card)
        total_layout.setContentsMargins(8, 4, 8, 4)
        total_layout.setSpacing(4)
        total_label = QLabel("项目总成本")
        total_label.setStyleSheet("color:#fff; font-size:11px;")
        total_val = QLabel(f"¥{grand_total:,.2f}")
        total_val.setStyleSheet("color:#fff; font-size:22px; font-weight:bold;")
        total_layout.addWidget(total_label)
        total_layout.addWidget(total_val)
        row.addWidget(total_card)

        self._content_layout.addLayout(row)

    def _build_material_section(self, project):
        """材料成本明细 — 从 project_materials 表读取领料汇总"""
        group = QGroupBox("材料成本明细（施工领料记录）")
        group.setStyleSheet("""
            QGroupBox { font-weight:bold; font-size:12px; border:1px solid #d0d7de;
                        border-radius:6px; margin-top:8px; padding:16px 8px 8px; }
            QGroupBox::title { subcontrol-origin:margin; left:10px; padding:0 4px; }
        """)
        layout = QVBoxLayout(group)

        from services.project_service import ProjectService
        rows = ProjectService.get_project_materials_summary(project.name)
        if not rows:
            layout.addWidget(QLabel("暂无领料记录"))
            self._content_layout.addWidget(group)
            return

        table = create_standard_table(
            ["物料名称", "规格", "数量", "小计(元)"], rows=len(rows) + 1)
        set_col_widths(table, [
            QHeaderView.Stretch,
            QHeaderView.ResizeToContents,
            QHeaderView.ResizeToContents,
            QHeaderView.ResizeToContents,
        ])

        grand_total = 0.0
        for i, r in enumerate(rows):
            table.setItem(i, 0, QTableWidgetItem(r["name"]))
            table.setItem(i, 1, QTableWidgetItem(r.get("spec", "") or ""))
            qty_text = f"{r['total_qty']} {r.get('unit', '') or ''}"
            table.setItem(i, 2, QTableWidgetItem(qty_text))
            item = QTableWidgetItem(f"¥{r['total_price']:,.2f}")
            item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            table.setItem(i, 3, item)
            grand_total += r["total_price"]

        add_total_row(table, 3, f"¥{grand_total:,.2f}")

        layout.addWidget(table)
        self._content_layout.addWidget(group)

    def _build_payment_section(self, title, payments):
        """付款明细表格"""
        group = QGroupBox(title)
        group.setStyleSheet("""
            QGroupBox { font-weight:bold; font-size:12px; border:1px solid #d0d7de;
                        border-radius:6px; margin-top:8px; padding:16px 8px 8px; }
            QGroupBox::title { subcontrol-origin:margin; left:10px; padding:0 4px; }
        """)
        layout = QVBoxLayout(group)

        if not payments:
            layout.addWidget(QLabel("无记录"))
            self._content_layout.addWidget(group)
            return

        # misc_payments 格式不同，单独处理
        if title == "杂项付款":
            table = create_standard_table(
                ["费用类型", "金额(元)", "备注"], rows=len(payments))
            set_col_widths(table, [
                QHeaderView.ResizeToContents,
                QHeaderView.ResizeToContents,
                QHeaderView.Stretch,
            ])
            populate_table(table, payments, [
                (0, "expense_type"),
                (1, "amount", Qt.AlignRight | Qt.AlignVCenter),
                (2, "remark"),
            ], format_map={
                "amount": lambda v, r: f"¥{v:,.2f}" if v else "¥0.00",
            })
        else:
            # 工程/居间人付款
            table = create_standard_table(
                ["批次", "应付款(元)", "实付款(元)", "状态"], rows=len(payments))
            set_col_widths(table, [
                QHeaderView.ResizeToContents,
                QHeaderView.ResizeToContents,
                QHeaderView.ResizeToContents,
                QHeaderView.Stretch,
            ])

            for i, p in enumerate(payments):
                table.setItem(i, 0, QTableWidgetItem(p.get("batch_name", f"第{i+1}期")))
                due = QTableWidgetItem(f"¥{p.get('due_amount', 0):,.2f}")
                due.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                table.setItem(i, 1, due)
                paid = QTableWidgetItem(f"¥{p.get('paid_amount', 0):,.2f}")
                paid.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                table.setItem(i, 2, paid)

                paid_val = p.get('paid_amount', 0) or 0
                due_val = p.get('due_amount', 0) or 0
                if paid_val >= due_val and due_val > 0:
                    status_text = "已付清"
                elif paid_val > 0:
                    status_text = "部分付"
                else:
                    status_text = "未付"
                table.setItem(i, 3, QTableWidgetItem(status_text))

        layout.addWidget(table)
        self._content_layout.addWidget(group)

    @staticmethod
    def _calc_material_total(project) -> float:
        """计算材料总成本（从 project_materials 表读取）"""
        from services.project_service import ProjectService
        return ProjectService.get_project_material_total(project.name)

    @staticmethod
    def _calc_payment_total(payments) -> float:
        """计算付款列表中实际付款金额的总和"""
        total = 0.0
        for p in (payments or []):
            # misc_payments 使用 amount 字段
            total += p.get("paid_amount", p.get("amount", 0)) or 0
        return total

    # ──────────────────── Excel 导出 ────────────────────

    def _export_to_excel(self):
        """导出项目成本总览为 Excel（参考清单样式）"""
        if not self.project:
            show_warning_message(self, "未选项目", "请先选择项目！")
            return

        project = self.project

        # 选择保存路径
        default_name = f"{project.name}_成本清单_{datetime.now().strftime('%Y%m%d')}.xlsx"
        path, _ = QFileDialog.getSaveFileName(
            self, "导出成本清单", default_name,
            "Excel 文件 (*.xlsx)"
        )
        if not path:
            return

        try:
            import openpyxl
            wb = openpyxl.Workbook()

            from services.project_service import ProjectService

            # 收集数据
            mat_rows = ProjectService.get_project_materials_detail(project.name)
            mat_total = ProjectService.get_project_material_total(project.name)
            pay_total = self._calc_payment_total(project.payments)
            inter_total = self._calc_payment_total(project.inter_payments)
            misc_total = sum(p.get("amount", 0) or 0 for p in project.misc_payments)
            grand_total = mat_total + pay_total + inter_total + misc_total
            kw = getattr(project, 'kw', 0) or 0

            self._write_sheet1_material_list(wb, project, mat_rows, mat_total,
                                              pay_total, inter_total, misc_total, grand_total, kw)
            self._write_sheet2_cost_comparison(wb, project, mat_total, pay_total,
                                                inter_total, misc_total, grand_total, kw)
            self._write_sheet3_cost_dashboard(wb, project, mat_total, pay_total,
                                               inter_total, misc_total, grand_total, kw)
            self._write_sheet4_stockout(wb, mat_rows, mat_total)

            wb.save(path)
            show_success_message(self, "导出成功", f"成本清单已保存到:\n{path}")
        except Exception as e:
            import traceback
            logger.error(f"导出Excel失败: {e}\n{traceback.format_exc()}")
            show_warning_message(self, "导出失败", f"导出Excel时出错:\n{e}")

    def _write_sheet1_material_list(self, wb, project, mat_rows, mat_total,
                                     pay_total, inter_total, misc_total, grand_total, kw):
        """Sheet 1: 光伏材料及费用清单"""
        ws = wb.active
        ws.title = "光伏材料及费用清单"
        set_col_widths(ws, {'A': 6, 'B': 26, 'C': 20, 'D': 7,
                             'E': 10, 'F': 12, 'G': 16, 'H': 20})

        row = 1
        merge_title(ws, row, 1, 8, "光伏项目材料及费用清单", font=FONT_SECTION)

        row = 2
        set_cell(ws, row, 1, f"项目名称：{project.name}")
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=4)
        if kw:
            set_cell(ws, row, 5, f"装机容量：约 {kw} kWp")
            ws.merge_cells(start_row=row, start_column=5, end_row=row, end_column=8)

        row = 3
        set_cell(ws, row, 1, f"编制日期：{datetime.now().strftime('%Y-%m-%d')}")
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)

        row = 4
        write_headers(ws, row, ["序号", "材料名称", "规格型号", "单位", "数量",
                                 "单价(元)", "合计(元)", "备注"])

        row = 5
        seq = 0
        for i, r in enumerate(mat_rows):
            row += 1
            seq += 1
            set_cell(ws, row, 1, seq, border=BORDER_THIN, alignment=ALIGN_CENTER)
            set_cell(ws, row, 2, r["name"], border=BORDER_THIN)
            set_cell(ws, row, 3, r.get("spec", "") or "", border=BORDER_THIN)
            set_cell(ws, row, 4, r.get("unit", "") or "", border=BORDER_THIN)
            set_cell(ws, row, 5, float(r["qty"]), border=BORDER_THIN, alignment=ALIGN_RIGHT)
            set_cell(ws, row, 6, float(r["unit_price"]), border=BORDER_THIN,
                     alignment=ALIGN_RIGHT, number_format='#,##0.00')
            set_cell(ws, row, 7, float(r["total_price"]), border=BORDER_THIN,
                     alignment=ALIGN_RIGHT, number_format='#,##0.00')
            set_cell(ws, row, 8, r.get("batch", "") or "", border=BORDER_THIN)

        row += 1
        for c in range(1, 9):
            set_cell(ws, row, c, None, border=BORDER_THIN, fill=FILL_HEADER_GREEN)
            ws.cell(row=row, column=c).fill = FILL_HEADER_GREEN
        set_cell(ws, row, 2, "物料合计", font=FONT_CAT, fill=FILL_HEADER_GREEN)
        set_cell(ws, row, 7, mat_total, font=FONT_CAT, fill=FILL_HEADER_GREEN,
                 number_format='#,##0.00', alignment=ALIGN_RIGHT)

        row += 2
        merge_title(ws, row, 1, 8, "费用汇总", font=FONT_BOLD_11)
        row += 1

        fee_items = [
            ("设备材料费", mat_total), ("工程付款", pay_total),
            ("居间费用", inter_total), ("杂项费用", misc_total),
        ]
        for label, amount in fee_items:
            set_cell(ws, row, 2, label, border=BORDER_THIN)
            set_cell(ws, row, 7, amount, border=BORDER_THIN,
                     number_format='#,##0.00', alignment=ALIGN_RIGHT)
            row += 1

        for c in range(1, 9):
            set_cell(ws, row, c, None, border=BORDER_THIN, fill=FILL_TOTAL_GREEN)
        set_cell(ws, row, 2, "项目费用总计", font=FONT_TOTAL, fill=FILL_TOTAL_GREEN)
        set_cell(ws, row, 7, grand_total, font=FONT_TOTAL, fill=FILL_TOTAL_GREEN,
                 number_format='#,##0.00', alignment=ALIGN_RIGHT)
        set_cell(ws, row, 8, "含设备材料+工程+居间+杂项", font=FONT_TOTAL,
                 fill=FILL_TOTAL_GREEN)
        row += 1

        if kw:
            wp_total = kw * 1000
            per_watt = round(grand_total / wp_total, 4) if wp_total > 0 else 0
            set_cell(ws, row, 2, "折合单价（元/Wp）")
            set_cell(ws, row, 7, per_watt, number_format='#,##0.0000')
            set_cell(ws, row, 8, f"按{kw}kWp估算")

    def _write_sheet2_cost_comparison(self, wb, project, mat_total, pay_total,
                                       inter_total, misc_total, grand_total, kw):
        """Sheet 2: 成本核算对照"""
        ws = wb.create_sheet("成本核算对照")
        set_col_widths(ws, {'A': 6, 'B': 26, 'C': 14, 'D': 16, 'E': 14, 'F': 30})

        row = 1
        merge_title(ws, row, 1, 6, f"{project.name} 成本核算对照", font=FONT_SUBTITLE)

        row = 2
        if kw:
            set_cell(ws, row, 1, f"装机容量：{kw} kWp")
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
        set_cell(ws, row, 4, f"编制日期：{datetime.now().strftime('%Y-%m-%d')}")
        ws.merge_cells(start_row=row, start_column=4, end_row=row, end_column=6)

        row = 4
        write_headers(ws, row, ["序号", "成本项", "容量(W)", "金额(元)", "单价(元/W)", "说明"])

        wp_total = (kw or 0) * 1000
        cost_items = [
            ("设备材料费", mat_total), ("工程付款", pay_total),
            ("居间费用", inter_total), ("杂项费用", misc_total),
        ]
        seq = 0
        row = 5
        for label, amount in cost_items:
            if amount <= 0:
                continue
            seq += 1
            per_w = round(amount / wp_total, 4) if wp_total > 0 else 0
            set_cell(ws, row, 1, seq, border=BORDER_THIN)
            set_cell(ws, row, 2, label, border=BORDER_THIN)
            set_cell(ws, row, 3, wp_total, border=BORDER_THIN, alignment=ALIGN_RIGHT)
            set_cell(ws, row, 4, amount, border=BORDER_THIN,
                     number_format='#,##0.00', alignment=ALIGN_RIGHT)
            set_cell(ws, row, 5, per_w, border=BORDER_THIN,
                     number_format='#,##0.0000', alignment=ALIGN_RIGHT)
            set_cell(ws, row, 6, None, border=BORDER_THIN)
            row += 1

        for c in range(1, 7):
            set_cell(ws, row, c, None, border=BORDER_THIN, fill=FILL_TOTAL_GREEN)
        set_cell(ws, row, 2, "总计", font=FONT_TOTAL, fill=FILL_TOTAL_GREEN)
        per_w_total = round(grand_total / wp_total, 4) if wp_total > 0 else 0
        set_cell(ws, row, 4, grand_total, font=FONT_TOTAL, fill=FILL_TOTAL_GREEN,
                 number_format='#,##0.00', alignment=ALIGN_RIGHT)
        set_cell(ws, row, 5, per_w_total, font=FONT_TOTAL, fill=FILL_TOTAL_GREEN,
                 number_format='#,##0.0000', alignment=ALIGN_RIGHT)

    def _write_sheet3_cost_dashboard(self, wb, project, mat_total, pay_total,
                                      inter_total, misc_total, grand_total, kw):
        """Sheet 3: 费用汇总看板"""
        from openpyxl.styles import Font as XlFont

        ws = wb.create_sheet("费用汇总看板")
        set_col_widths(ws, {'A': 26, 'B': 16, 'C': 10, 'D': 26})

        row = 1
        merge_title(ws, row, 1, 4, "光伏项目费用汇总看板", font=FONT_SECTION)

        row = 2
        set_cell(ws, row, 1, f"项目规模：约 {kw or 0} kWp | 编制：{datetime.now().strftime('%Y-%m-%d')}")
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=4)

        row = 4
        write_headers(ws, row, ["类别", "金额（元）", "占比", "备注"])

        dashboard_items = [
            ("设备材料费", mat_total, ""), ("工程付款", pay_total, ""),
            ("居间费用", inter_total, ""), ("杂项费用", misc_total, ""),
        ]
        row = 5
        for label, amount, note in dashboard_items:
            pct = round(amount / grand_total * 100, 1) if grand_total > 0 else 0
            set_cell(ws, row, 1, label, border=BORDER_THIN)
            set_cell(ws, row, 2, amount, border=BORDER_THIN,
                     number_format='#,##0.00', alignment=ALIGN_RIGHT)
            set_cell(ws, row, 3, f"{pct}%", border=BORDER_THIN, alignment=ALIGN_CENTER)
            set_cell(ws, row, 4, note, border=BORDER_THIN)
            row += 1

        for c in range(1, 5):
            set_cell(ws, row, c, None, border=BORDER_THIN, fill=FILL_TOTAL_GREEN)
        set_cell(ws, row, 1, "总计", font=FONT_TOTAL, fill=FILL_TOTAL_GREEN)
        set_cell(ws, row, 2, grand_total, font=FONT_TOTAL, fill=FILL_TOTAL_GREEN,
                 number_format='#,##0.00', alignment=ALIGN_RIGHT)
        set_cell(ws, row, 3, "100.0%", font=FONT_TOTAL, fill=FILL_TOTAL_GREEN,
                 alignment=ALIGN_CENTER)

        row += 1
        if kw:
            row += 1
            wp_total = kw * 1000
            per_watt = round(grand_total / wp_total, 2) if wp_total > 0 else 0
            set_cell(ws, row, 1, "折合单价")
            set_cell(ws, row, 2, f"{per_watt} 元/Wp",
                     font=XlFont(bold=True, color="1a237e", size=12))
            ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=3)

    def _write_sheet4_stockout(self, wb, mat_rows, mat_total):
        """Sheet 4: 出库单对照"""
        ws = wb.create_sheet("出库单对照")
        set_col_widths(ws, {'A': 26, 'B': 20, 'C': 7, 'D': 10, 'E': 12, 'F': 14})

        row = 1
        merge_title(ws, row, 1, 6, "材料出库单 — 原始数据", font=FONT_BOLD_11)

        row = 3
        write_headers(ws, row, ["品名", "规格", "单位", "数量", "单价", "合计"])

        for i, r in enumerate(mat_rows):
            row = 4 + i
            set_cell(ws, row, 1, r["name"], border=BORDER_THIN)
            set_cell(ws, row, 2, r.get("spec", "") or "", border=BORDER_THIN)
            set_cell(ws, row, 3, r.get("unit", "") or "", border=BORDER_THIN)
            set_cell(ws, row, 4, float(r["qty"]), border=BORDER_THIN, alignment=ALIGN_RIGHT)
            set_cell(ws, row, 5, float(r["unit_price"]), border=BORDER_THIN,
                     alignment=ALIGN_RIGHT, number_format='#,##0.00')
            set_cell(ws, row, 6, float(r["total_price"]), border=BORDER_THIN,
                     alignment=ALIGN_RIGHT, number_format='#,##0.00')

        row = 4 + len(mat_rows)
        for c in range(1, 7):
            set_cell(ws, row, c, None, border=BORDER_THIN, fill=FILL_TOTAL_GREEN)
        set_cell(ws, row, 1, "合计", font=FONT_TOTAL, fill=FILL_TOTAL_GREEN)
        set_cell(ws, row, 6, mat_total, font=FONT_TOTAL, fill=FILL_TOTAL_GREEN,
                 number_format='#,##0.00', alignment=ALIGN_RIGHT)
