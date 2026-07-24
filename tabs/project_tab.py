from __future__ import annotations

from typing import Any, Dict, List, Tuple

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QFrame, QFormLayout,
    QComboBox, QLineEdit, QDoubleSpinBox, QSpinBox, QDateEdit, QTextEdit,
    QPushButton, QGroupBox
)
from PySide6.QtCore import QDate, Qt
from tabs.base_tab import BaseTab
from models import Project
from config import RangeConfig
from event_bus import EventBus
from utils import show_warning_message, show_success_message, is_id_card_valid, is_bank_card_valid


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
    # 农户信息 → customer 领域对象
    ("id_number", "customer.id_number", "line", {}),
    ("user_name", "customer.name", "line", {}),
    ("gender", "customer.gender", "combo", {}),
    ("marriage", "customer.marriage", "combo", {}),
    ("birth_date", "customer.birth_date", "date", {}),
    ("age", "customer.age", "spin", {}),
    ("id_valid_start", "customer.id_valid_start", "date", {}),
    ("id_card", "customer.id_card", "line", {}),
    ("id_valid_end", "customer.id_valid_end", "date", {}),
    ("id_addr", "customer.id_addr", "line", {}),
    # 单位信息 → company 领域对象
    ("company_name", "company.company_name", "line", {}),
    ("business_license", "company.business_license", "line", {}),
    ("legal_person", "company.legal_person", "line", {}),
    ("legal_phone", "company.legal_phone", "line", {}),
    ("company_addr", "company.company_addr", "line", {}),
    # 收益卡信息 → bank 领域对象
    ("bank_card", "bank.bank_card", "line", {}),
    ("bank_branch", "bank.bank_branch", "line", {}),
    # 其他信息
    ("p_kw", "kw", "dspin", {"block": True}),
    ("p_trans", "trans", "dspin", {}),
    ("p_area", "area", "dspin", {}),
    ("p_user", "user", "line", {}),
    ("p_note", "note", "text", {}),
]


def _get_nested_attr(obj, dotted_path: str):
    """通过点号路径获取嵌套属性，如 customer.name"""
    parts = dotted_path.split(".")
    current = obj
    for part in parts:
        current = getattr(current, part, None)
        if current is None:
            return None
    return current


def _set_nested_attr(obj, dotted_path: str, value):
    """通过点号路径设置嵌套属性，如 customer.name"""
    parts = dotted_path.split(".")
    target = obj
    for part in parts[:-1]:
        target = getattr(target, part, None)
        if target is None:
            return
    setattr(target, parts[-1], value)


def _get_widget(self, attr: str):
    """通过属性名获取 widget 对象。"""
    return getattr(self, attr, None)


def _load_fields(self, project):
    """根据 FIELD_SPECS 批量从 project 加载数据到 UI 控件。"""
    for w_attr, p_attr, w_type, extra in FIELD_SPECS:
        w = _get_widget(self, w_attr)
        if w is None:
            continue
        val = _get_nested_attr(project, p_attr)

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
        _set_nested_attr(project, p_attr, val)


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
        super().__init__(parent=parent)
    
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        layout.addWidget(scroll)

        self._form = QWidget()
        self._form_layout = QFormLayout(self._form)
        scroll.setWidget(self._form)

        self._create_widgets()
        self._build_groups()
        self._connect_signals()

    def _create_widgets(self):
        """初始化所有表单控件。"""
        self.p_type = QComboBox()
        self.p_type.addItems(["户用光伏", "工商业光伏"])
        self.p_mode = QComboBox()
        self.p_mode.addItems(["全额上网", "全自用", "自发自用+余电上网"])

        self.station_code = QLineEdit()
        self.station_code.setPlaceholderText("请输入电站编号")
        self.station_name = QLineEdit()
        self.station_name.setPlaceholderText("请输入电站名称")
        self.roof_type = QComboBox()
        self.roof_type.addItems(["彩钢瓦", "水泥顶", "琉璃瓦", "单坡阳光房", "其他"])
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
        self.gender.addItems(["男", "女"])
        self.marriage = QComboBox()
        self.marriage.addItems(["已婚", "未婚", "离异", "丧偶"])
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

    def _build_groups(self):
        """把字段控件组装成 GroupBox 并加入表单。"""
        f = self._form_layout
        f.addRow(self._build_station_group())
        f.addRow(self._build_project_group())
        f.addRow(self._build_user_huyong_group())
        f.addRow(self._build_user_gongshang_group())
        f.addRow(self._build_bank_group())
        f.addRow(self._build_other_group())
        f.addRow(self._build_export_group())
        f.addRow(self.btn_save_project)

    def _build_station_group(self) -> QGroupBox:
        gb = QGroupBox("电站信息")
        fl = QFormLayout(gb)
        fl.addRow("电站编号", self.station_code)
        fl.addRow("电站名称", self.station_name)
        fl.addRow("屋顶类型", self.roof_type)
        fl.addRow("电站地址", self.station_addr)
        return gb

    def _build_project_group(self) -> QGroupBox:
        gb = QGroupBox("项目信息")
        fl = QFormLayout(gb)
        fl.addRow("项目类型", self.p_type)
        fl.addRow("并网模式", self.p_mode)
        fl.addRow("所属项目", self.proj_belong)
        fl.addRow("项目公司", self.proj_company)
        fl.addRow("年单租金(元)", self.annual_rent)
        fl.addRow("建设方", self.builder)
        fl.addRow("合作模式", self.general)
        return gb

    def _build_user_huyong_group(self) -> QGroupBox:
        self.gb_user_huyong = QGroupBox("农户信息")
        fl = QFormLayout(self.gb_user_huyong)
        fl.addRow("折号/手机号", self.id_number)
        fl.addRow("个人姓名", self.user_name)
        fl.addRow("性别", self.gender)
        fl.addRow("婚姻状态", self.marriage)
        fl.addRow("出生年月日", self.birth_date)
        fl.addRow("年龄", self.age)
        fl.addRow("身份证有效始日期", self.id_valid_start)
        fl.addRow("身份证号", self.id_card)
        fl.addRow("身份证有效结日期", self.id_valid_end)
        fl.addRow("身份证地址", self.id_addr)
        return self.gb_user_huyong

    def _build_user_gongshang_group(self) -> QGroupBox:
        self.gb_user_gongshang = QGroupBox("单位信息")
        fl = QFormLayout(self.gb_user_gongshang)
        fl.addRow("单位名称", self.company_name)
        fl.addRow("统一社会信用代码", self.business_license)
        fl.addRow("法人姓名", self.legal_person)
        fl.addRow("法人电话", self.legal_phone)
        fl.addRow("单位地址", self.company_addr)
        return self.gb_user_gongshang

    def _build_bank_group(self) -> QGroupBox:
        gb = QGroupBox("收益卡信息")
        fl = QFormLayout(gb)
        fl.addRow("收益银行卡号", self.bank_card)
        fl.addRow("收益银行卡开户行", self.bank_branch)
        return gb

    def _build_other_group(self) -> QGroupBox:
        gb = QGroupBox("其他信息")
        fl = QFormLayout(gb)
        fl.addRow("装机容量(kW)", self.p_kw)
        fl.addRow("变压器容量(kW)", self.p_trans)
        fl.addRow("屋顶面积(㎡)", self.p_area)
        fl.addRow("居间人", self.p_user)
        fl.addRow("备注", self.p_note)
        return gb

    def _build_export_group(self) -> QGroupBox:
        gb = QGroupBox("📤 项目报告导出")
        layout = QHBoxLayout(gb)
        btn_word = QPushButton("📄 Word 报告")
        btn_word.setMinimumHeight(36)
        btn_word.clicked.connect(self.on_export_word)
        btn_pdf = QPushButton("📑 PDF 报告")
        btn_pdf.setMinimumHeight(36)
        btn_pdf.clicked.connect(self.on_export_pdf)
        btn_zip = QPushButton("🗂️ ZIP 归档")
        btn_zip.setMinimumHeight(36)
        btn_zip.clicked.connect(self.on_export_zip)
        layout.addWidget(btn_word)
        layout.addWidget(btn_pdf)
        layout.addWidget(btn_zip)
        return gb

    def _connect_signals(self):
        """连接控件事件。"""
        self.btn_save_project.clicked.connect(self.save_project_info)
        self.p_type.currentTextChanged.connect(self.toggle_project_type)
        self.birth_date.dateChanged.connect(self.calc_age)
        self.station_name.textChanged.connect(self.sync_project_name)

        self.station_name.textChanged.connect(lambda: self._validate_required(self.station_name, "电站名称"))
        self.id_number.textChanged.connect(lambda: self._validate_phone(self.id_number))
        self.id_card.textChanged.connect(lambda: self._validate_id_card(self.id_card))
        self.company_name.textChanged.connect(lambda: self._validate_required(self.company_name, "单位名称"))
        self.business_license.textChanged.connect(lambda: self._validate_required(self.business_license, "统一社会信用代码"))

        # S2：统一长度上限防御（项目名会进入文件路径/回收站逻辑）
        self._apply_input_limits()
    
    def _apply_input_limits(self):
        """S2 防御：给所有文本输入统一长度上限（255），避免超长/畸形输入。"""
        for le in self.findChildren(QLineEdit):
            le.setMaxLength(255)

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
        old_name = p.name
        _save_fields(self, p)
        # 项目名称取电站名称的 strip 版本
        new_name = self.station_name.text().strip()
        if new_name != old_name:
            # 事务化级联改名，避免依赖表（付款/库存/看板）产生孤儿行
            from db import rename_project
            rename_project(old_name, new_name)
        p.name = new_name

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
        self.toggle_project_type()
    
    def save_data(self):
        pass
    
    def clear(self):
        _clear_fields(self)

    # ── 导出按钮（原 report_tab 已删，挪到这里） ──

    def on_export_word(self):
        EventBus.instance().export_requested.emit('full_report')

    def on_export_pdf(self):
        EventBus.instance().export_requested.emit('pdf_report')

    def on_export_zip(self):
        EventBus.instance().export_requested.emit('zip_archive')