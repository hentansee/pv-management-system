"""
项目物料清单 Tab — 替代原来的设备配置 Tab

工作流：
1. 施工队领料 → 从库存选物料 → 输入数量 → 确认领料
   - 自动扣库存（materials.stock -= qty）
   - 自动写流水（stock_transactions）
   - 自动记录到项目物料清单（project_materials）
2. 可多次分批领料，同物料不同批次不同单价
3. 修改/删除物料行时自动调整库存
4. Cost Tab 直接读 project_materials 表汇总
"""
import logging

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QComboBox, QDoubleSpinBox, QSpinBox, QLineEdit, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QGroupBox,
)
from PySide6.QtCore import Qt

from tabs.base_tab import BaseTab
from db import get_material, get_project_materials_detail, get_project_material_total
from services.inventory_service import InventoryService
from utils import show_warning_message, show_success_message, confirm_action
from event_bus import EventBus

logger = logging.getLogger(__name__)


class DeviceTab(BaseTab):
    """项目物料清单 Tab"""

    def __init__(self, parent=None):
        self._editing_id = None  # 正在编辑的 project_materials.id
        self._selected_material = None  # 从库存选择的物料 dict
        super().__init__(parent=parent)

    def init_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(8)

        # ===== 领料表单 =====
        form_group = QGroupBox("施工领料")
        form_group.setStyleSheet("""
            QGroupBox { font-weight: bold; font-size: 12px; border: 1px solid #d0d7de;
                         border-radius: 6px; margin-top: 8px; padding: 12px 8px 8px; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
        """)
        form_layout = QFormLayout(form_group)
        form_layout.setSpacing(6)
        form_layout.setContentsMargins(8, 12, 8, 8)

        # 物料选择
        mat_row = QWidget()
        mat_hl = QHBoxLayout(mat_row)
        mat_hl.setContentsMargins(0, 0, 0, 0)
        self.btn_pick = QPushButton("📋 从库存选料")
        self.btn_pick.setStyleSheet(
            "background:#66BB6A; color:white; padding:6px 16px; border-radius:4px; font-weight:bold;"
        )
        self.btn_pick.clicked.connect(self._on_pick_material)
        mat_hl.addWidget(self.btn_pick)
        self.pick_label = QLabel("未选择物料")
        self.pick_label.setStyleSheet("color:#888; font-size:11px; padding-left:8px;")
        mat_hl.addWidget(self.pick_label, 1)
        form_layout.addRow("物料:", mat_row)

        # 名称（只读）
        self.mat_name = QLineEdit()
        self.mat_name.setReadOnly(True)
        self.mat_name.setPlaceholderText("从库存选择后自动填充")
        form_layout.addRow("名称:", self.mat_name)

        # 规格（只读）
        self.mat_spec = QLineEdit()
        self.mat_spec.setReadOnly(True)
        form_layout.addRow("规格:", self.mat_spec)

        # 单位
        self.mat_unit = QLineEdit()
        self.mat_unit.setReadOnly(True)
        self.mat_unit.setMaximumWidth(80)
        form_layout.addRow("单位:", self.mat_unit)

        # 数量
        self.mat_qty = QSpinBox()
        self.mat_qty.setRange(1, 999999)
        self.mat_qty.setValue(1)
        form_layout.addRow("数量:", self.mat_qty)

        # 单价 + 策略切换
        price_row = QWidget()
        price_hl = QHBoxLayout(price_row)
        price_hl.setContentsMargins(0, 0, 0, 0)
        self.mat_price = QDoubleSpinBox()
        self.mat_price.setRange(0, 99999999)
        self.mat_price.setDecimals(2)
        self.mat_price.setPrefix("¥ ")
        self.mat_price.setValue(0.0)
        price_hl.addWidget(self.mat_price, 1)
        self.price_mode = QComboBox()
        self.price_mode.addItems(["使用最新库存价", "手动输入价格"])
        self.price_mode.currentIndexChanged.connect(self._on_price_mode_changed)
        price_hl.addWidget(self.price_mode)
        form_layout.addRow("单价:", price_row)

        # 批次/备注
        self.mat_batch = QLineEdit()
        self.mat_batch.setPlaceholderText("如: 第一批、第二批 或 自定义备注")
        form_layout.addRow("批次/备注:", self.mat_batch)

        form_widget = QWidget()
        form_widget.setLayout(form_layout)
        outer.addWidget(form_widget)

        # ===== 操作按钮 =====
        btn_row = QHBoxLayout()
        self.btn_confirm = QPushButton("✅ 确认领料")
        self.btn_confirm.setStyleSheet(
            "background:#2196F3; color:white; font-weight:bold; padding:8px 24px; border-radius:4px;"
        )
        self.btn_confirm.clicked.connect(self._on_confirm)
        self.btn_update = QPushButton("🔄 更新数量")
        self.btn_update.setStyleSheet(
            "background:#FF9800; color:white; padding:8px 24px; border-radius:4px;"
        )
        self.btn_update.clicked.connect(self._on_update_qty)
        self.btn_update.setEnabled(False)
        self.btn_update.setVisible(False)
        self.btn_delete = QPushButton("🗑️ 删除此行")
        self.btn_delete.setStyleSheet(
            "background:#f44336; color:white; padding:8px 24px; border-radius:4px;"
        )
        self.btn_delete.clicked.connect(self._on_delete_row)
        self.btn_delete.setEnabled(False)
        self.btn_delete.setVisible(False)
        self.btn_cancel = QPushButton("取消编辑")
        self.btn_cancel.clicked.connect(self._cancel_edit)
        self.btn_cancel.setVisible(False)
        btn_row.addWidget(self.btn_confirm)
        btn_row.addWidget(self.btn_update)
        btn_row.addWidget(self.btn_delete)
        btn_row.addWidget(self.btn_cancel)
        btn_row.addStretch()
        outer.addLayout(btn_row)

        # ===== 物料清单表格 =====
        outer.addWidget(QLabel("项目物料明细:"))
        self.bom_table = QTableWidget(0, 9)
        self.bom_table.setHorizontalHeaderLabels(
            ["ID", "领料时间", "名称", "规格", "单位", "数量", "单价", "合计", "批次/备注"]
        )
        self.bom_table.setColumnHidden(0, True)
        self.bom_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.bom_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.bom_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.bom_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.bom_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        self.bom_table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeToContents)
        self.bom_table.horizontalHeader().setSectionResizeMode(7, QHeaderView.ResizeToContents)
        self.bom_table.horizontalHeader().setSectionResizeMode(8, QHeaderView.Stretch)
        self.bom_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.bom_table.setSelectionMode(QTableWidget.SingleSelection)
        self.bom_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.bom_table.setAlternatingRowColors(True)
        self.bom_table.itemSelectionChanged.connect(self._on_row_selected)
        outer.addWidget(self.bom_table, stretch=1)

        # ===== 底部合计 =====
        self.total_label = QLabel("物料合计: ¥0.00")
        self.total_label.setStyleSheet(
            "color:#1a6b2a; font-weight:bold; font-size:14px; padding:6px;"
        )
        outer.addWidget(self.total_label)

    # ──────── 表单操作 ────────

    def _on_pick_material(self):
        """从库存选料并填充表单"""
        from ui.material_picker_dialog import MaterialPickerDialog

        dlg = MaterialPickerDialog(self)
        if dlg.exec():
            mat = dlg.selected_material
            if mat:
                self._selected_material = mat
                self.mat_name.setText(mat.get("name", ""))
                self.mat_spec.setText(mat.get("spec", ""))
                # 查单位
                unit = "个"
                try:
                    row = get_material(mat["code"])
                    if row:
                        unit = row.get("unit", "个") or "个"
                except Exception:
                    pass
                self.mat_unit.setText(unit)
                # 自动填入最新单价
                self.mat_price.setValue(mat["unit_price"])
                self.price_mode.setCurrentIndex(0)  # 使用最新库存价
                stock_str = mat.get("stock", "?")
                self.pick_label.setText(f"✅ 已选: {mat['name']}  (库存: {stock_str})")
                self.pick_label.setStyleSheet("color:#2E7D32; font-size:11px; padding-left:8px;")
                EventBus.instance().status_message.emit(
                    f"已从库存选择: {mat['name']}  最新价 ¥{mat['unit_price']:.2f}", 3000
                )

    def _on_price_mode_changed(self, idx):
        """切换单价策略"""
        self.mat_price.setReadOnly(idx == 0)
        if idx == 0 and self._selected_material:
            self.mat_price.setValue(self._selected_material["unit_price"])

    def _clear_form(self):
        """清空表单，回到领料模式"""
        self._selected_material = None
        self._editing_id = None
        self.mat_name.clear()
        self.mat_spec.clear()
        self.mat_unit.clear()
        self.mat_qty.setValue(1)
        self.mat_price.setValue(0.0)
        self.mat_price.setReadOnly(False)
        self.mat_batch.clear()
        self.price_mode.setCurrentIndex(1)  # 默认手动
        self.pick_label.setText("未选择物料")
        self.pick_label.setStyleSheet("color:#888; font-size:11px; padding-left:8px;")

        self.btn_confirm.setEnabled(True)
        self.btn_confirm.setVisible(True)
        self.btn_update.setEnabled(False)
        self.btn_update.setVisible(False)
        self.btn_delete.setEnabled(False)
        self.btn_delete.setVisible(False)
        self.btn_cancel.setVisible(False)

    def _cancel_edit(self):
        self._clear_form()

    # ──────── 核心操作 ────────

    def _on_confirm(self):
        """确认领料 → 写入 project_materials + 扣库存 + 写流水"""
        if not self._selected_material:
            show_warning_message(self, "未选物料", "请先从库存选择物料！")
            return
        if not self.project:
            show_warning_message(self, "未选项目", "请先在左侧选择项目！")
            return

        mat = self._selected_material
        qty = self.mat_qty.value()
        price = self.mat_price.value()
        batch = self.mat_batch.text().strip()

        if qty <= 0 or price <= 0:
            show_warning_message(self, "参数错误", "数量和单价必须大于 0！")
            return

        ok = InventoryService.add_project_material(
            project_id=self.project.name,
            material_code=mat["code"],
            name=mat["name"],
            spec=mat.get("spec", ""),
            unit=self.mat_unit.text(),
            qty=qty,
            unit_price=price,
            batch=batch,
            operator="",
        )

        if ok:
            show_success_message(self, "领料成功", f"{mat['name']} × {qty} 已从库存出库")
            self._clear_form()
            self._refresh_table()
        else:
            show_warning_message(self, "领料失败", "库存不足，请检查库存量！")

    def _on_update_qty(self):
        """修改选中行的数量，自动调整库存差额"""
        if self._editing_id is None:
            return
        new_qty = self.mat_qty.value()
        if new_qty <= 0:
            show_warning_message(self, "参数错误", "数量必须大于 0！")
            return

        ok = InventoryService.update_project_material_qty(self._editing_id, new_qty)
        if ok:
            show_success_message(self, "更新成功", f"数量已更新为 {new_qty}，库存已自动调整")
            self._cancel_edit()
            self._refresh_table()
        else:
            show_warning_message(self, "更新失败", "库存不足或数据异常，请检查！")

    def _on_delete_row(self):
        """删除选中行，自动归还库存"""
        if self._editing_id is None:
            return
        if not confirm_action(self, "确认删除", "确定删除此领料记录？库存将自动归还。"):
            return

        ok = InventoryService.delete_project_material(self._editing_id)
        if ok:
            show_success_message(self, "删除成功", "领料记录已删除，库存已自动归还")
            self._cancel_edit()
            self._refresh_table()
        else:
            show_warning_message(self, "删除失败", "数据异常，请检查日志")

    def _on_row_selected(self):
        """选中表格行 → 进入编辑模式"""
        row = self.bom_table.currentRow()
        if row < 0:
            return

        pm_id_item = self.bom_table.item(row, 0)
        if not pm_id_item:
            return
        pm_id = int(pm_id_item.text())

        name = self.bom_table.item(row, 2).text()
        spec = self.bom_table.item(row, 3).text() or ""
        unit = self.bom_table.item(row, 4).text() or ""
        qty_text = self.bom_table.item(row, 5).text()
        price_text = self.bom_table.item(row, 6).text().replace("¥", "").replace(",", "").strip()
        batch = self.bom_table.item(row, 8).text() or ""

        try:
            qty = int(qty_text) if qty_text.isdigit() else 1
            price = float(price_text)
        except ValueError:
            return

        # 填充表单，锁定物料选择
        self._selected_material = None
        self.mat_name.setText(name)
        self.mat_spec.setText(spec)
        self.mat_unit.setText(unit)
        self.mat_qty.setValue(qty)
        self.mat_price.setValue(price)
        self.mat_price.setReadOnly(True)
        self.mat_batch.setText(batch)
        self.price_mode.setCurrentIndex(1)
        self.pick_label.setText(f"✏️ 编辑: {name}  (ID:{pm_id})")
        self.pick_label.setStyleSheet("color:#E65100; font-size:11px; padding-left:8px;")

        self._editing_id = pm_id
        self.btn_confirm.setEnabled(False)
        self.btn_confirm.setVisible(False)
        self.btn_update.setEnabled(True)
        self.btn_update.setVisible(True)
        self.btn_delete.setEnabled(True)
        self.btn_delete.setVisible(True)
        self.btn_cancel.setVisible(True)

    # ──────── 数据加载 ────────

    def _refresh_table(self):
        """刷新物料清单表格"""
        if not self.project:
            self.bom_table.setRowCount(0)
            self.total_label.setText("物料合计: ¥0.00")
            return

        rows = get_project_materials_detail(self.project.name)
        self.bom_table.setRowCount(len(rows))

        for i, r in enumerate(rows):
            self.bom_table.setItem(i, 0, QTableWidgetItem(str(r["id"])))
            created = r.get("created_at", "") or ""
            if len(created) >= 10:
                created = created[:10]
            self.bom_table.setItem(i, 1, QTableWidgetItem(created))
            self.bom_table.setItem(i, 2, QTableWidgetItem(r["name"]))
            self.bom_table.setItem(i, 3, QTableWidgetItem(r.get("spec", "") or ""))
            self.bom_table.setItem(i, 4, QTableWidgetItem(r.get("unit", "") or ""))

            qty_item = QTableWidgetItem(str(r["qty"]))
            qty_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.bom_table.setItem(i, 5, qty_item)

            price_item = QTableWidgetItem(f"¥{r['unit_price']:,.2f}")
            price_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.bom_table.setItem(i, 6, price_item)

            total_item = QTableWidgetItem(f"¥{r['total_price']:,.2f}")
            total_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.bom_table.setItem(i, 7, total_item)

            self.bom_table.setItem(i, 8, QTableWidgetItem(r.get("batch", "") or ""))

        total = get_project_material_total(self.project.name)
        self.total_label.setText(f"物料合计: ¥{total:,.2f}")

    # ──────── BaseTab 接口 ────────

    def load_data(self):
        self._refresh_table()

    def save_data(self):
        pass  # 数据直接写数据库，不经过 Project JSON

    def clear(self):
        self.bom_table.setRowCount(0)
        self._clear_form()
        self.total_label.setText("物料合计: ¥0.00")

    def set_project(self, project):
        self.project = project
        self.load_data()
