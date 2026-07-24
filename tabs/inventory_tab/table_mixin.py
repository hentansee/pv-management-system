"""库存表格操作 Mixin — 从 inventory_tab/__init__.py 拆分而来"""

import logging
from PySide6.QtWidgets import QTableWidgetItem
from PySide6.QtCore import Qt
from event_bus import EventBus
from utils import show_error_message, show_warning_message

logger = logging.getLogger(__name__)


class TableMixin:
    """库存表格操作 Mixin — 查询、编辑、统计、清理"""

    # ── 库存查询 ─────────────────────────────────────────────────────

    def _search_stock(self):
        self._search_stock_local()

    def _search_stock_local(self):
        self.inv_table_stock.setRowCount(0)
        try:
            from db import get_materials
            keyword = self.inv_search.text().strip()
            # 安全上限：避免超大库存无界灌表（配合 materials 索引）
            rows = get_materials(keyword=keyword, limit=5000)

            self.inv_table_stock.setRowCount(len(rows))
            for row_idx, r in enumerate(rows):
                status = "⚠️预警" if float(r["stock"]) < float(r["warning"]) else "✅正常"
                up = float(r["unit_price"] or 0)
                items = [
                    r["name"], r["spec"] or "", r["unit"] or "",
                    str(r["stock"]), str(r["warning"]),
                    f"{up:.2f}", status, r["category"] or ""
                ]
                for col_idx, text in enumerate(items):
                    item = QTableWidgetItem(text)
                    item.setTextAlignment(Qt.AlignCenter)
                    if col_idx == 0:
                        item.setData(Qt.UserRole, r["code"])
                    if col_idx == 5:
                        item.setFlags(item.flags() | Qt.ItemIsEditable)
                    self.inv_table_stock.setItem(row_idx, col_idx, item)

            self._update_status()
        except Exception as e:
            show_error_message(self, "查询失败", str(e))

    # ── 状态栏 ───────────────────────────────────────────────────────

    def _update_status(self):
        try:
            from db import get_materials_stats
            stats = get_materials_stats()
            self.inv_lb_total.setText(f"库存总数：{stats['total_stock']}")
            self.inv_lb_warn.setText(f"预警物料：{stats['warn_count']}")
        except Exception as e:
            logger.warning(f"获取库存统计失败: {e}", exc_info=True)

    def _on_cache_refresh(self):
        EventBus.instance().cache_clear_requested.emit()
        self._search_stock()
        self._update_status()

    # ── 表格编辑 ─────────────────────────────────────────────────────

    def _on_table_context_menu(self, pos):
        """库存表格上下文菜单（待实现）"""
        EventBus.instance().status_message.emit("表格右键菜单功能待实现", 2000)

    def _on_item_changed(self, item):
        """库存单价编辑后自动保存到数据库"""
        col = item.column()
        if col != 5:
            return
        row = item.row()
        code_item = self.inv_table_stock.item(row, 0)
        if not code_item:
            return
        code = code_item.data(Qt.UserRole)
        if not code:
            return
        try:
            price = float(item.text().replace(",", ""))
        except ValueError:
            show_warning_message(self, "格式错误", "请输入有效的数字")
            self._search_stock()
            return
        try:
            from services import InventoryService
            if InventoryService.update_material(code, unit_price=price):
                EventBus.instance().status_message.emit(f"已更新物料单价：{code} = ¥{price:.2f}", 2000)
            else:
                show_error_message(self, "保存失败", f"物料 {code} 单价更新失败")
                self._search_stock()
        except Exception as e:
            logger.warning(f"更新单价失败: {e}", exc_info=True)
            show_error_message(self, "保存失败", str(e))
            self._search_stock()

    def _on_stock_double_click(self, row, col):
        """双击单元格：单价列弹出编辑框，其余显示详情"""
        if col == 5:
            # 直接编辑——itemChanged信号会自动保存
            return
        code_item = self.inv_table_stock.item(row, 0)
        if not code_item:
            return
        code = code_item.data(Qt.UserRole)
        if code:
            EventBus.instance().status_message.emit(f"物料编码: {code}", 3000)
