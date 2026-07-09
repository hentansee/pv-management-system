"""库存管理 — 项目用料统计（InventoryTab Mixin）。

Phase 2.6: 从 inventory_tab/__init__.py 拆分。
"""

from __future__ import annotations

from PySide6.QtWidgets import QTableWidgetItem
from event_bus import EventBus
from utils import show_error_message


class ProjectUsageMixin:
    """项目用料统计的 Mixin。

    宿主类需提供：
    - self._get_conn() / self._release_conn(conn)
    - self.inv_cb_proj (QComboBox)
    - self.inv_table_proj (QTableWidget)
    - self.inv_proj_summary (QLabel)
    """

    def _refresh_project_combo(self):
        if not hasattr(self, "inv_cb_proj"):
            return
        self.inv_cb_proj.clear()
        self.inv_cb_proj.addItem("全部项目", "")
        for p in EventBus.instance().projects_list:
            self.inv_cb_proj.addItem(p.name, p.name)

    def _load_proj_usage(self):
        """加载项目用料统计"""
        self.inv_table_proj.setRowCount(0)
        try:
            from db import get_connection
            with get_connection() as conn:
                rows = conn.execute(
                    "SELECT project_id as project, material_code as code, SUM(qty) as total_qty, "
                    "ROUND(SUM(qty * unit_price), 2) as total_price "
                    "FROM stock_transactions WHERE project_id != '' AND type='出库' "
                    "GROUP BY project_id, material_code ORDER BY project_id, material_code"
                ).fetchall()
            self.inv_table_proj.setColumnCount(8)
            self.inv_table_proj.setHorizontalHeaderLabels(
                ["项目", "物料编码", "总数量", "总金额(元)", "时间", "物料名称", "单位", "经办人"]
            )
            self.inv_table_proj.setRowCount(len(rows))
            for i, r in enumerate(rows):
                self.inv_table_proj.setItem(i, 0, QTableWidgetItem(r["project"]))
                self.inv_table_proj.setItem(i, 1, QTableWidgetItem(r["code"]))
                self.inv_table_proj.setItem(i, 2, QTableWidgetItem(str(r["total_qty"])))
                self.inv_table_proj.setItem(i, 3, QTableWidgetItem(f"¥{float(r['total_price'] or 0):,.2f}"))
            total_projects = len(set(r["project"] for r in rows)) if rows else 0
            total_amount = sum(float(r["total_price"] or 0) for r in rows)
            self.inv_proj_summary.setText(
                f"用料汇总：共 {len(rows)} 条记录，涉及 {total_projects} 个项目，金额合计 ¥{total_amount:,.2f}"
                if rows else "用料汇总：暂无数据")
        except Exception as e:
            show_error_message(self, "查询失败", str(e))
