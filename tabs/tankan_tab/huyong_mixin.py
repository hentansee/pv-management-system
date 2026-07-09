"""踏勘 — 户用模式 Mixin。

Phase 2.6: 从 tankan_tab/__init__.py 拆分。
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QGroupBox,
    QComboBox, QLineEdit, QDoubleSpinBox, QSpinBox,
)
from config import RangeConfig


class HuyongMixin:
    """户用模式踏勘的 UI 构建与数据存取。

    宿主类需提供 self.project。
    """

    def _build_huyong_widget(self):
        """构建户用模式的踏勘信息 UI"""
        w = QWidget()
        lo = QVBoxLayout(w)
        lo.setContentsMargins(0, 0, 0, 0)

        gb_basic = QGroupBox("基本勘查信息")
        fl = QFormLayout(gb_basic)
        self.longitude = QLineEdit(); self.longitude.setPlaceholderText("请输入经度")
        self.latitude = QLineEdit(); self.latitude.setPlaceholderText("请输入纬度")
        self.house_floor = QComboBox(); self.house_floor.addItems(["","1层","2层","3层","4层及以上"])
        self.house_direction = QComboBox(); self.house_direction.addItems(["正南","南偏东","南偏西"])
        self.have_obstacle = QComboBox(); self.have_obstacle.addItems(["","有遮挡物","无遮挡物"])
        self.grid_distance = QDoubleSpinBox(); self.grid_distance.setRange(0, 9999); self.grid_distance.setSuffix("m")
        fl.addRow("经度", self.longitude)
        fl.addRow("纬度", self.latitude)
        fl.addRow("房屋层数", self.house_floor)
        fl.addRow("房屋朝向", self.house_direction)
        fl.addRow("是否有遮挡物", self.have_obstacle)
        fl.addRow("并网箱至并网点距离", self.grid_distance)

        gb_roof = QGroupBox("屋面信息")
        fl2 = QFormLayout(gb_roof)
        self.roof_type_detail = QComboBox(); self.roof_type_detail.addItems(["单坡阳光房","双坡房","平顶房","其他"])
        self.roof_panel_type = QComboBox(); self.roof_panel_type.addItems(["现浇板","预制板","木檩条","混凝土檩条","彩钢瓦"])
        self.roof_length = QDoubleSpinBox(); self.roof_length.setRange(0, RangeConfig.LENGTH_WIDTH_MAX); self.roof_length.setSuffix("m")
        self.roof_width = QDoubleSpinBox(); self.roof_width.setRange(0, RangeConfig.LENGTH_WIDTH_MAX); self.roof_width.setSuffix("m")
        fl2.addRow("屋面类型", self.roof_type_detail)
        fl2.addRow("屋面板类型", self.roof_panel_type)
        fl2.addRow("屋面长度", self.roof_length)
        fl2.addRow("屋面宽度", self.roof_width)

        gb_install = QGroupBox("预估安装信息")
        fl3 = QFormLayout(gb_install)
        self.install_area = QDoubleSpinBox(); self.install_area.setRange(0, 9999); self.install_area.setSuffix("㎡")
        self.panel_count = QSpinBox(); self.panel_count.setRange(0, 9999)
        self.panel_spec = QLineEdit(); self.panel_spec.setPlaceholderText("组件规格(W)")
        self.install_power = QDoubleSpinBox(); self.install_power.setRange(0, 99999); self.install_power.setSuffix("kW"); self.install_power.setDecimals(2)
        fl3.addRow("预估安装面积", self.install_area)
        fl3.addRow("预估组件数量", self.panel_count)
        fl3.addRow("组件规格", self.panel_spec)
        fl3.addRow("预估装机容量", self.install_power)

        lo.addWidget(gb_basic); lo.addWidget(gb_roof); lo.addWidget(gb_install)
        return w

    def _load_huyong_data(self, tankan):
        """从 tankan 对象加载户用数据到 UI。"""
        self.longitude.setText(getattr(tankan, "longitude", ""))
        self.latitude.setText(getattr(tankan, "latitude", ""))
        self.house_floor.setCurrentText(getattr(tankan, "house_floor", ""))
        self.house_direction.setCurrentText(getattr(tankan, "house_direction", "正南"))
        self.have_obstacle.setCurrentText(getattr(tankan, "have_obstacle", ""))
        self.grid_distance.setValue(getattr(tankan, "grid_distance", 0))
        self.roof_type_detail.setCurrentText(getattr(tankan, "roof_type_detail", ""))
        self.roof_panel_type.setCurrentText(getattr(tankan, "roof_panel_type", ""))
        self.roof_length.setValue(getattr(tankan, "roof_length", 0))
        self.roof_width.setValue(getattr(tankan, "roof_width", 0))
        self.install_area.setValue(getattr(tankan, "install_area", 0))
        self.panel_count.setValue(getattr(tankan, "panel_count", 0))
        self.panel_spec.setText(getattr(tankan, "panel_spec", ""))
        self.install_power.setValue(getattr(tankan, "install_power", 0))

    def _save_huyong_data(self, tankan):
        """从 UI 保存户用数据到 tankan 对象。"""
        tankan.longitude = self.longitude.text()
        tankan.latitude = self.latitude.text()
        tankan.house_floor = self.house_floor.currentText()
        tankan.house_direction = self.house_direction.currentText()
        tankan.have_obstacle = self.have_obstacle.currentText()
        tankan.grid_distance = self.grid_distance.value()
        tankan.roof_type_detail = self.roof_type_detail.currentText()
        tankan.roof_panel_type = self.roof_panel_type.currentText()
        tankan.roof_length = self.roof_length.value()
        tankan.roof_width = self.roof_width.value()
        tankan.install_area = self.install_area.value()
        tankan.panel_count = self.panel_count.value()
        tankan.panel_spec = self.panel_spec.text()
        tankan.install_power = self.install_power.value()

    def _clear_huyong_fields(self):
        """清空户用模式表单字段。"""
        self.longitude.clear()
        self.latitude.clear()
        self.house_floor.setCurrentIndex(0)
        self.house_direction.setCurrentIndex(0)
        self.have_obstacle.setCurrentIndex(0)
        self.grid_distance.setValue(0)
        self.roof_type_detail.setCurrentIndex(0)
        self.roof_panel_type.setCurrentIndex(0)
        self.roof_length.setValue(0)
        self.roof_width.setValue(0)
        self.install_area.setValue(0)
        self.panel_count.setValue(0)
        self.panel_spec.clear()
        self.install_power.setValue(0)
