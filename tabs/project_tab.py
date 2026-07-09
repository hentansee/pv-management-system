from __future__ import annotations

from typing import Any, Dict, List, Tuple

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QScrollArea, QFrame, QFormLayout, QComboBox,
    QLineEdit, QDoubleSpinBox, QSpinBox, QDateEdit, QTextEdit, QPushButton,
    QGroupBox
)
from PySide6.QtCore import QDate, Qt
from tabs.base_tab import BaseTab
from models import Project
from config import RangeConfig, PROGRESS_STAGES
from utils import show_warning_message, show_success_message, is_id_card_valid, is_bank_card_valid
from event_bus import EventBus


# ── 字段元数据 ──────────────────────────────────────────────────────────
# 格式: (widget_attr, project_attr, widget_type, extra)
# widget_type: "line" → QLineEdit, "combo" → QComboBox, "spin" → QSpinBox,
#              "dspin" → QDoubleSpinBox, "date" → QDateEdit, "text" → QTextEdit
FIELD_SPECS: List[Tuple[str, str, str, Dict[str, Any]]] = [
    # 电站信息
    ("station_code", "station_code", "line", {}),
    ("station_name", "station_name", "line", {}),
    ("roof_type", "roof_type", "combo", {}),
    ("station_addr", "station_addr", "line", {}),
    # 项目信息
    ("p_type", "type", "combo", {}),
    ("p_mode", "mode", "combo", {}),
    ("proj_belong", "proj_belong", "line", {}),
    ("proj_company", "proj_company", "line", {"default": "澄观新能源"}),
    ("annual_rent", "annual_rent", "dspin", {}),
    ("builder", "builder", "line", {}),
    ("general", "general", "combo", {}),
    # 农户信息
    ("id_number", "id_number", "line", {}),
    ("user_name", "user_name", "line", {}),
    ("gender", "gender", "combo", {}),
    ("marriage", "marriage", "combo", {}),
    ("birth_date", "birth_date", "date", {}),
    ("age", "age", "spin", {}),
    ("id_valid_start", "id_valid_start", "date", {}),
    ("id_card", "id_card", "line", {}),
    ("id_valid_end", "id_valid_end", "date", {}),
    ("id_addr", "id_addr", "line", {}),
    # 单位信息
    ("company_name", "company_name", "line", {}),
    ("business_license", "business_license", "line", {}),
    ("legal_person", "legal_person", "line", {}),
    ("legal_phone", "legal_phone", "line", {}),
    ("company_addr", "company_addr", "line", {}),
    # 收益卡信息
    ("bank_card", "bank_card", "line", {}),
    ("bank_branch", "bank_branch", "line", {}),
    # 其他信息
    ("p_kw", "kw", "dspin", {"block": True}),
    ("p_trans", "trans", "dspin", {}),
    ("p_area", "area", "dspin", {}),
    ("p_user", "user", "line", {}),
    ("p_note", "note", "text", {}),
]


def _get_widget(self, attr: str):
    """通过属性名获取 widget 对象。"""
    return getattr(self, attr, None)


def _load_fields(self, project):
    """根据 FIELD_SPECS 批量从 project 加载数据到 UI 控件。"""
    for w_attr, p_attr, w_type, extra in FIELD_SPECS:
        w = _get_widget(self, w_attr)
        if w is None:
            continue
        val = getattr(project, p_attr, None)

        if w_type == "line":
            w.setText(val or "")
        elif w_type == "combo":
            w.setCurrentText(val or "")
        elif w_type == "spin":
            w.setValue(int(val) if val else 0)
        elif w_type == "dspin":
            block = extra.get("block", False)
            if block:
                w.blockSignals(True)
            w.setValue(float(val) if val else 0.0)
            if block:
                w.blockSignals(False)
        elif w_type == "date":
            if val:
                w.setDate(QDate.fromString(val, "yyyy-MM-dd"))
        elif w_type == "text":
            w.setPlainText(val or "")


def _save_fields(self, project):
    """根据 FIELD_SPECS 批量从 UI 控件保存数据到 project。"""
    for w_attr, p_attr, w_type, extra in FIELD_SPECS:
        w = _get_widget(self, w_attr)
        if w is None:
            continue

        if w_type == "line":
            val = w.text()
        elif w_type == "combo":
            val = w.currentText()
        elif w_type == "spin":
            val = w.value()
        elif w_type == "dspin":
            val = w.value()
        elif w_type == "date":
            val = w.date().toString("yyyy-MM-dd")
        elif w_type == "text":
            val = w.toPlainText()
        else:
            continue
        setattr(project, p_attr, val)


def _clear_fields(self):
    """根据 FIELD_SPECS 批量重置 UI 控件。"""
    for w_attr, p_attr, w_type, extra in FIELD_SPECS:
        w = _get_widget(self, w_attr)
        if w is None:
            continue
        default = extra.get("default", None)

        if w_type == "line":
            w.setText(default if default is not None else "")
        elif w_type == "combo":
            w.setCurrentText(default if default is not None else "")
        elif w_type == "spin":
            w.setValue(int(default) if default is not None else 0)
        elif w_type == "dspin":
            w.setValue(float(default) if default is not None else 0.0)
        elif w_type == "date":
            w.setDate(QDate.currentDate())
        elif w_type == "text":
            w.clear()


class ProjectTab(BaseTab):
    def __init__(self, parent=None):
        self.progress_edits = []
        super().__init__(parent=parent)
    
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        layout.addWidget(scroll)

        w = QWidget()
        f = QFormLayout(w)
        scroll.setWidget(w)

        self.p_type = QComboBox()
        self.p_type.addItems(["户用光伏", "工商业光伏"])
        self.p_mode = QComboBox()
        self.p_mode.addItems(["全额上网", "全自用", "自发自用+余电上网"])
        
        self.station_code = QLineEdit()
        self.station_code.setPlaceholderText("请输入电站编号")
        self.station_name = QLineEdit()
        self.station_name.setPlaceholderText("请输入电站名称")
        self.roof_type = QComboBox()
        self.roof_type.addItems(["彩钢瓦","水泥顶","琉璃瓦","单坡阳光房","其他"])
        self.station_addr = QLineEdit()
        self.station_addr.setPlaceholderText("请输入电站地址")
        
        self.proj_belong = QLineEdit()
        self.proj_belong.setPlaceholderText("请输入所属项目")
        self.proj_company = QLineEdit()
        self.proj_company.setPlaceholderText("澄观新能源")
        self.proj_company.setText("澄观新能源")
        self.annual_rent = QDoubleSpinBox()
        self.annual_rent.setRange(0, RangeConfig.ANNUAL_RENT_MAX)
        self.annual_rent.setToolTip("请输入年单租金(元)")
        
        self.builder = QLineEdit()
        self.builder.setPlaceholderText("请输入建设方")
        self.general = QComboBox()
        self.general.setEditable(True)
        self.general.addItems(["6年送电站", "8年送电站", "25年租金", "BT模式", "BOT模式", "EPC模式", "联合开发", "其他"])
        self.general.setCurrentText("")
        self.general.lineEdit().setPlaceholderText("请选择或输入合作模式")
        
        self.id_number = QLineEdit()
        self.id_number.setPlaceholderText("请输入手机号/折号")
        self.user_name = QLineEdit()
        self.user_name.setPlaceholderText("请输入个人姓名")
        self.gender = QComboBox()
        self.gender.addItems(["男","女"])
        self.marriage = QComboBox()
        self.marriage.addItems(["已婚","未婚","离异","丧偶"])
        self.birth_date = QDateEdit(calendarPopup=True)
        self.birth_date.setDisplayFormat("yyyy-MM-dd")
        self.age = QSpinBox()
        self.age.setRange(0, RangeConfig.AGE_MAX)
        self.id_valid_start = QDateEdit(calendarPopup=True)
        self.id_valid_start.setDisplayFormat("yyyy-MM-dd")
        self.id_card = QLineEdit()
        self.id_card.setPlaceholderText("请输入身份证号")
        self.id_valid_end = QDateEdit(calendarPopup=True)
        self.id_valid_end.setDisplayFormat("yyyy-MM-dd")
        self.id_addr = QLineEdit()
        self.id_addr.setPlaceholderText("请输入身份证地址")
        
        self.company_name = QLineEdit()
        self.company_name.setPlaceholderText("请输入单位名称")
        self.business_license = QLineEdit()
        self.business_license.setPlaceholderText("请输入统一社会信用代码")
        self.legal_person = QLineEdit()
        self.legal_person.setPlaceholderText("请输入法人姓名")
        self.legal_phone = QLineEdit()
        self.legal_phone.setPlaceholderText("请输入法人电话")
        self.company_addr = QLineEdit()
        self.company_addr.setPlaceholderText("请输入单位地址")
        
        self.bank_card = QLineEdit()
        self.bank_card.setPlaceholderText("请输入收益银行卡号")
        self.bank_branch = QLineEdit()
        self.bank_branch.setPlaceholderText("请输入收益银行卡开户行")
        
        self.p_kw = QDoubleSpinBox()
        self.p_kw.setRange(0, RangeConfig.POWER_KW_MAX)
        self.p_kw.setSuffix(" kW")
        # 装机容量变化时自动保存（实现数据联动）
        self.p_kw.valueChanged.connect(self._auto_save_kw)
        self.p_trans = QDoubleSpinBox()
        self.p_trans.setRange(0, RangeConfig.POWER_KW_MAX)
        self.p_area = QDoubleSpinBox()
        self.p_area.setRange(0, RangeConfig.AREA_MAX)
        self.p_area.setSuffix("㎡")
        self.p_user = QLineEdit()
        self.p_note = QTextEdit()
        self.btn_save_project = QPushButton("💾 保存项目信息")
        self.btn_save_project.setShortcut("Ctrl+S")
        
        gb_station = QGroupBox("电站信息")
        fl_station = QFormLayout(gb_station)
        fl_station.addRow("电站编号", self.station_code)
        fl_station.addRow("电站名称", self.station_name)
        fl_station.addRow("屋顶类型", self.roof_type)
        fl_station.addRow("电站地址", self.station_addr)
        
        gb_proj = QGroupBox("项目信息")
        fl_proj = QFormLayout(gb_proj)
        fl_proj.addRow("项目类型", self.p_type)
        fl_proj.addRow("并网模式", self.p_mode)
        fl_proj.addRow("所属项目", self.proj_belong)
        fl_proj.addRow("项目公司", self.proj_company)
        fl_proj.addRow("年单租金(元)", self.annual_rent)
        fl_proj.addRow("建设方", self.builder)
        fl_proj.addRow("合作模式", self.general)
        
        self.gb_user_huyong = QGroupBox("农户信息")
        fl_user_huyong = QFormLayout(self.gb_user_huyong)
        fl_user_huyong.addRow("折号/手机号", self.id_number)
        fl_user_huyong.addRow("个人姓名", self.user_name)
        fl_user_huyong.addRow("性别", self.gender)
        fl_user_huyong.addRow("婚姻状态", self.marriage)
        fl_user_huyong.addRow("出生年月日", self.birth_date)
        fl_user_huyong.addRow("年龄", self.age)
        fl_user_huyong.addRow("身份证有效始日期", self.id_valid_start)
        fl_user_huyong.addRow("身份证号", self.id_card)
        fl_user_huyong.addRow("身份证有效结日期", self.id_valid_end)
        fl_user_huyong.addRow("身份证地址", self.id_addr)
        
        self.gb_user_gongshang = QGroupBox("单位信息")
        fl_user_gongshang = QFormLayout(self.gb_user_gongshang)
        fl_user_gongshang.addRow("单位名称", self.company_name)
        fl_user_gongshang.addRow("统一社会信用代码", self.business_license)
        fl_user_gongshang.addRow("法人姓名", self.legal_person)
        fl_user_gongshang.addRow("法人电话", self.legal_phone)
        fl_user_gongshang.addRow("单位地址", self.company_addr)
        
        gb_bank = QGroupBox("收益卡信息")
        fl_bank = QFormLayout(gb_bank)
        fl_bank.addRow("收益银行卡号", self.bank_card)
        fl_bank.addRow("收益银行卡开户行", self.bank_branch)
        
        gb_other = QGroupBox("其他信息")
        fl_other = QFormLayout(gb_other)
        fl_other.addRow("装机容量(kW)", self.p_kw)
        fl_other.addRow("变压器容量(kW)", self.p_trans)
        fl_other.addRow("屋顶面积(㎡)", self.p_area)
        fl_other.addRow("居间人", self.p_user)
        fl_other.addRow("备注", self.p_note)

        gb_progress = QGroupBox("📶 项目进度")
        fl_progress = QFormLayout(gb_progress)
        self.progress_edits = []
        PROGRESS_OPTIONS = ["未完成", "进行中", "已完成"]
        for stage in PROGRESS_STAGES:
            cb = QComboBox()
            cb.addItems(PROGRESS_OPTIONS)
            cb.setCurrentIndex(0)
            cb.currentIndexChanged.connect(self._save_progress_text)
            self.progress_edits.append(cb)
            fl_progress.addRow(stage, cb)
        
        f.addRow(gb_station)
        f.addRow(gb_proj)
        f.addRow(self.gb_user_huyong)
        f.addRow(self.gb_user_gongshang)
        f.addRow(gb_bank)
        f.addRow(gb_other)
        f.addRow(gb_progress)
        f.addRow(self.btn_save_project)
        
        self.btn_save_project.clicked.connect(self.save_project_info)
        self.p_type.currentTextChanged.connect(self.toggle_project_type)
        self.birth_date.dateChanged.connect(self.calc_age)
        self.station_name.textChanged.connect(self.sync_project_name)
        
        self.station_name.textChanged.connect(lambda: self._validate_required(self.station_name, "电站名称"))
        self.id_number.textChanged.connect(lambda: self._validate_phone(self.id_number))
        self.id_card.textChanged.connect(lambda: self._validate_id_card(self.id_card))
        self.company_name.textChanged.connect(lambda: self._validate_required(self.company_name, "单位名称"))
        self.business_license.textChanged.connect(lambda: self._validate_required(self.business_license, "统一社会信用代码"))
    
    def toggle_project_type(self):
        is_home = self.p_type.currentText() == "户用光伏"
        if is_home:
            self.p_mode.setCurrentText("全额上网")
            self.p_mode.setEnabled(False)
            self.p_trans.setVisible(False)
            self.gb_user_huyong.setVisible(True)
            self.gb_user_gongshang.setVisible(False)
        else:
            self.p_mode.setEnabled(True)
            current_mode = self.p_mode.currentText()
            if not current_mode or current_mode == "全额上网":
                self.p_mode.setCurrentText("全自用")
            self.p_trans.setVisible(True)
            self.gb_user_huyong.setVisible(False)
            self.gb_user_gongshang.setVisible(True)
    
    def calc_age(self):
        birth_date = self.birth_date.date()
        today = QDate.currentDate()
        age = today.year() - birth_date.year()
        if today.month() < birth_date.month() or (today.month() == birth_date.month() and today.day() < birth_date.day()):
            age -= 1
        self.age.setValue(max(0, age))
    
    def sync_project_name(self):
        if self.project:
            self.project.name = self.station_name.text().strip() or self.project.name
    
    def _set_validation_state(self, widget, is_valid, error_msg=""):
        if is_valid:
            widget.setStyleSheet("""
                QLineEdit:enabled {
                    border: 2px solid #28a745;
                    border-radius: 6px;
                    padding: 5px;
                }
            """)
            widget.setToolTip("")
        else:
            widget.setStyleSheet("""
                QLineEdit:enabled {
                    border: 2px solid #dc3545;
                    border-radius: 6px;
                    padding: 5px;
                }
            """)
            widget.setToolTip(error_msg)
    
    def _validate_required(self, widget, field_name):
        text = widget.text().strip()
        is_valid = len(text) > 0
        self._set_validation_state(widget, is_valid, f"{field_name}不能为空")
        return is_valid
    
    def _validate_phone(self, widget):
        from config import ValidationConfig
        text = widget.text().strip()
        if not text:
            self._set_validation_state(widget, True)
            return True
        is_valid = len(text) == ValidationConfig.PHONE_LENGTH and text.isdigit()
        self._set_validation_state(widget, is_valid, "请输入有效的11位手机号")
        return is_valid
    
    def _validate_id_card(self, widget):
        from config import ValidationConfig
        text = widget.text().strip()
        if not text:
            self._set_validation_state(widget, True)
            return True
        is_valid = (len(text) == ValidationConfig.ID_CARD_LENGTH and (text[:17].isdigit() and (text[17].isdigit() or text[17].upper() == 'X'))) or \
                   (len(text) == ValidationConfig.ID_CARD_SHORT_LENGTH and text.isdigit())
        self._set_validation_state(widget, is_valid, "请输入有效的身份证号码（18位）")
        return is_valid
    
    def save_project_info(self):
        if not self.project: 
            show_warning_message(self, "选择项目", "请先选择项目！")
            return
        
        if not self.station_name.text().strip():
            show_warning_message(self, "必填项", "电站名称不能为空！")
            return
        
        is_home = self.p_type.currentText() == "户用光伏"
        if is_home:
            if self.id_card.text().strip() and not is_id_card_valid(self.id_card.text()):
                show_warning_message(self, "格式错误", "身份证号格式不正确！")
                return
        else:
            if self.business_license.text().strip():
                bl = self.business_license.text().strip()
                if len(bl) != 18:
                    show_warning_message(self, "格式错误", "统一社会信用代码应为18位！")
                    return
        
        if self.bank_card.text().strip() and not is_bank_card_valid(self.bank_card.text()):
            show_warning_message(self, "格式错误", "银行卡号格式不正确！")
            return
        
        p = self.project
        _save_fields(self, p)
        # 项目名称取电站名称的 strip 版本
        p.name = self.station_name.text().strip()

        self._save_progress_text()
        
        bus = EventBus.instance()
        bus.save_data_requested.emit()
        bus.project_list_refresh_needed.emit()
        
        try:
            if p.type == "工商业光伏":
                self.project.tankan.survey_type = "工商业"
            else:
                self.project.tankan.survey_type = "户用"
            bus.update_tankan_mode_needed.emit()
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"更新踏勘模式失败: {e}")
        
        show_success_message(self, "保存成功", "项目信息保存成功！")
    
    def _save_progress_text(self):
        if self.project:
            self.project.progress = [
                cb.currentText() for cb in self.progress_edits
            ]
            EventBus.instance().save_data_requested.emit()

    def _auto_save_kw(self, value):
        """装机容量变化时自动同步到 project 并持久化，实现数据联动"""
        if self.project and value >= 0:
            self.project.kw = value
            EventBus.instance().save_data_requested.emit()
    
    def load_data(self):
        if not self.project:
            return
        p = self.project
        _load_fields(self, p)

        # 进度字段（动态生成，不在 FIELD_SPECS 中）
        PROGRESS_OPTIONS = ["未完成", "进行中", "已完成"]
        for i, cb in enumerate(self.progress_edits):
            val = p.progress[i] if i < len(p.progress) else ""
            val_str = str(val) if val else "未完成"
            if val_str in PROGRESS_OPTIONS:
                cb.setCurrentText(val_str)
            else:
                try:
                    idx = int(val_str)
                    cb.setCurrentIndex(min(idx, 2))
                except (ValueError, TypeError):
                    cb.setCurrentIndex(0)

        self.toggle_project_type()
    
    def set_project(self, project):
        self.project = project
        self.load_data()

    def save_data(self):
        pass
    
    def clear(self):
        _clear_fields(self)
        for cb in self.progress_edits:
            cb.setCurrentIndex(0)