"""
表单构建器 — FormBuilder
消除各 Tab 中大量重复的 QGroupBox + QFormLayout 构建代码。

用法:
    fb = FormBuilder()
    fb.add_section("基本信息")
    fb.add_lineedit("项目名称", placeholder="请输入...")
    fb.add_combobox("类型", items=["户用", "工商业"])
    fb.add_spinbox("数量", min=1, max=999)
    fb.add_doublespinbox("面积", min=0, max=9999, suffix="m²")
    fb.add_button("保存", callback=self.save)
    layout = fb.build()  # 返回 QVBoxLayout
"""

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QGroupBox, QLabel,
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit,
    QTextEdit, QPushButton, QCheckBox, QHBoxLayout,
)
from typing import Optional, List, Callable, Any


class FormBuilder:
    """流式表单构建器 — 顺序添加字段后调用 build() 获取布局"""

    # 统一的分组框样式
    GROUP_STYLE = "QGroupBox { font-weight: bold; font-size: 12px; border: 1px solid #d0d7de; border-radius: 6px; margin-top: 8px; padding: 12px 8px 8px; } QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }"

    # 统一的段标题样式
    SECTION_STYLE = "font-weight:bold; color:#1565c0; font-size:13px; padding:4px 0;"

    def __init__(self):
        self._layout = QVBoxLayout()
        self._layout.setSpacing(8)
        self._layout.setContentsMargins(12, 12, 12, 12)
        self._current_group = None
        self._current_form = None

    # ---- 容器 ----

    def add_section(self, title: str) -> 'FormBuilder':
        """添加段标题，自动关闭未结束的 group"""
        self.end_group()  # 确保前一个 group 已加入布局树
        lbl = QLabel(title)
        lbl.setStyleSheet(self.SECTION_STYLE)
        self._layout.addWidget(lbl)
        return self

    def start_group(self, title: str) -> 'FormBuilder':
        """开始一个 QGroupBox"""
        self._current_group = QGroupBox(title)
        self._current_group.setStyleSheet(self.GROUP_STYLE)
        self._current_form = QFormLayout(self._current_group)
        self._current_form.setSpacing(6)
        self._current_form.setContentsMargins(8, 12, 8, 8)
        return self

    def end_group(self) -> 'FormBuilder':
        """结束当前 QGroupBox 并添加到布局"""
        if self._current_group:
            self._layout.addWidget(self._current_group)
            self._current_group = None
            self._current_form = None
        return self

    def add_widget(self, widget: QWidget) -> 'FormBuilder':
        """直接添加一个 QWidget 到布局"""
        self._layout.addWidget(widget)
        return self

    def add_stretch(self) -> 'FormBuilder':
        """添加弹性空间"""
        self._layout.addStretch()
        return self

    # ---- 字段（自动创建 + 添加到当前表单）----

    def _form(self):
        """获取当前 QFormLayout，若不在 group 中则自动创建一个"""
        if self._current_form is None:
            self.start_group("")
        return self._current_form

    def add_lineedit(self, label: str, placeholder: str = "",
                     default: str = "", object_name: str = "") -> QLineEdit:
        """添加 QLineEdit 字段"""
        w = QLineEdit()
        if placeholder:
            w.setPlaceholderText(placeholder)
        if default:
            w.setText(default)
        if object_name:
            w.setObjectName(object_name)
        self._form().addRow(label, w)
        return w

    def add_combobox(self, label: str, items: Optional[List[str]] = None,
                     editable: bool = False, object_name: str = "") -> QComboBox:
        """添加 QComboBox 字段"""
        w = QComboBox()
        if items:
            w.addItems(items)
        w.setEditable(editable)
        if object_name:
            w.setObjectName(object_name)
        self._form().addRow(label, w)
        return w

    def add_spinbox(self, label: str, min_val: int = 0, max_val: int = 99999,
                    default: int = 0, suffix: str = "",
                    object_name: str = "") -> QSpinBox:
        """添加 QSpinBox 字段"""
        w = QSpinBox()
        w.setRange(min_val, max_val)
        w.setValue(default)
        if suffix:
            w.setSuffix(suffix)
        if object_name:
            w.setObjectName(object_name)
        self._form().addRow(label, w)
        return w

    def add_doublespinbox(self, label: str, min_val: float = 0,
                          max_val: float = 999999, default: float = 0,
                          decimals: int = 2, suffix: str = "",
                          prefix: str = "", step: float = 0.1,
                          object_name: str = "") -> QDoubleSpinBox:
        """添加 QDoubleSpinBox 字段"""
        w = QDoubleSpinBox()
        w.setRange(min_val, max_val)
        w.setValue(default)
        w.setDecimals(decimals)
        if suffix:
            w.setSuffix(suffix)
        if prefix:
            w.setPrefix(prefix)
        w.setSingleStep(step)
        if object_name:
            w.setObjectName(object_name)
        self._form().addRow(label, w)
        return w

    def add_dateedit(self, label: str, calendar: bool = True,
                     fmt: str = "yyyy-MM-dd",
                     object_name: str = "") -> QDateEdit:
        """添加 QDateEdit 字段"""
        w = QDateEdit()
        w.setCalendarPopup(calendar)
        w.setDisplayFormat(fmt)
        if object_name:
            w.setObjectName(object_name)
        self._form().addRow(label, w)
        return w

    def add_textedit(self, label: str, placeholder: str = "",
                     height: int = 60, object_name: str = "") -> QTextEdit:
        """添加 QTextEdit 字段"""
        w = QTextEdit()
        if placeholder:
            w.setPlaceholderText(placeholder)
        w.setFixedHeight(height)
        if object_name:
            w.setObjectName(object_name)
        self._form().addRow(label, w)
        return w

    def add_checkbox(self, label: str, checked: bool = False,
                     object_name: str = "") -> QCheckBox:
        """添加 QCheckBox 字段"""
        w = QCheckBox()
        w.setChecked(checked)
        if object_name:
            w.setObjectName(object_name)
        self._form().addRow(label, w)
        return w

    def add_label(self, label: str, text: str = "",
                  style: str = "") -> QLabel:
        """添加静态标签行"""
        w = QLabel(text)
        if style:
            w.setStyleSheet(style)
        self._form().addRow(label, w)
        return w

    # ---- 按钮 ----

    def add_button(self, text: str, callback: Optional[Callable] = None,
                   style: str = "", object_name: str = "",
                   tooltip: str = "") -> QPushButton:
        """添加 QPushButton，自动关闭未结束的 group"""
        self.end_group()  # 按钮直接加在 _layout 上，需要先关闭 group
        w = QPushButton(text)
        if callback:
            w.clicked.connect(callback)
        if style:
            w.setStyleSheet(style)
        if object_name:
            w.setObjectName(object_name)
        if tooltip:
            w.setToolTip(tooltip)
        self._layout.addWidget(w)
        return w

    def add_buttons_row(self, buttons: List[tuple]) -> 'FormBuilder':
        """添加一行多个按钮。每个 tuple: (text, callback, style?)
        用法: fb.add_buttons_row([("保存", self.save), ("取消", self.cancel)])
        """
        self.end_group()  # 按钮行直接加在 _layout 上
        row = QHBoxLayout()
        for btn_data in buttons:
            text = btn_data[0]
            cb = btn_data[1] if len(btn_data) > 1 else None
            style = btn_data[2] if len(btn_data) > 2 else ""
            btn = QPushButton(text)
            if cb:
                btn.clicked.connect(cb)
            if style:
                btn.setStyleSheet(style)
            row.addWidget(btn)
        row.addStretch()
        self._layout.addLayout(row)
        return self

    # ---- 构建 ----

    def build(self) -> QVBoxLayout:
        """结束构建，返回 QVBoxLayout"""
        self.end_group()  # 确保最后一个 group 已关闭并加入布局树
        return self._layout

    def build_with_scroll(self, parent_widget: QWidget) -> None:
        """将构建好的布局包装进 QScrollArea 并设置到 parent_widget"""
        self.end_group()  # 确保所有 pending group 已加入布局树
        from PySide6.QtWidgets import QScrollArea, QFrame

        outer = QVBoxLayout(parent_widget)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        inner = QWidget()
        inner.setLayout(self._layout)
        scroll.setWidget(inner)

        outer.addWidget(scroll)
