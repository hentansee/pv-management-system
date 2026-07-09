"""库存管理 — 历史记录查询（InventoryTab Mixin）。

Phase 2.6: 从 inventory_tab/__init__.py 拆分。
"""

from __future__ import annotations

import logging
from PySide6.QtWidgets import QTableWidgetItem
from PySide6.QtCore import Qt
from utils import show_error_message

logger = logging.getLogger(__name__)


class HistoryMixin:
    """库存变动历史记录查询的 Mixin。

    宿主类需提供：
    - self.inv_cb_material (QComboBox)
    - self.inv_date_start / self.inv_date_end (QDateEdit)
    - self.inv_table_hist (QTableWidget)
    """

    def _refresh_material_combo(self):
        self.inv_cb_material.clear()
        self.inv_cb_material.addItem("全部物料", "")
        try:
            from db import get_materials
            rows = get_materials()
            for r in rows:
                self.inv_cb_material.addItem(f"{r['code']} - {r['name']}", r["code"])
        except Exception as e:
            logger.warning(f"加载物料下拉列表失败: {e}", exc_info=True)

    def _load_history(self):
        self._load_history_local()

    def _load_history_local(self):
        self.inv_table_hist.setRowCount(0)
        try:
            from db import get_connection
            mat_code = self.inv_cb_material.currentData()
            date_start = self.inv_date_start.date().toString("yyyy-MM-dd")
            date_end = self.inv_date_end.date().toString("yyyy-MM-dd")

            query = ("SELECT time, material_code as code, type, qty, operator, "
                     "project_id, remark, unit_price FROM stock_transactions "
                     "WHERE time >= ? AND time <= ?")
            params = [date_start, date_end]

            if mat_code:
                query += " AND material_code = ?"
                params.append(mat_code)

            with get_connection() as conn:
                rows = conn.execute(query, params).fetchall()

            self.inv_table_hist.setColumnCount(8)
            self.inv_table_hist.setHorizontalHeaderLabels(
                ["时间", "物料编码", "类型", "数量", "单价", "经办人", "项目", "备注"]
            )

            self.inv_table_hist.setRowCount(len(rows))
            for row_idx, r in enumerate(rows):
                items = [
                    r["time"], r["code"], r["type"], str(r["qty"]),
                    f"¥{float(r['unit_price'] or 0):.2f}",
                    r["operator"] or "", r["project_id"] or "", r["remark"] or "",
                ]
                for col_idx, text in enumerate(items):
                    item = QTableWidgetItem(text)
                    item.setTextAlignment(Qt.AlignCenter)
                    self.inv_table_hist.setItem(row_idx, col_idx, item)
        except Exception as e:
            show_error_message(self, "查询失败", str(e))
