from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QFrame, QFormLayout,
    QComboBox, QSpinBox, QDoubleSpinBox, QGroupBox, QLabel, QPushButton,
    QTextBrowser, QTabWidget
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
import logging
from tabs.base_tab import BaseTab
from utils import show_warning_message
from event_bus import EventBus

logger = logging.getLogger(__name__)


class ProfitTab(BaseTab):
    def __init__(self, parent=None):
        super().__init__(parent=parent)

    def init_ui(self):
        outer = QWidget()
        outer_vbox = QVBoxLayout(self)
        outer_vbox.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        w = QWidget()
        scroll.setWidget(w)
        outer_vbox.addWidget(scroll)

        self._main_layout = QVBoxLayout(w)
        self._main_layout.setContentsMargins(20, 20, 20, 20)
        self._main_layout.setSpacing(15)

        self._create_widgets()
        self._main_layout.addLayout(self._build_title())
        self._main_layout.addWidget(self._build_base_params_card())
        self._main_layout.addWidget(self._build_mode_tabs())
        self._main_layout.addLayout(self._build_action_buttons())
        self._main_layout.addWidget(self._build_result_card())
        self._main_layout.addStretch()

        self._connect_actions()

    def _create_widgets(self):
        """创建所有表单控件，保持属性名不变。"""
        self.sun = QSpinBox()
        self.sun.setRange(800, 1600)
        self.sun.setValue(1200)
        self.sun.setStyleSheet("font-size: 13px; padding: 5px;")

        self.invest = QDoubleSpinBox()
        self.invest.setRange(0, 9999)
        self.invest.setDecimals(2)
        self.invest.setStyleSheet("font-size: 13px; padding: 5px;")

        self.maintain = QDoubleSpinBox()
        self.maintain.setRange(0, 10)
        self.maintain.setDecimals(1)
        self.maintain.setSuffix("%")
        self.maintain.setValue(2.0)
        self.maintain.setStyleSheet("font-size: 13px; padding: 5px;")

        self.project_years = QComboBox()
        self.project_years.addItems([str(i) for i in range(6, 26)])
        self.project_years.setCurrentText("25")
        self.project_years.setStyleSheet("font-size: 13px; padding: 5px;")

        self.grid_price_full = self._styled_double_spin(0.1, 1.0, 3, 0.415, " 元/度")
        self.charge_price_self = self._styled_double_spin(0.3, 2.0, 2, 0.6, " 元/度")
        self.price_self = self._styled_double_spin(0.3, 2.0, 2, 0.8, " 元/度")
        self.grid_price_self = self._styled_double_spin(0.1, 1.0, 3, 0.415, " 元/度")

        self.self_use_rate = QSpinBox()
        self.self_use_rate.setRange(0, 100)
        self.self_use_rate.setValue(70)
        self.self_use_rate.setSuffix("%")
        self.self_use_rate.setStyleSheet(self._spin_style())

        self.return_surplus_profit = QComboBox()
        self.return_surplus_profit.addItems(["返还业主", "不返还"])
        self.return_surplus_profit.setStyleSheet(self._combo_style())

        self.res_profit = QTextBrowser()
        self.res_profit.setHtml(self._empty_result_html())
        self.res_profit.setStyleSheet("""
            QTextBrowser {
                border: none;
                background: transparent;
                font-size: 14px;
                line-height: 1.8;
            }
        """)
        self.res_profit.setMinimumHeight(300)
        self.res_profit.setLineWrapMode(QTextBrowser.WidgetWidth)

    @staticmethod
    def _spin_style() -> str:
        return """
            QSpinBox {
                font-size: 14px;
                padding: 8px;
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                background: white;
                min-width: 150px;
            }
            QSpinBox:focus {
                border-color: #4a90d9;
            }
        """

    @staticmethod
    def _combo_style() -> str:
        return """
            QComboBox {
                font-size: 14px;
                padding: 8px;
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                background: white;
                min-width: 150px;
            }
            QComboBox:focus {
                border-color: #4a90d9;
            }
        """

    def _styled_double_spin(self, min_val, max_val, decimals, value, suffix) -> QDoubleSpinBox:
        """工厂方法：生成统一风格的双精度浮点输入框。"""
        spin = QDoubleSpinBox()
        spin.setRange(min_val, max_val)
        spin.setDecimals(decimals)
        spin.setValue(value)
        spin.setSuffix(suffix)
        spin.setStyleSheet("""
            QDoubleSpinBox {
                font-size: 14px;
                padding: 8px;
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                background: white;
                min-width: 150px;
            }
            QDoubleSpinBox:focus {
                border-color: #4a90d9;
            }
        """)
        return spin

    @staticmethod
    def _groupbox_style() -> str:
        return """
            QGroupBox {
                border: 1px solid #d0d7de;
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 16px;
                background-color: #ffffff;
                font-weight: bold;
                font-size: 14px;
                color: #1f2328;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px;
                color: #0969da;
            }
        """

    @staticmethod
    def _tab_style() -> str:
        return """
            QTabWidget::pane {
                border: 1px solid #d0d7de;
                border-radius: 8px;
                background: white;
                padding: 12px;
            }
            QTabBar::tab {
                padding: 10px 16px;
                background-color: #f6f8fa;
                border: 1px solid #d0d7de;
                border-bottom: none;
                border-radius: 6px 6px 0 0;
                margin: 2px 2px 0 2px;
                color: #57606a;
                font-size: 13px;
            }
            QTabBar::tab:selected {
                background: #0969da;
                color: white;
                border-color: #0969da;
            }
            QTabBar::tab:hover:!selected {
                background: #eaeef2;
            }
        """

    @staticmethod
    def _empty_result_html() -> str:
        return """
        <div style='color: #666; padding: 20px; text-align: center;'>
            <p style='font-size: 16px;'>请点击「开始测算收益」按钮查看结果</p>
        </div>
        """

    def _build_title(self) -> QHBoxLayout:
        title_layout = QHBoxLayout()
        title_icon = QLabel("💰")
        title_icon.setStyleSheet("font-size: 24px;")
        title_text = QLabel("收益测算分析")
        title_font = QFont("Segoe UI", 16, QFont.Bold)
        title_text.setFont(title_font)
        title_text.setStyleSheet("color: #1f2328;")
        title_layout.addWidget(title_icon)
        title_layout.addWidget(title_text)
        title_layout.addStretch()
        return title_layout

    def _build_base_params_card(self) -> QGroupBox:
        base_card = QGroupBox("📊 基础参数设置")
        base_card.setStyleSheet(self._groupbox_style())
        base_layout = QFormLayout(base_card)
        base_layout.setSpacing(10)
        base_layout.setContentsMargins(16, 16, 16, 16)
        base_layout.addRow("☀️ 年等效日照时长 (h)", self.sun)
        base_layout.addRow("💵 项目总投资 (万元)", self.invest)
        base_layout.addRow("🔧 年运维成本比例", self.maintain)
        base_layout.addRow("📅 项目年限", self.project_years)
        return base_card

    def _build_mode_tabs(self) -> QTabWidget:
        self.profit_mode_tabs = QTabWidget()
        self.profit_mode_tabs.setStyleSheet(self._tab_style())
        self.profit_mode_tabs.addTab(self._build_full_grid_tab(), "🏠 全额上网模式")
        self.profit_mode_tabs.addTab(self._build_self_use_tab(), "🏭 自发自用余电上网")
        return self.profit_mode_tabs

    def _build_full_grid_tab(self) -> QWidget:
        widget = QWidget()
        layout = QFormLayout(widget)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.addRow("📡 全额上网电价", self.grid_price_full)

        info = QLabel("💡 适用于：户用光伏、工商业全额上网项目\n所有发电量以脱硫煤标杆电价出售给电网")
        info.setStyleSheet("color: #666; font-size: 12px; padding: 10px; background: #f5f5f5; border-radius: 6px;")
        info.setWordWrap(True)
        layout.addRow(info)
        return widget

    def _build_self_use_tab(self) -> QWidget:
        widget = QWidget()
        layout = QFormLayout(widget)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.addRow("💰 向业主收取电费价格", self.charge_price_self)
        layout.addRow("⚡ 业主自用电价 (电网电价)", self.price_self)
        layout.addRow("📡 余电上网电价", self.grid_price_self)
        layout.addRow("🏭 自发自用比例", self.self_use_rate)
        layout.addRow("🔄 余电收益返还", self.return_surplus_profit)

        info = QLabel(
            "💡 适用于：工商业光伏、有自用电需求的户用项目\n"
            "• 向业主收取电费：项目单位向业主收取的电价（项目收益）\n"
            "• 业主自用电价：业主从电网购电的价格（用于计算节省电费）\n"
            "• 余电上网：剩余电量出售给电网的价格\n"
            "• 余电收益返还：选择是否将余电上网收益返还给业主"
        )
        info.setStyleSheet("color: #666; font-size: 12px; padding: 10px; background: #f5f5f5; border-radius: 6px;")
        info.setWordWrap(True)
        layout.addRow(info)
        return widget

    def _build_action_buttons(self) -> QHBoxLayout:
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        btn_calc = QPushButton("🚀 开始测算收益")
        btn_calc.setMinimumHeight(40)
        btn_calc.setMinimumWidth(180)
        btn_calc.setStyleSheet("""
            QPushButton {
                background-color: #0969da;
                color: white;
                border: none;
                border-radius: 6px;
                font-size: 15px;
                font-weight: 600;
                padding: 8px 24px;
            }
            QPushButton:hover { background-color: #0550ae; }
            QPushButton:pressed { background-color: #033d8b; }
        """)
        btn_calc.clicked.connect(self.calculate_profit)
        btn_layout.addWidget(btn_calc)

        btn_export = QPushButton("💰 导出收益报告")
        btn_export.setMinimumHeight(40)
        btn_export.setMinimumWidth(160)
        btn_export.setStyleSheet("""
            QPushButton {
                background-color: #0969da;
                color: white;
                border: none;
                border-radius: 6px;
                font-weight: 600;
                font-size: 13px;
                padding: 8px 16px;
            }
            QPushButton:hover { background-color: #0550ae; }
        """)
        btn_export.clicked.connect(self.on_export_profit)
        btn_layout.addWidget(btn_export)
        btn_layout.addStretch()
        return btn_layout

    def _build_result_card(self) -> QGroupBox:
        result_card = QGroupBox("📈 测算结果")
        result_card.setStyleSheet(self._groupbox_style())
        result_layout = QVBoxLayout(result_card)
        result_layout.setContentsMargins(16, 16, 16, 16)
        result_layout.addWidget(self.res_profit)
        return result_card

    def _connect_actions(self):
        """集中连接事件槽。"""
        pass  # 按钮连接已在各自 build 方法中完成

    def calculate_profit(self):
        if not self.project:
            show_warning_message(self, "选择项目", "请先选择项目！")
            return

        kw = self.project.kw
        if kw <= 0:
            show_warning_message(self, "装机容量错误", "请先设置项目装机容量！")
            return

        from services.profit_service import ProfitService

        inv_eff = 0.0
        try:
            if self.project and hasattr(self.project, 'device'):
                inv_model = self.project.device.inv_model
                if inv_model:
                    from db import get_pv_spec
                    spec = get_pv_spec(inv_model)
                    if spec:
                        inv_eff = spec.get('efficiency', 0) / 100
        except Exception as e:
            logger.warning(f"获取逆变器效率失败: {e}", exc_info=True)

        result = ProfitService.calculate(
            kw=kw,
            sun_hours=self.sun.value(),
            invest_wan=self.invest.value(),
            maintain_rate=self.maintain.value() / 100,
            project_years=int(self.project_years.currentText()),
            mode_index=self.profit_mode_tabs.currentIndex(),
            grid_price_full=self.grid_price_full.value(),
            charge_price_self=self.charge_price_self.value(),
            grid_price_self=self.grid_price_self.value(),
            self_use_rate=self.self_use_rate.value(),
            owner_grid_price=self.price_self.value(),
            return_surplus=self.return_surplus_profit.currentText() == "返还业主",
            inv_efficiency=inv_eff,
        )

        self.res_profit.setHtml(ProfitService.format_to_html(result))
        self.save_data()

    def set_project(self, project):
        self.project = project
        self.load_data()

    def load_data(self):
        if not self.project:
            return
        profit_data = self.project.profit_data if hasattr(self.project, 'profit_data') else {}
        if profit_data:
            self.sun.setValue(profit_data.get('sun_hours', 4.0))
            self.invest.setValue(profit_data.get('invest', 0.0))
            self.maintain.setValue(profit_data.get('maintain', 1.0))
        self.calculate_profit()

    def save_data(self):
        if not self.project:
            return
        profit_data = {
            'sun_hours': self.sun.value(),
            'invest': self.invest.value(),
            'maintain': self.maintain.value(),
            'project_years': int(self.project_years.currentText()),
        }
        self.project.profit_data = profit_data
        # 触发全局落库（main.save_data → ProjectService.save_data 全量 to_dict 持久化）
        # 契约：ITab.save_data 写完内存后必须 emit，否则收益参数重载即丢（P1 止血）
        EventBus.instance().save_data_requested.emit()

    def clear(self):
        self.res_profit.setHtml(self._empty_result_html())

    def on_export_profit(self):
        EventBus.instance().export_requested.emit('profit_report')
