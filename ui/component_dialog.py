"""
组件库选择对话框 — 从 pv_specs 数据库查询并选择设备

支持类别：
  - pv_module: 光伏组件（显示功率/尺寸/电气参数）
  - inverter: 逆变器（显示额定功率/MPPT/效率）
  - cable: 交直流电缆（显示截面/载流量/材质）

用法：
    dialog = ComponentDialog("pv_module", self)
    dialog.product_selected.connect(self.on_product_selected)
    dialog.exec()

    def on_product_selected(self, data):
        print(data['brand'], data['model'], data.get('power'))
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QLineEdit,
    QListWidget, QListWidgetItem, QTextEdit, QPushButton, QSplitter
)
from PySide6.QtCore import Qt, Signal
from typing import Dict, Any, Optional

from db import get_pv_specs, get_pv_brands, get_pv_spec

# 类别映射：内部名 → 显示名
CATEGORY_LABELS = {
    "pv_module": "光伏组件",
    "inverter": "逆变器",
    "dc_cable": "直流线缆",
    "ac_cable": "交流线缆",
    "steel": "钢材类",
    "box": "并网箱",
    "anti": "防逆流装置",
}

# 显示名 → 内部名
CATEGORY_KEYS = {v: k for k, v in CATEGORY_LABELS.items()}


class ComponentDialog(QDialog):
    """组件库浏览/选择对话框"""
    product_selected = Signal(dict)

    def __init__(self, category: str = "pv_module", parent=None):
        super().__init__(parent)
        self.category = category
        self._current_product: Optional[Dict] = None
        self._all_products: list = []
        label = CATEGORY_LABELS.get(category, category)
        self.setWindowTitle(f"设备选型 - {label}")
        self.resize(720, 520)
        self._init_ui()
        self._load_data()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        # 顶部筛选栏
        top = QHBoxLayout()
        top.addWidget(QLabel("品牌:"))
        self.brand_combo = QComboBox()
        self.brand_combo.addItem("全部品牌")
        self.brand_combo.currentTextChanged.connect(self._on_filter)
        top.addWidget(self.brand_combo)
        top.addWidget(QLabel("搜索:"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("输入型号或品牌关键词...")
        self.search_input.textChanged.connect(self._on_filter)
        top.addWidget(self.search_input, 1)
        layout.addLayout(top)

        # 分割：左侧列表 + 右侧详情
        splitter = QSplitter(Qt.Horizontal)
        self.product_list = QListWidget()
        self.product_list.currentRowChanged.connect(self._on_select)
        splitter.addWidget(self.product_list)
        self.detail_area = QTextEdit()
        self.detail_area.setReadOnly(True)
        splitter.addWidget(self.detail_area)
        splitter.setSizes([360, 360])
        layout.addWidget(splitter, 1)

        # 底部按钮
        btn_row = QHBoxLayout()
        self.stats_label = QLabel()
        btn_row.addWidget(self.stats_label)
        btn_row.addStretch()
        self.select_btn = QPushButton("✅ 选择此设备")
        self.select_btn.clicked.connect(self._on_confirm)
        self.select_btn.setEnabled(False)
        btn_row.addWidget(self.select_btn)
        layout.addLayout(btn_row)

    def _load_data(self):
        """从数据库加载设备列表"""
        self._all_products = get_pv_specs(category=self.category)

        # 填充品牌筛选
        brands = get_pv_brands(category=self.category)
        self.brand_combo.blockSignals(True)
        self.brand_combo.clear()
        self.brand_combo.addItem("全部品牌")
        for b in brands:
            self.brand_combo.addItem(b)
        self.brand_combo.blockSignals(False)

        self._refresh_list()

    def _refresh_list(self):
        """刷新产品列表"""
        self.product_list.clear()
        brand_filter = self.brand_combo.currentText()
        keyword = self.search_input.text().strip().lower()

        filtered = self._all_products
        if brand_filter and brand_filter != "全部品牌":
            filtered = [p for p in filtered if p.get('brand') == brand_filter]
        if keyword:
            filtered = [
                p for p in filtered
                if keyword in p.get('id', '').lower()
                or keyword in p.get('brand', '').lower()
                or keyword in p.get('model', '').lower()
            ]

        for p in filtered:
            label = self._format_list_label(p)
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, p)
            self.product_list.addItem(item)

        self.stats_label.setText(f"共 {len(filtered)} 个产品")

    @staticmethod
    def _format_list_label(p: dict) -> str:
        """格式化列表项文本"""
        parts = [p.get('brand', ''), p.get('id', '')]
        power = p.get('power', 0) or p.get('rated_power', 0)
        if power:
            unit = 'W' if p.get('power') else 'kW'
            parts.append(f"{power}{unit}")
        return "  |  ".join(parts)

    def _on_filter(self):
        self._refresh_list()

    def _on_select(self, row: int):
        if row >= 0:
            item = self.product_list.item(row)
            if item:
                data = item.data(Qt.UserRole)
                self._show_detail(data)
                self.select_btn.setEnabled(True)
                self._current_product = data
        else:
            self.select_btn.setEnabled(False)

    def _show_detail(self, data: Dict[str, Any]):
        """渲染右侧详情面板"""
        lines = []
        brand = data.get('brand', '')
        model = data.get('id', '')
        lines.append(f"品牌: {brand}")
        lines.append(f"型号: {model}")

        cat = data.get('category', self.category)
        if cat == 'pv_module':
            power = data.get('power', 0)
            length_raw = data.get('length', 0)
            width_raw = data.get('width', 0)
            voc = data.get('voc', 0)
            isc = data.get('isc', 0)
            vmp = data.get('vmp', 0)
            imp = data.get('imp', 0)
            lines.append(f"额定功率: {power}W")
            if length_raw and width_raw:
                area_m2 = (length_raw * width_raw) / 1_000_000
                eff = power / (area_m2 * 1000) * 100 if area_m2 > 0 else 0
                lines.append(f"尺寸: {length_raw:.0f}×{width_raw:.0f}mm")
                lines.append(f"面积: {area_m2:.3f}m²  效率: {eff:.1f}%")
            if voc or isc:
                lines.append(f"Voc: {voc}V  Isc: {isc}A")
            if vmp or imp:
                lines.append(f"Vmp: {vmp}V  Imp: {imp}A")

        elif cat == 'inverter':
            rp = data.get('rated_power', 0)
            mppt = data.get('mppt_count', 0)
            eff = data.get('efficiency', 0)
            vdc = data.get('max_dc_voltage', 0)
            lines.append(f"额定功率: {rp}kW")
            if mppt:
                lines.append(f"MPPT 数量: {mppt}")
            if eff:
                lines.append(f"最高效率: {eff}%")
            if vdc:
                lines.append(f"最大直流电压: {vdc}V")

        elif cat in ('dc_cable', 'ac_cable'):
            section = data.get('section', '')
            material = data.get('material', '')
            ampacity = data.get('ampacity', 0)
            voltage = data.get('voltage', 0)
            cable_type = data.get('type', '')
            lines.append(f"类型: {cable_type}")
            lines.append(f"截面: {section}  材质: {material}")
            if ampacity:
                lines.append(f"载流量: {ampacity}A")
            if voltage:
                lines.append(f"额定电压: {voltage}V")

        elif cat == 'box':
            rated_current = data.get('rated_current', '')
            rated_voltage = data.get('rated_voltage', '')
            enclosure = data.get('enclosure', '')
            lines.append(f"额定电流: {rated_current}")
            lines.append(f"额定电压: {rated_voltage}")
            if enclosure:
                lines.append(f"防护等级: {enclosure}")

        elif cat == 'anti':
            rated_power = data.get('rated_power', '')
            voltage = data.get('voltage', '')
            protection = data.get('protection', '')
            lines.append(f"额定功率: {rated_power}")
            lines.append(f"电压等级: {voltage}")
            if protection:
                lines.append(f"保护功能: {protection}")

        elif cat == 'steel':
            steel_type = data.get('type', '')
            spec = data.get('spec', '')
            material = data.get('material', '')
            length = data.get('length', '')
            weight = data.get('unit_weight', '')
            pkg = data.get('package', '')
            lines.append(f"类型: {steel_type}")
            lines.append(f"规格: {spec}")
            if material:
                lines.append(f"材质: {material}")
            if length:
                lines.append(f"长度: {length}")
            if weight:
                lines.append(f"米重: {weight}")
            if pkg:
                lines.append(f"包装: {pkg}")

        self.detail_area.setPlainText("\n".join(lines) if lines else "无详细参数")

    def _on_confirm(self):
        if self._current_product:
            self.product_selected.emit(self._current_product)
            self.accept()
