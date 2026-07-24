"""踏勘 — 工商业模式 Mixin。

Phase 2.6: 从 tankan_tab/__init__.py 拆分。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QGroupBox,
    QComboBox, QLineEdit, QDoubleSpinBox, QSpinBox,
    QLabel, QPushButton, QInputDialog, QDialog, QMessageBox,
)
from PySide6.QtCore import Qt
from ui.widgets import LayoutCanvasWidget
from models import _make_default_site
from config import RangeConfig, ComponentConfig
from utils import (
    show_warning_message, show_success_message, show_error_message,
)
from services.equipment_catalog import (
    get_panel_presets, format_panel_display,
    get_inverter_presets, format_inverter_display,
)
from services.calc_utils import compute_capacity_kw
from tabs.tankan_tab.calculations import (
    calculate_optimal_tilt,
    calculate_energy_production,
)

if TYPE_CHECKING:
    from tabs.base_tab import TankanTabProtocol
    from models import Project


class GongshangMixin:
    """工商业模式踏勘的 UI 构建、场地管理与排布计算。

    宿主类需实现 TankanTabProtocol 接口（提供 self.project + self._save_data()）。
    """

    if TYPE_CHECKING:
        host: TankanTabProtocol

        @property
        def project(self) -> Optional["Project"]: ...

        def _save_data(self) -> None: ...

    # ── UI 构建 ──────────────────────────────────────────────────────

    def _build_gongshang_widget(self):
        """构建工商业模式的踏勘信息 UI"""
        w = QWidget()
        lo = QVBoxLayout(w)
        lo.setContentsMargins(0, 0, 0, 0)

        gb_sites = QGroupBox("📍 场地管理（支持多个场地）")
        sb = QHBoxLayout(gb_sites); sb.setContentsMargins(8, 6, 8, 6)
        sb.addWidget(QLabel("当前场地:"))
        self.site_combo = QComboBox(); self.site_combo.setMinimumWidth(120)
        self.site_combo.currentIndexChanged.connect(self._on_site_changed)
        sb.addWidget(self.site_combo, 1)
        self.btn_add_site = QPushButton("➕ 添加场地"); self.btn_add_site.setStyleSheet("padding:4px 12px;")
        self.btn_del_site = QPushButton("🗑️ 删除场地"); self.btn_del_site.setStyleSheet("padding:4px 12px;")
        self.btn_rename_site = QPushButton("✏️ 重命名"); self.btn_rename_site.setStyleSheet("padding:4px 12px;")
        sb.addWidget(self.btn_add_site); sb.addWidget(self.btn_del_site); sb.addWidget(self.btn_rename_site)
        self.lb_site_summary = QLabel(""); self.lb_site_summary.setStyleSheet("color:#666; font-size:12px;")
        sb.addWidget(self.lb_site_summary)
        self.btn_add_site.clicked.connect(self._add_new_site)
        self.btn_del_site.clicked.connect(self._delete_current_site)
        self.btn_rename_site.clicked.connect(self._rename_current_site)

        gb_site = QGroupBox("① 场地参数区（支持矩形/梯形/四边形/自定义面积）")
        fl = QFormLayout(gb_site)
        self.site_shape = QComboBox(); self.site_shape.addItems(["矩形","梯形","四边形","自定义面积"])
        self.site_length = QDoubleSpinBox(); self.site_length.setRange(0, 9999); self.site_length.setSuffix(" m")
        self.site_width = QDoubleSpinBox(); self.site_width.setRange(0, 9999); self.site_width.setSuffix(" m")
        self.site_gap = QDoubleSpinBox(); self.site_gap.setRange(0, RangeConfig.SITE_GAP_MAX); self.site_gap.setDecimals(2); self.site_gap.setValue(0.5); self.site_gap.setSuffix(" m")
        self.reserve_ratio = QSpinBox(); self.reserve_ratio.setRange(0, ComponentConfig.RESERVE_RATIO_MAX); self.reserve_ratio.setValue(ComponentConfig.RESERVE_RATIO_DEFAULT); self.reserve_ratio.setSuffix(" %")
        fl.addRow("场地形状", self.site_shape); fl.addRow("场地长度", self.site_length); fl.addRow("场地宽度", self.site_width)
        fl.addRow("预留间隙", self.site_gap); fl.addRow("建议预留比例", self.reserve_ratio)

        self.latitude_spin = QDoubleSpinBox()
        self.latitude_spin.setRange(-90, 90)
        self.latitude_spin.setDecimals(1)
        self.latitude_spin.setValue(30.0)
        self.latitude_spin.setSuffix("°")
        self.latitude_spin.valueChanged.connect(self._update_tilt_info)
        self.tilt_info_label = QLabel("")
        self.tilt_info_label.setStyleSheet("color:#1565c0; font-size:12px;")
        fl.addRow("项目纬度", self.latitude_spin)
        fl.addRow("", self.tilt_info_label)

        self.shading_combo = QComboBox()
        self.shading_combo.addItems(["良好", "一般", "较差"])
        fl.addRow("遮挡情况", self.shading_combo)

        self.trap_widget = QWidget(); tl = QFormLayout(self.trap_widget)
        self.trap_top = QDoubleSpinBox(); self.trap_top.setSuffix(" m")
        self.trap_bottom = QDoubleSpinBox(); self.trap_bottom.setSuffix(" m")
        self.trap_height = QDoubleSpinBox(); self.trap_height.setSuffix(" m")
        tl.addRow("上底", self.trap_top); tl.addRow("下底", self.trap_bottom); tl.addRow("高", self.trap_height)

        self.quad_widget = QWidget(); ql = QFormLayout(self.quad_widget)
        self.quad_top = QDoubleSpinBox(); self.quad_top.setSuffix(" m")
        self.quad_bottom = QDoubleSpinBox(); self.quad_bottom.setSuffix(" m")
        self.quad_left = QDoubleSpinBox(); self.quad_left.setSuffix(" m")
        self.quad_right = QDoubleSpinBox(); self.quad_right.setSuffix(" m")
        self.quad_diag_type = QComboBox(); self.quad_diag_type.addItems(["左上-右下","右上-左下"])
        self.quad_diag_len = QDoubleSpinBox(); self.quad_diag_len.setSuffix(" m")
        ql.addRow("上边长", self.quad_top); ql.addRow("下边长", self.quad_bottom)
        ql.addRow("左边长", self.quad_left); ql.addRow("右边长", self.quad_right)
        ql.addRow("对角线方向", self.quad_diag_type); ql.addRow("对角线长度", self.quad_diag_len)

        self.custom_widget = QWidget(); cl = QFormLayout(self.custom_widget)
        self.custom_area = QDoubleSpinBox(); self.custom_area.setRange(0, 999999); self.custom_area.setSuffix(" ㎡")
        self.equiv_length = QDoubleSpinBox(); self.equiv_length.setSuffix(" m"); self.equiv_length.setToolTip("仅用于排布图行列提示，不填则自动计算")
        self.equiv_width = QDoubleSpinBox(); self.equiv_width.setSuffix(" m"); self.equiv_width.setToolTip("仅用于排布图行列提示，不填则自动计算")
        cl.addRow("可用面积", self.custom_area); cl.addRow("等效长度(可选)", self.equiv_length); cl.addRow("等效宽度(可选)", self.equiv_width)
        fl.addRow(self.trap_widget); fl.addRow(self.quad_widget); fl.addRow(self.custom_widget)

        gb_panel = QGroupBox("② 光伏板参数区")
        fp = QFormLayout(gb_panel)
        self.panel_model = QComboBox(); self.panel_model.setEditable(True)
        for p in get_panel_presets():
            self.panel_model.addItem(format_panel_display(p), p)
        self.panel_model.addItem("其他（可手动输入）")
        self.panel_model.currentIndexChanged.connect(self._on_panel_model_changed)
        self.comm_panel_length = QDoubleSpinBox(); self.comm_panel_length.setRange(0.5, 5); self.comm_panel_length.setDecimals(3); self.comm_panel_length.setValue(ComponentConfig.DEFAULT_PANEL_LENGTH); self.comm_panel_length.setSuffix(" m")
        self.comm_panel_width = QDoubleSpinBox(); self.comm_panel_width.setRange(0.5, 3); self.comm_panel_width.setDecimals(3); self.comm_panel_width.setValue(ComponentConfig.DEFAULT_PANEL_WIDTH); self.comm_panel_width.setSuffix(" m")
        self.comm_panel_power = QSpinBox(); self.comm_panel_power.setRange(ComponentConfig.POWER_MIN, ComponentConfig.POWER_MAX); self.comm_panel_power.setValue(ComponentConfig.DEFAULT_PANEL_POWER); self.comm_panel_power.setSuffix(" W")
        fp.addRow("光伏板型号", self.panel_model); fp.addRow("单块板长度", self.comm_panel_length)
        fp.addRow("单块板宽度", self.comm_panel_width); fp.addRow("单块板容量", self.comm_panel_power)

        # ── 逆变器参数区（Phase 2：从光伏管理系统提取「选型联动」）──
        gb_inverter = QGroupBox("④ 逆变器参数区")
        fi = QFormLayout(gb_inverter)
        self.inverter_model = QComboBox(); self.inverter_model.setEditable(True)
        for inv in get_inverter_presets():
            self.inverter_model.addItem(format_inverter_display(inv), inv)
        self.inverter_model.addItem("其他（可手动输入）")
        self.inverter_model.currentIndexChanged.connect(self._on_inverter_model_changed)
        self.inv_power_label = QLabel("—"); self.inv_power_label.setStyleSheet("color:#047857; font-weight:bold;")
        self.inv_dc_label = QLabel("—"); self.inv_dc_label.setStyleSheet("color:#047857; font-weight:bold;")
        self.inv_mppt_label = QLabel("—"); self.inv_mppt_label.setStyleSheet("color:#047857; font-weight:bold;")
        self.inv_eff_label = QLabel("—"); self.inv_eff_label.setStyleSheet("color:#047857; font-weight:bold;")
        fi.addRow("逆变器型号", self.inverter_model)
        fi.addRow("额定功率", self.inv_power_label)
        fi.addRow("最大直流电压", self.inv_dc_label)
        fi.addRow("MPPT 数量", self.inv_mppt_label)
        fi.addRow("效率", self.inv_eff_label)

        gb_result = QGroupBox("③ 测算结果与组件排布图")
        rl = QVBoxLayout(gb_result)
        self.calc_result_label = QLabel("点击「开始测算」计算可装板数量和总容量")
        self.calc_result_label.setStyleSheet("font-size:14px; color:#1e40af; padding:8px;")
        self.calc_result_label.setWordWrap(True); self.calc_result_label.setAlignment(Qt.AlignCenter)
        bc = QHBoxLayout()
        self.btn_start_calc = QPushButton("▶ 开始测算 & 生成排布图"); self.btn_start_calc.setStyleSheet("background:#16a34a; color:white; font-weight:bold; padding:8px 20px;")
        self.btn_clear_calc = QPushButton("清空数据")
        bc.addStretch(); bc.addWidget(self.btn_start_calc); bc.addWidget(self.btn_clear_calc)
        self.layout_canvas_container = QWidget(); cv_lo = QVBoxLayout(self.layout_canvas_container); cv_lo.setContentsMargins(2, 2, 2, 2)
        self.layout_canvas = LayoutCanvasWidget(); self.layout_canvas.setMinimumHeight(380)
        cv_lo.addWidget(self.layout_canvas, 1)
        rl.addWidget(self.calc_result_label); rl.addLayout(bc); rl.addWidget(self.layout_canvas_container, 1)

        lo.addWidget(gb_sites); lo.addWidget(gb_site); lo.addWidget(gb_panel); lo.addWidget(gb_inverter); lo.addWidget(gb_result, 1)
        return w

    # ── 场地管理 ─────────────────────────────────────────────────────

    def _get_current_site(self):
        idx = self.site_combo.currentIndex()
        if self.project and idx >= 0:
            sites = self.project.tankan.sites
            if 0 <= idx < len(sites):
                return sites[idx]
        return None

    def _add_new_site(self):
        if not self.project:
            show_warning_message(self, "提示", "请先选择或创建项目")
            return
        self._save_ui_to_site()
        sites = self.project.tankan.sites
        new_name = f"场地{len(sites) + 1}"
        new_site = _make_default_site(new_name)
        sites.append(new_site)
        self.site_combo.addItem(new_name)
        self.site_combo.setCurrentIndex(len(sites) - 1)
        self._clear_commercial_fields()
        self._refresh_site_summary()

    def _delete_current_site(self):
        if not self.project:
            return
        sites = self.project.tankan.sites
        if len(sites) <= 1:
            show_warning_message(self, "提示", "至少保留一个场地")
            return
        idx = self.site_combo.currentIndex()
        name = sites.pop(idx).name
        self.site_combo.removeItem(idx)
        if idx >= len(sites):
            idx = len(sites) - 1
        self.site_combo.setCurrentIndex(idx)
        self._load_site_to_ui(sites[idx])
        self._refresh_site_summary()

    def _rename_current_site(self):
        if not self.project:
            return
        idx = self.site_combo.currentIndex()
        site = self.project.tankan.sites[idx]
        old_name = site.name
        new_name, ok = QInputDialog.getText(self, "重命名场地", "新名称:", text=old_name)
        if ok and new_name.strip():
            site.name = new_name.strip()
            self.site_combo.setItemText(idx, new_name.strip())
            self._refresh_site_summary()

    def _on_site_changed(self, idx):
        if idx < 0 or not self.project:
            return
        self._save_ui_to_site()
        sites = self.project.tankan.sites
        if 0 <= idx < len(sites):
            self._load_site_to_ui(sites[idx])
            self._refresh_site_summary()

    def _init_site_combo(self):
        self.site_combo.clear()
        if self.project:
            for s in self.project.tankan.sites:
                self.site_combo.addItem(s.name)
        else:
            self.site_combo.addItem("场地1")
        self._refresh_site_summary()

    def _refresh_site_summary(self):
        if not hasattr(self, 'lb_site_summary'):
            return
        if not self.project:
            self.lb_site_summary.setText("")
            return
        sites = self.project.tankan.sites
        total_power = sum(s.calc_total_power for s in sites)
        total_panels = sum(s.calc_panel_count for s in sites)
        self.lb_site_summary.setText(f"共 {len(sites)} 个场地 | 总计 {total_panels} 块 | {total_power:.2f} kW")

    # ── 场地数据存取（SiteData dataclass 属性访问） ──────────────────

    def _load_site_to_ui(self, site_data):
        self.site_shape.setCurrentText(site_data.site_shape)
        self._update_site_shape(site_data.site_shape)
        self.site_length.setValue(site_data.site_length)
        self.site_width.setValue(site_data.site_width)
        self.site_gap.setValue(site_data.site_gap)
        self.reserve_ratio.setValue(site_data.reserve_ratio)
        self.trap_top.setValue(site_data.trap_top)
        self.trap_bottom.setValue(site_data.trap_bottom)
        self.trap_height.setValue(site_data.trap_height)
        self.quad_top.setValue(site_data.quad_top)
        self.quad_bottom.setValue(site_data.quad_bottom)
        self.quad_left.setValue(site_data.quad_left)
        self.quad_right.setValue(site_data.quad_right)
        self.custom_area.setValue(site_data.custom_area)
        self.equiv_length.setValue(site_data.equiv_length)
        self.equiv_width.setValue(site_data.equiv_width)

        pm = site_data.panel_model
        self.panel_model.setEditText(pm)
        self.comm_panel_length.setValue(site_data.panel_length)
        self.comm_panel_width.setValue(site_data.panel_width)
        self.comm_panel_power.setValue(site_data.panel_power)

        self.inverter_model.setEditText(site_data.inverter_model)
        self.inv_power_label.setText(f"{site_data.inverter_power} kW" if site_data.inverter_power else "—")
        self.inv_dc_label.setText(f"{site_data.inverter_max_dc_voltage} V" if site_data.inverter_max_dc_voltage else "—")
        self.inv_mppt_label.setText(str(site_data.inverter_mppt_count) if site_data.inverter_mppt_count else "—")
        self.inv_eff_label.setText(f"{site_data.inverter_efficiency} %" if site_data.inverter_efficiency else "—")

        if site_data.calc_panel_count > 0:
            self.layout_canvas.set_layout_data(
                site_data._layout_rows,
                site_data._layout_cols,
                site_data._layout_actual_count,
                site_data.calc_panel_count,
                site_data.calc_total_power,
                site_data.site_length,
                site_data.site_width,
                site_data.panel_length,
                site_data.panel_width
            )
        else:
            self.layout_canvas.clear()

    def _save_ui_to_site(self):
        idx = self.site_combo.currentIndex()
        if not self.project or idx < 0:
            return
        sites = self.project.tankan.sites
        if idx >= len(sites):
            return
        s = sites[idx]
        s.site_shape = self.site_shape.currentText()
        s.site_length = self.site_length.value()
        s.site_width = self.site_width.value()
        s.site_gap = self.site_gap.value()
        s.reserve_ratio = self.reserve_ratio.value()
        s.trap_top = self.trap_top.value()
        s.trap_bottom = self.trap_bottom.value()
        s.trap_height = self.trap_height.value()
        s.quad_top = self.quad_top.value()
        s.quad_bottom = self.quad_bottom.value()
        s.quad_left = self.quad_left.value()
        s.quad_right = self.quad_right.value()
        s.custom_area = self.custom_area.value()
        s.equiv_length = self.equiv_length.value()
        s.equiv_width = self.equiv_width.value()
        s.panel_model = self.panel_model.currentText().split("|")[0].strip() if "|" in self.panel_model.currentText() else self.panel_model.currentText()
        s.panel_length = self.comm_panel_length.value()
        s.panel_width = self.comm_panel_width.value()
        s.panel_power = self.comm_panel_power.value()
        s.inverter_model = self.inverter_model.currentText()
        inv = self.inverter_model.itemData(self.inverter_model.currentIndex())
        if isinstance(inv, dict):
            s.inverter_power = inv.get('rated_power', 0)
            s.inverter_max_dc_voltage = inv.get('max_dc_voltage', 0)
            s.inverter_mppt_count = inv.get('mppt_count', 0)
            s.inverter_efficiency = inv.get('efficiency', 0)

    # ── 排布计算与 UI 联动 ──────────────────────────────────────────

    def _update_tilt_info(self):
        lat = self.latitude_spin.value()
        tilt = calculate_optimal_tilt(lat)
        self.tilt_info_label.setText(f"🔄 建议最佳倾角：{tilt:.1f}°（纬度 {lat}° 地区经验值）")
        self.equiv_width.setValue(0)

    def _update_site_shape(self, shape):
        self.trap_widget.setVisible(shape == "梯形")
        self.quad_widget.setVisible(shape == "四边形")
        self.custom_widget.setVisible(shape == "自定义面积")
        self.site_length.setEnabled(shape in ["矩形", "梯形"])
        self.site_width.setEnabled(shape in ["矩形", "梯形"])

    def _on_panel_model_changed(self, idx):
        if idx < 0:
            return
        p = self.panel_model.itemData(idx)
        if isinstance(p, dict) and "length" in p:
            # pv_specs 中 length/width 单位为 mm，UI 显示为 m
            self.comm_panel_length.setValue(p["length"] / 1000.0)
            self.comm_panel_width.setValue(p["width"] / 1000.0)
            self.comm_panel_power.setValue(p["power"])

    def _on_inverter_model_changed(self, idx):
        """逆变器选型联动：选型号自动填充额定功率/最大直流电压/MPPT/效率（Phase 2 提取）"""
        if idx < 0:
            return
        inv = self.inverter_model.itemData(idx)
        if isinstance(inv, dict):
            self.inv_power_label.setText(f"{inv.get('rated_power', 0)} kW")
            self.inv_dc_label.setText(f"{inv.get('max_dc_voltage', 0)} V")
            self.inv_mppt_label.setText(str(inv.get('mppt_count', 0)))
            self.inv_eff_label.setText(f"{inv.get('efficiency', 0)} %")
        else:
            self.inv_power_label.setText("—")
            self.inv_dc_label.setText("—")
            self.inv_mppt_label.setText("—")
            self.inv_eff_label.setText("—")

    def _calc_commercial_with_layout(self):
        shape = self.site_shape.currentText()
        gap = self.site_gap.value()
        reserve = self.reserve_ratio.value() / 100
        pl = self.comm_panel_length.value()
        pw = self.comm_panel_width.value()

        if pl <= 0 or pw <= 0:
            show_warning_message(self, "参数错误", "请输入有效的组件尺寸")
            return

        if shape == "矩形":
            site_L, site_W = self.site_length.value(), self.site_width.value()
            if site_L <= 0 or site_W <= 0:
                show_warning_message(self, "参数错误", "请输入有效的场地长宽")
                return
        elif shape == "梯形":
            t_top = self.trap_top.value()
            t_bot = self.trap_bottom.value()
            t_h = self.trap_height.value()
            if t_bot <= 0 or t_h <= 0:
                show_warning_message(self, "参数错误", "请输入有效的梯形参数")
                return
            site_L = t_h + gap
            site_W = (t_top + t_bot) / 2 - gap * 2
        elif shape == "自定义面积":
            area = self.custom_area.value()
            if area <= 0:
                show_warning_message(self, "参数错误", "请输入有效的面积")
                return
            eqL = self.equiv_length.value()
            eqW = self.equiv_width.value()
            if eqL > 0 and eqW > 0:
                site_L, site_W = eqL, eqW
            else:
                ratio = pl / max(pw, 0.01)
                site_W = (area / ratio) ** 0.5
                site_L = area / max(site_W, 0.01)
        else:
            show_warning_message(self, "提示", f"形状「{shape}」暂不支持排布图生成，建议使用「矩形」或「自定义面积」")
            return

        eff_L = max(site_L - gap, 0.1)
        eff_W = max(site_W - gap, 0.1)

        cols_A = int(eff_L / pl)
        rows_A = int(eff_W / pw)
        count_A = cols_A * rows_A

        cols_B = int(eff_L / pw)
        rows_B = int(eff_W / pl)
        count_B = cols_B * rows_B

        if count_A >= count_B:
            best_cols, best_rows = cols_A, rows_A
            actual_count = count_A
            orient_note = "标准方向"
        else:
            best_cols, best_rows = cols_B, rows_B
            actual_count = count_B
            orient_note = "优化方向(旋转90°)"

        actual_count = int(actual_count * (1 - reserve))
        # 总容量统一走 calc_utils.compute_capacity_kw（板功率 W × 数量 → kW）
        total_power = compute_capacity_kw(self.comm_panel_power.value(), actual_count)

        lat = self.latitude_spin.value()
        shading_map = {"良好": 0.85, "一般": 0.70, "较差": 0.50}
        shading = self.shading_combo.currentText() if hasattr(self, 'shading_combo') else "一般"
        shading_factor = shading_map.get(shading, 0.70)
        est_annual_kwh = calculate_energy_production(total_power, shading_factor)

        result = f"""<b>📊 测算结果</b><br>
    场地尺寸：{site_L:.2f}m × {site_W:.2f}m<br>
    有效区域（扣除间隙）：{eff_L:.2f}m × {eff_W:.2f}m<br>
    <b>排布方案：{best_cols}列 × {best_rows}行 ({orient_note})</b><br>
    <b>可安装组件：<font color='#16a34a'>{actual_count}</font> 块</b><br>
    <b>总容量：<font color='#16a34a'>{total_power:.2f}</font> kW</b><br>
    <b>预计年发电量：<font color='#ca8a04'>{est_annual_kwh:.0f}</font> kWh</b>"""
        self.calc_result_label.setText(result)

        self.layout_canvas.set_layout_data(
            rows=best_rows, cols=best_cols, actual_count=actual_count,
            target_count=0, total_power=total_power,
            site_length=site_L, site_width=site_W,
            panel_length=pl, panel_width=pw,
            extra_area_note=""
        )

        idx = self.site_combo.currentIndex()
        if self.project and idx >= 0:
            sites = self.project.tankan.sites
            if idx < len(sites):
                s = sites[idx]
                s.calc_panel_count = actual_count
                s.calc_total_power = total_power
                s._layout_rows = best_cols
                s._layout_cols = best_rows
                s._layout_actual_count = actual_count
                self._refresh_site_summary()

    def _clear_commercial_fields(self):
        self.site_shape.setCurrentIndex(0)
        self.site_length.setValue(0)
        self.site_width.setValue(0)
        self.site_gap.setValue(0.5)
        self.reserve_ratio.setValue(10)
        self.trap_top.setValue(0)
        self.trap_bottom.setValue(0)
        self.trap_height.setValue(0)
        self.quad_top.setValue(0)
        self.quad_bottom.setValue(0)
        self.quad_left.setValue(0)
        self.quad_right.setValue(0)
        self.custom_area.setValue(0)
        self.equiv_length.setValue(0)
        self.equiv_width.setValue(0)

    def _clear_commercial(self):
        self._clear_commercial_fields()
        self.layout_canvas.clear()
        self.calc_result_label.setText("点击「开始测算 & 生成排布图」计算可装板数量和总容量")

    def _load_gongshang_data(self):
        """加载工商业模式数据到 UI。"""
        self._init_site_combo()
        if self.project:
            sites = self.project.tankan.sites
            if sites and len(sites) > 0:
                self._load_site_to_ui(sites[0])
                total_power = sum(s.calc_total_power for s in sites)
                total_panels = sum(s.calc_panel_count for s in sites)
                if total_panels > 0:
                    self.calc_result_label.setText(
                        f"<b>📊 测算结果（共{len(sites)}个场地）</b><br>"
                        f"总组件数：<font color='#16a34a'>{total_panels}</font> 块<br>"
                        f"总容量：<font color='#16a34a'>{total_power:.2f}</font> kW<br>"
                        f"请切换上方场地标签查看各场地详细排布图"
                    )
            else:
                self.calc_result_label.setText("点击「开始测算 & 生成排布图」计算可装板数量和总容量")

    def _save_gongshang_data(self):
        """保存工商业模式数据。"""
        if self.project:
            self._save_ui_to_site()
