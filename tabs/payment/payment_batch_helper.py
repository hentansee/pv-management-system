"""Payment Batch Helper — 工程付款与居间人付款的通用批次操作。

消除 engineering_payment.py 与 intermediary_payment.py 之间 ~70% 的重复代码。
所有批次表的刷新、CRUD、汇总更新统一由本类处理。
"""

from __future__ import annotations

from typing import Callable, List, Dict, Any, Optional, Type

from PySide6.QtWidgets import (
    QWidget, QTableWidget, QTableWidgetItem, QProgressBar, QLabel, QDialog,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from utils import show_warning_message, show_success_message, confirm_action


class PaymentBatchHelper:
    """通用批次付款操作封装。

    参数：
        parent: 父窗口（Mixin 实例，需要支持 self.project 和 self._save_data()）
        records_key: 项目对象上的属性名，例如 "payments" / "inter_payments"
        table_widget: QTableWidget 实例
        get_total: 返回合同总价的回调函数
        summary_labels: {"total": QLabel, "paid": QLabel, "remain": QLabel}
        progress_bar: QProgressBar 实例
        dialog_cls: 用于编辑批次的对话框类，构造签名为 (total, record=None, parent=None)
    """

    def __init__(
        self,
        parent: Any,
        records_key: str,
        table_widget: QTableWidget,
        get_total: Callable[[], float],
        summary_labels: Dict[str, QLabel],
        progress_bar: QProgressBar,
        dialog_cls: Type,
    ):
        self.parent = parent
        self.records_key = records_key
        self.table = table_widget
        self.get_total = get_total
        self.labels = summary_labels
        self.progress = progress_bar
        self.dialog_cls = dialog_cls

    # ── 属性快捷访问 ──────────────────────────────────────────────────

    @property
    def _project(self):
        return getattr(self.parent, "project", None)

    def _get_records(self) -> List[Dict[str, Any]]:
        records = getattr(self._project, self.records_key, None)
        if records is None:
            setattr(self._project, self.records_key, [])
            return []
        return records

    def _save(self):
        save = getattr(self.parent, "_save_data", None)
        if save:
            save()

    # ── 刷新表格 ──────────────────────────────────────────────────────

    def refresh_table(self):
        project = self._project
        if not project:
            self.table.setRowCount(0)
            return

        records = self._get_records()
        total = self.get_total()
        self.table.setRowCount(len(records))

        for row, rec in enumerate(records):
            ratio = rec.get("ratio", 0)
            due = total * ratio / 100
            paid = rec.get("paid_amount", 0) or 0
            remain = due - paid
            status = (
                "✅ 已付清" if paid >= due and due > 0
                else ("⏳ 未付" if paid == 0 else "🔄 部分付")
            )

            items = [
                rec.get("batch_name", ""),
                f"{ratio:.2f}",
                f"{due:,.2f}",
                f"{paid:,.2f}",
                rec.get("pay_date", ""),
                rec.get("remark", ""),
                f"{remain:,.2f}",
                status,
            ]
            for col, val in enumerate(items):
                item = QTableWidgetItem(str(val))
                item.setTextAlignment(Qt.AlignCenter)
                if col == 7:
                    if "已付清" in val:
                        item.setForeground(QColor("#16a34a"))
                    elif "部分付" in val:
                        item.setForeground(QColor("#d97706"))
                    else:
                        item.setForeground(QColor("#dc2626"))
                self.table.setItem(row, col, item)

        self.refresh_summary()

    # ── 刷新汇总 ──────────────────────────────────────────────────────

    def refresh_summary(self):
        project = self._project
        if not project:
            return

        records = self._get_records()
        total = self.get_total()
        paid_sum = sum(r.get("paid_amount", 0) or 0 for r in records)
        remain = total - paid_sum
        pct = int(paid_sum / total * 100) if total > 0 else 0

        self.labels["total"].setText(f"合同总价\n{total:,.2f} 元")
        self.labels["paid"].setText(f"已付总计\n{paid_sum:,.2f} 元")
        self.labels["remain"].setText(f"待付总计\n{remain:,.2f} 元")
        self.progress.setValue(pct)

    # ── 批次 CRUD ─────────────────────────────────────────────────────

    def add_record(self):
        project = self._project
        if not project:
            show_warning_message(self.parent, "选择项目", "请先选择项目！")
            return

        dlg = self.dialog_cls(self.get_total(), parent=self.parent)
        if dlg.exec() == QDialog.Accepted:
            self._get_records().append(dlg.get_data())
            self.refresh_table()
            self._save()

    def edit_record(self):
        project = self._project
        if not project:
            show_warning_message(self.parent, "选择项目", "请先选择项目！")
            return

        row = self.table.currentRow()
        if row < 0:
            show_warning_message(self.parent, "选择记录", "请先选择要编辑的批次！")
            return

        records = self._get_records()
        if row >= len(records):
            return

        rec = records[row]
        dlg = self.dialog_cls(self.get_total(), record=rec, parent=self.parent)
        if dlg.exec() == QDialog.Accepted:
            records[row] = dlg.get_data()
            self.refresh_table()
            self._save()

    def delete_record(self):
        project = self._project
        if not project:
            return

        row = self.table.currentRow()
        if row < 0:
            show_warning_message(self.parent, "选择记录", "请先选择要删除的批次！")
            return

        records = self._get_records()
        if row >= len(records):
            return

        if confirm_action(self.parent, "确认删除", "确定删除该付款批次？"):
            del records[row]
            self.refresh_table()
            self._save()
