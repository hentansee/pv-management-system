"""库存管理 — 入库/出库对话框与导入/导出操作（InventoryTab Mixin）。

Phase 2.6: 从 inventory_tab/__init__.py 拆分。
"""

from __future__ import annotations

import logging
from datetime import datetime
from PySide6.QtWidgets import (
    QDialog, QFormLayout, QComboBox, QSpinBox, QDoubleSpinBox,
    QLabel, QDateEdit, QLineEdit, QDialogButtonBox, QFileDialog,
)
from PySide6.QtCore import QDate
from utils import show_warning_message, show_error_message, show_success_message
from tabs.inventory_tab.data_io import (
    export_stock_to_excel,
    export_history_to_excel,
    import_materials_from_excel,
    import_materials_from_backup_db,
)

logger = logging.getLogger(__name__)


class StockIOMixin:
    """入库/出库操作、导入/导出的 Mixin。

    宿主类需提供：
    - self._search_stock()
    - self._update_status()
    - self.inv_table_stock (QTableWidget)
    - self.inv_search (QLineEdit)
    - self.inv_date_start / self.inv_date_end (QDateEdit)
    - self.inv_cb_material (QComboBox)
    """

    # ── 入库/出库对话框 ──────────────────────────────────────────────

    def _io_dialog(self, io_type):
        """入库/出库弹窗"""
        dlg = QDialog(self)
        dlg.setWindowTitle(f"📦 {io_type}")
        dlg.setMinimumWidth(480)
        layout = QFormLayout(dlg)
        layout.setSpacing(10)

        # 物料选择
        cb_material = QComboBox()
        cb_material.setEditable(True)
        from db import get_materials
        rows = get_materials()
        material_map = {}
        for r in rows:
            label = f"{r['code']} - {r['name']} ({r['spec']}) [库存:{r['stock']}]"
            cb_material.addItem(label, r['code'])
            material_map[r['code']] = r
        if not rows:
            show_warning_message(self, "无物料", "请先在库存表中添加物料")
            return
        layout.addRow("选择物料", cb_material)

        # 数量
        qty_spin = QSpinBox()
        qty_spin.setRange(1, 999999)
        qty_spin.setValue(1)
        unit_map = {r['code']: r['unit'] for r in rows}
        def _update_unit(idx):
            code = cb_material.currentData()
            u = unit_map.get(code, "个")
            qty_spin.setSuffix(f" {u}")
        cb_material.currentIndexChanged.connect(_update_unit)
        _update_unit(0)
        layout.addRow("数量", qty_spin)

        # 单价（自动填充，可修改）
        unit_price_spin = QDoubleSpinBox()
        unit_price_spin.setRange(0, 99999999)
        unit_price_spin.setDecimals(2)
        unit_price_spin.setPrefix("¥ ")
        price_map = {r['code']: float(r['unit_price'] or 0) for r in rows}
        def _update_price(idx):
            code = cb_material.currentData()
            unit_price_spin.setValue(price_map.get(code, 0))
        cb_material.currentIndexChanged.connect(_update_price)
        _update_price(0)
        layout.addRow("单价", unit_price_spin)

        # 自动计算小计（只读显示）
        subtotal_label = QLabel("¥ 0.00")
        subtotal_label.setStyleSheet("font-weight:bold;color:#1565c0;font-size:14px;")
        def _update_subtotal():
            subtotal_label.setText(f"¥ {qty_spin.value() * unit_price_spin.value():,.2f}")
        qty_spin.valueChanged.connect(_update_subtotal)
        unit_price_spin.valueChanged.connect(_update_subtotal)
        _update_subtotal()
        layout.addRow("小计", subtotal_label)

        # 日期
        date_edit = QDateEdit(calendarPopup=True)
        date_edit.setDate(QDate.currentDate())
        date_edit.setDisplayFormat("yyyy-MM-dd")
        layout.addRow("日期", date_edit)

        # 操作人
        operator_edit = QLineEdit()
        operator_edit.setPlaceholderText("请输入操作人姓名")
        layout.addRow("操作人", operator_edit)

        # 项目（出库时可选绑定项目）
        cb_project = QComboBox()
        cb_project.addItem("（不关联项目）", "")
        from services.project_service import get_projects_names
        for name in get_projects_names():
            cb_project.addItem(name, name)
        if io_type == "出库":
            layout.addRow("关联项目", cb_project)

        # 备注
        remark_edit = QLineEdit()
        remark_edit.setPlaceholderText("备注（可选）")
        layout.addRow("备注", remark_edit)

        # 按钮
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addRow(buttons)

        if dlg.exec() != QDialog.Accepted:
            return

        # 执行入库/出库
        code = cb_material.currentData()
        if not code:
            show_warning_message(self, "请选择物料", "请先选择一个物料")
            return

        qty = qty_spin.value()
        unit_price = unit_price_spin.value()
        operator = operator_edit.text().strip()
        if not operator:
            show_warning_message(self, "请输入操作人", "操作人姓名不能为空")
            return

        date_str = date_edit.date().toString("yyyy-MM-dd")
        project = cb_project.currentData() or ""
        remark = remark_edit.text().strip()

        # 统一经 InventoryService（含库存预检、原子扣减、流水与项目用料记录）
        from services import InventoryService
        if io_type == "入库":
            ok = InventoryService.stock_in(
                code, qty, operator=operator, unit_price=unit_price,
                remark=remark, date=date_str,
            )
            if not ok:
                show_error_message(self, "入库失败",
                    "请确认物料是否存在、数量是否大于 0")
                return
        else:  # 出库
            if project:
                mat = material_map.get(code, {})
                ok = InventoryService.add_project_material(
                    project_id=project, material_code=code,
                    name=mat.get("name", ""), spec=mat.get("spec", ""),
                    unit=mat.get("unit", ""), qty=qty, unit_price=unit_price,
                    operator=operator, location="", date=date_str, remark=remark,
                )
            else:
                ok = InventoryService.stock_out(
                    code, qty, operator=operator, unit_price=unit_price,
                    remark=remark, date=date_str,
                )
            if not ok:
                show_error_message(self, "出库失败",
                    "库存不足或物料不存在，请确认库存与数量")
                return

        show_success_message(self, f"{io_type}成功",
            f"物料：{cb_material.currentText()}\n数量：{qty}\n单价：¥{unit_price:.2f}\n小计：¥{qty * unit_price:.2f}\n操作人：{operator}")
        self._search_stock()
        self._update_status()

    # ── 批量导入 ────────────────────────────────────────────────────

    def _bulk_import_materials(self, items):
        """通用批量导入物料数据。

        Args:
            items: 物料字典列表，每项含 code/name/spec/unit/stock/warning/category/unit_price
        Returns:
            int: 成功导入数量
        """
        from db import bulk_upsert_materials
        return bulk_upsert_materials(items)

    def _import_excel(self):
        """从 Excel 导入物料数据"""
        path, _ = QFileDialog.getOpenFileName(
            self, "选择导入文件", "", "Excel (*.xlsx *.xls);;CSV (*.csv)")
        if not path:
            return
        success, errors = import_materials_from_excel(path)
        if not success:
            show_warning_message(self, "无数据", "未找到有效物料数据")
            return
        try:
            imported = self._bulk_import_materials(success)
            show_success_message(self, "导入成功", f"共导入 {imported} 条物料数据")
            if errors:
                logger.warning("导入物料时部分行被跳过: %s", "; ".join(errors[:5]))
        except Exception as e:
            show_error_message(self, "导入失败", f"请检查文件格式是否正确\n{str(e)}")
            return
        self._search_stock()
        self._update_status()

    def _import_db(self):
        """从备份数据库导入库存数据"""
        path, _ = QFileDialog.getOpenFileName(
            self, "选择备份数据库", "", "SQLite DB (*.db *.sqlite)")
        if not path:
            return
        success, errors = import_materials_from_backup_db(path)
        if not success:
            show_warning_message(self, "无数据", errors[0] if errors else "备份数据库中没有物料数据")
            return
        try:
            imported = self._bulk_import_materials(success)
            show_success_message(self, "导入成功", f"从备份导入 {imported} 条物料数据")
        except Exception as e:
            show_error_message(self, "导入失败", str(e))
            return
        self._search_stock()
        self._update_status()

    # ── 导出 ─────────────────────────────────────────────────────────

    def _export_stock(self):
        """导出库存清单到 Excel"""
        path, _ = QFileDialog.getSaveFileName(
            self, "导出库存清单",
            f"库存清单_{datetime.now().strftime('%Y%m%d')}.xlsx",
            "Excel (*.xlsx)")
        if not path:
            return
        try:
            from db import get_materials
            rows = get_materials()
            if export_stock_to_excel(rows, path):
                show_success_message(self, "导出成功", f"库存清单已导出：\n{path}")
            else:
                show_error_message(self, "导出失败", "请安装 openpyxl：pip install openpyxl")
        except Exception as e:
            show_error_message(self, "导出失败", str(e))

    def _export_history(self):
        """导出库存变动记录到 Excel"""
        path, _ = QFileDialog.getSaveFileName(
            self, "导出进出记录",
            f"库存记录_{datetime.now().strftime('%Y%m%d')}.xlsx",
            "Excel (*.xlsx)")
        if not path:
            return
        try:
            from db import get_transactions, STOCK_TYPE_DISPLAY as _type_cn
            rows = get_transactions()
            for r in rows:
                r["type"] = _type_cn.get(r.get("type"), r.get("type"))
            if export_history_to_excel(rows, path):
                show_success_message(self, "导出成功", f"库存记录已导出：\n{path}")
            else:
                show_error_message(self, "导出失败", "请安装 openpyxl：pip install openpyxl")
        except Exception as e:
            show_error_message(self, "导出失败", str(e))
