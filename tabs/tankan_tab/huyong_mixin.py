"""踏勘 — 户用模式 Mixin。

Phase 2.6: 从 tankan_tab/__init__.py 拆分。
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QGroupBox,
    QComboBox, QLineEdit, QDoubleSpinBox, QSpinBox, QLabel,
)
from config import RangeConfig, ComponentConfig
from services.equipment_catalog import (
    get_panel_presets, get_inverter_presets,
    format_panel_display, format_inverter_display,
)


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

        # 组件型号（接设备参数库，与工商模式一致）
        self.hy_panel_model = QComboBox(); self.hy_panel_model.setEditable(True)
        for p in get_panel_presets():
            self.hy_panel_model.addItem(format_panel_display(p), p)
        self.hy_panel_model.addItem("其他（可手动输入）")
        self.hy_panel_model.currentIndexChanged.connect(self._on_hy_panel_model_changed)
        self.hy_panel_length = QDoubleSpinBox(); self.hy_panel_length.setRange(0.5, 5); self.hy_panel_length.setDecimals(3); self.hy_panel_length.setValue(ComponentConfig.DEFAULT_PANEL_LENGTH); self.hy_panel_length.setSuffix(" m")
        self.hy_panel_width = QDoubleSpinBox(); self.hy_panel_width.setRange(0.5, 3); self.hy_panel_width.setDecimals(3); self.hy_panel_width.setValue(ComponentConfig.DEFAULT_PANEL_WIDTH); self.hy_panel_width.setSuffix(" m")
        self.hy_panel_power = QSpinBox(); self.hy_panel_power.setRange(ComponentConfig.POWER_MIN, ComponentConfig.POWER_MAX); self.hy_panel_power.setValue(ComponentConfig.DEFAULT_PANEL_POWER); self.hy_panel_power.setSuffix(" W")
        self.hy_panel_power.valueChanged.connect(self._recalc_install_power)

        # 逆变器型号（户用此前缺失，现补上与工商模式一致的选型联动）
        self.hy_inverter_model = QComboBox(); self.hy_inverter_model.setEditable(True)
        for inv in get_inverter_presets():
            self.hy_inverter_model.addItem(format_inverter_display(inv), inv)
        self.hy_inverter_model.addItem("其他（可手动输入）")
        self.hy_inverter_model.currentIndexChanged.connect(self._on_hy_inverter_model_changed)
        self.hy_inv_power_label = QLabel("—"); self.hy_inv_power_label.setStyleSheet("color:#047857; font-weight:bold;")
        self.hy_inv_dc_label = QLabel("—"); self.hy_inv_dc_label.setStyleSheet("color:#047857; font-weight:bold;")
        self.hy_inv_mppt_label = QLabel("—"); self.hy_inv_mppt_label.setStyleSheet("color:#047857; font-weight:bold;")
        self.hy_inv_eff_label = QLabel("—"); self.hy_inv_eff_label.setStyleSheet("color:#047857; font-weight:bold;")

        self.panel_count = QSpinBox(); self.panel_count.setRange(0, 9999)
        self.panel_count.valueChanged.connect(self._recalc_install_power)
        self.install_power = QDoubleSpinBox(); self.install_power.setRange(0, 99999); self.install_power.setSuffix("kW"); self.install_power.setDecimals(2)
        fl3.addRow("预估安装面积", self.install_area)
        fl3.addRow("组件型号", self.hy_panel_model)
        fl3.addRow("单块板长度", self.hy_panel_length)
        fl3.addRow("单块板宽度", self.hy_panel_width)
        fl3.addRow("单块板容量", self.hy_panel_power)
        fl3.addRow("逆变器型号", self.hy_inverter_model)
        fl3.addRow("额定功率", self.hy_inv_power_label)
        fl3.addRow("最大直流电压", self.hy_inv_dc_label)
        fl3.addRow("MPPT 数量", self.hy_inv_mppt_label)
        fl3.addRow("效率", self.hy_inv_eff_label)
        fl3.addRow("预估组件数量", self.panel_count)
        fl3.addRow("预估装机容量", self.install_power)

        lo.addWidget(gb_basic); lo.addWidget(gb_roof); lo.addWidget(gb_install)
        return w

    def _on_hy_panel_model_changed(self, idx):
        if idx < 0:
            return
        p = self.hy_panel_model.itemData(idx)
        if isinstance(p, dict):
            # pv_specs 中 length/width 单位为 mm，UI 显示为 m
            self.hy_panel_length.setValue(p.get("length", self.hy_panel_length.value() * 1000) / 1000.0)
            self.hy_panel_width.setValue(p.get("width", self.hy_panel_width.value() * 1000) / 1000.0)
            self.hy_panel_power.setValue(p.get("power", self.hy_panel_power.value()))
        self._recalc_install_power()

    def _on_hy_inverter_model_changed(self, idx):
        if idx < 0:
            return
        inv = self.hy_inverter_model.itemData(idx)
        if isinstance(inv, dict):
            self.hy_inv_power_label.setText(f"{inv.get('rated_power', 0)} kW")
            self.hy_inv_dc_label.setText(f"{inv.get('max_dc_voltage', 0)} V")
            self.hy_inv_mppt_label.setText(str(inv.get('mppt_count', 0)))
            self.hy_inv_eff_label.setText(f"{inv.get('efficiency', 0)} %")
        else:
            self.hy_inv_power_label.setText("—")
            self.hy_inv_dc_label.setText("—")
            self.hy_inv_mppt_label.setText("—")
            self.hy_inv_eff_label.setText("—")

    def _recalc_install_power(self):
        """根据组件数量和单块板容量自动计算预估装机容量（kW）。"""
        total = self.panel_count.value() * self.hy_panel_power.value() / 1000.0
        self.install_power.setValue(total)

    def _set_hy_panel_model_by_text(self, text, fallback_length=0, fallback_width=0, fallback_power=0):
        """按已保存文本定位组件型号下拉项；命中则触发联动回填，未命中保留自定义文本。"""
        for i in range(self.hy_panel_model.count()):
            if self.hy_panel_model.itemText(i) == text:
                if self.hy_panel_model.currentIndex() == i:
                    # setCurrentIndex 对当前 index 不发射信号，需手动回填
                    self._on_hy_panel_model_changed(i)
                else:
                    self.hy_panel_model.setCurrentIndex(i)
                return
        self.hy_panel_model.setEditText(text)
        self.hy_panel_length.setValue(fallback_length)
        self.hy_panel_width.setValue(fallback_width)
        self.hy_panel_power.setValue(fallback_power)

    def _set_hy_inverter_model_by_text(self, text, fallback_power=0, fallback_dc=0, fallback_mppt=0, fallback_eff=0):
        """按已保存文本定位逆变器型号下拉项；命中则触发联动回填，未命中保留自定义文本。"""
        for i in range(self.hy_inverter_model.count()):
            if self.hy_inverter_model.itemText(i) == text:
                if self.hy_inverter_model.currentIndex() == i:
                    self._on_hy_inverter_model_changed(i)
                else:
                    self.hy_inverter_model.setCurrentIndex(i)
                return
        self.hy_inverter_model.setEditText(text)
        self.hy_inv_power_label.setText(f"{fallback_power} kW" if fallback_power else "—")
        self.hy_inv_dc_label.setText(f"{fallback_dc} V" if fallback_dc else "—")
        self.hy_inv_mppt_label.setText(str(fallback_mppt) if fallback_mppt else "—")
        self.hy_inv_eff_label.setText(f"{fallback_eff} %" if fallback_eff else "—")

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
        pm = getattr(tankan, "panel_model", "") or getattr(tankan, "panel_spec", "")
        self._set_hy_panel_model_by_text(
            pm,
            getattr(tankan, "panel_length", 0),
            getattr(tankan, "panel_width", 0),
            getattr(tankan, "panel_power", 0),
        )
        self._set_hy_inverter_model_by_text(
            getattr(tankan, "inverter_model", ""),
            getattr(tankan, "inverter_power", 0),
            getattr(tankan, "inverter_max_dc_voltage", 0),
            getattr(tankan, "inverter_mppt_count", 0),
            getattr(tankan, "inverter_efficiency", 0),
        )
        # 用当前已回填/已加载的功率重算装机容量，确保旧数据也一致
        self._recalc_install_power()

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
        pm_text = self.hy_panel_model.currentText()
        tankan.panel_model = pm_text.split("|")[0].strip() if "|" in pm_text else pm_text
        tankan.panel_spec = pm_text  # 兼容旧字段
        tankan.panel_length = self.hy_panel_length.value()
        tankan.panel_width = self.hy_panel_width.value()
        tankan.panel_power = self.hy_panel_power.value()
        inv_text = self.hy_inverter_model.currentText()
        tankan.inverter_model = inv_text
        inv = self.hy_inverter_model.itemData(self.hy_inverter_model.currentIndex())
        if isinstance(inv, dict):
            tankan.inverter_power = inv.get('rated_power', 0)
            tankan.inverter_max_dc_voltage = inv.get('max_dc_voltage', 0)
            tankan.inverter_mppt_count = inv.get('mppt_count', 0)
            tankan.inverter_efficiency = inv.get('efficiency', 0)
        else:
            tankan.inverter_power = 0.0
            tankan.inverter_max_dc_voltage = 0.0
            tankan.inverter_mppt_count = 0
            tankan.inverter_efficiency = 0.0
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
        self.hy_panel_model.setEditText("")
        self.hy_panel_length.setValue(ComponentConfig.DEFAULT_PANEL_LENGTH)
        self.hy_panel_width.setValue(ComponentConfig.DEFAULT_PANEL_WIDTH)
        self.hy_panel_power.setValue(ComponentConfig.DEFAULT_PANEL_POWER)
        self.hy_inverter_model.setEditText("")
        self.hy_inv_power_label.setText("—")
        self.hy_inv_dc_label.setText("—")
        self.hy_inv_mppt_label.setText("—")
        self.hy_inv_eff_label.setText("—")
        self.install_power.setValue(0)
