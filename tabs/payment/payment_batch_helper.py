"""Payment Batch Helper — 工程付款与居间人付款的通用批次操作。

消除 engineering_payment.py 与 intermediary_payment.py 之间 ~70% 的重复代码。
所有批次表的刷新、CRUD、汇总更新统一由本类处理。

v2: 读写从 project.payments → project_payments 独立表。
"""

from __future__ import annotations

from typing import Callable, List, Dict, Any, Optional, Type

from PySide6.QtWidgets import (
    QWidget, QTableWidget, QTableWidgetItem, QProgressBar, QLabel, QDialog,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from utils import show_warning_message, show_success_message, confirm_action
from db import (
    get_payments, add_payment, update_payment, delete_payment,
    save_payments_batch,
)


class PaymentBatchHelper:
    """通用批次付款操作封装。

    参数：
        parent: 父窗口（Mixin 实例，需要支持 self.project 和 self._save_data()）
        payment_type: 付款类型常量，如 "engineering" / "intermediary"
        table_widget: QTableWidget 实例
        get_total: 返回合同总价的回调函数
        summary_labels: {"total": QLabel, "paid": QLabel, "remain": QLabel}
        progress_bar: QProgressBar 实例
        dialog_cls: 用于编辑批次的对话框类，构造签名为 (total, record=None, parent=None)
    """

    def __init__(
        self,
        parent: Any,
        payment_type: str,
        table_widget: QTableWidget,
        get_total: Callable[[], float],
        summary_labels: Dict[str, QLabel],
        progress_bar: QProgressBar,
        dialog_cls: Type,
    ):
        self.parent = parent
        self.payment_type = payment_type
        self.table = table_widget
        self.get_total = get_total
        self.labels = summary_labels
        self.progress = progress_bar
        self.dialog_cls = dialog_cls
        # DB id → record dict 缓存，用于编辑/删除定位
        self._records: List[Dict[str, Any]] = []
        # 校验宿主契约（fail-fast，避免静默 None 导致写到错误/空 project）
        self._assert_host_contract()

    # ── 属性快捷访问 ──────────────────────────────────────────────────

    def _assert_host_contract(self) -> None:
        """运行时检查宿主是否满足 PaymentBatchHelper 契约（与 MiscPaymentMixin 一致）。

        宿主必须提供 ``project`` 属性与 ``_save_data()`` 方法，否则立即失败而非
        在运行时静默返回 None（曾导致付款被写入错误/空 project_id 的隐患）。
        """
        assert hasattr(self.parent, "project"), (
            f"{type(self).__name__} 宿主必须提供 project 属性"
        )
        assert callable(getattr(self.parent, "_save_data", None)), (
            f"{type(self).__name__} 宿主必须提供 _save_data() 方法"
        )

    @property
    def _host_project(self):
        """宿主当前项目（可能为 None，由调用处守卫）。"""
        # 契约已在 __init__ 通过 _assert_host_contract 校验 parent 具备 project 属性
        return self.parent.project

    @property
    def _project_id(self) -> str:
        """获取当前项目名称作为 project_id"""
        p = self._host_project
        return p.name if p else ""

    def _get_records(self) -> List[Dict[str, Any]]:
        """从 project_payments 表读取付款记录"""
        pid = self._project_id
        if not pid:
            self._records = []
            return []
        self._records = get_payments(pid, self.payment_type)
        return self._records

    def _save(self):
        """将内存中的记录全量写回 project_payments 表"""
        pid = self._project_id
        if not pid:
            return
        save_payments_batch(pid, self.payment_type, self._records)
        # 同时触发完整项目保存（用于 updated_at 时间戳更新）
        # 契约要求宿主提供 _save_data（__init__ 已校验），缺失即明确报错而非静默丢保存
        self.parent._save_data()

    # ── 刷新表格 ──────────────────────────────────────────────────────

    def refresh_table(self):
        project = self._host_project
        if not project:
            self.table.setRowCount(0)
            self._records = []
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
        project = self._host_project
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
        project = self._host_project
        if not project:
            show_warning_message(self.parent, "选择项目", "请先选择项目！")
            return

        dlg = self.dialog_cls(self.get_total(), parent=self.parent)
        if dlg.exec() == QDialog.Accepted:
            data = dlg.get_data()
            # 写入 DB
            add_payment(self._project_id, self.payment_type, data)
            self.refresh_table()
            self._save()

    def edit_record(self):
        project = self._host_project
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
            new_data = dlg.get_data()
            rec_id = rec.get("id")
            if rec_id:
                update_payment(rec_id, new_data)
            self.refresh_table()
            self._save()

    def delete_record(self):
        project = self._host_project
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
            rec = records[row]
            rec_id = rec.get("id")
            if rec_id:
                delete_payment(rec_id)
            self.refresh_table()
            self._save()
