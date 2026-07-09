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

        main_layout = QVBoxLayout(w)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)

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
        main_layout.addLayout(title_layout)

        base_card = QGroupBox("📊 基础参数设置")
        base_card.setStyleSheet("""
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
        """)
        base_layout = QFormLayout(base_card)
        base_layout.setSpacing(10)
        base_layout.setContentsMargins(16, 16, 16, 16)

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

        base_layout.addRow("☀️ 年等效日照时长 (h)", self.sun)
        base_layout.addRow("💵 项目总投资 (万元)", self.invest)
        base_layout.addRow("🔧 年运维成本比例", self.maintain)
        base_layout.addRow("📅 项目年限", self.project_years)

        main_layout.addWidget(base_card)

        mode_tabs = QTabWidget()
        mode_tabs.setStyleSheet("""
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
        """)

        full_grid_widget = QWidget()
        full_grid_layout = QFormLayout(full_grid_widget)
        full_grid_layout.setSpacing(15)
        full_grid_layout.setContentsMargins(20, 20, 20, 20)

        self.grid_price_full = QDoubleSpinBox()
        self.grid_price_full.setRange(0.1, 1.0)
        self.grid_price_full.setDecimals(3)
        self.grid_price_full.setValue(0.415)
        self.grid_price_full.setSuffix(" 元/度")
        self.grid_price_full.setStyleSheet("""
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

        full_grid_layout.addRow("📡 全额上网电价", self.grid_price_full)

        info_label1 = QLabel("💡 适用于：户用光伏、工商业全额上网项目\n所有发电量以脱硫煤标杆电价出售给电网")
        info_label1.setStyleSheet("color: #666; font-size: 12px; padding: 10px; background: #f5f5f5; border-radius: 6px;")
        info_label1.setWordWrap(True)
        full_grid_layout.addRow(info_label1)

        mode_tabs.addTab(full_grid_widget, "🏠 全额上网模式")

        self_use_widget = QWidget()
        self_use_layout = QFormLayout(self_use_widget)
        self_use_layout.setSpacing(15)
        self_use_layout.setContentsMargins(20, 20, 20, 20)

        self.charge_price_self = QDoubleSpinBox()
        self.charge_price_self.setRange(0.3, 2.0)
        self.charge_price_self.setDecimals(2)
        self.charge_price_self.setValue(0.6)
        self.charge_price_self.setSuffix(" 元/度")
        self.charge_price_self.setStyleSheet("""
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

        self.price_self = QDoubleSpinBox()
        self.price_self.setRange(0.3, 2.0)
        self.price_self.setDecimals(2)
        self.price_self.setValue(0.8)
        self.price_self.setSuffix(" 元/度")
        self.price_self.setStyleSheet("""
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

        self.grid_price_self = QDoubleSpinBox()
        self.grid_price_self.setRange(0.1, 1.0)
        self.grid_price_self.setDecimals(3)
        self.grid_price_self.setValue(0.415)
        self.grid_price_self.setSuffix(" 元/度")
        self.grid_price_self.setStyleSheet("""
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

        self.self_use_rate = QSpinBox()
        self.self_use_rate.setRange(0, 100)
        self.self_use_rate.setValue(70)
        self.self_use_rate.setSuffix("%")
        self.self_use_rate.setStyleSheet("""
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
        """)

        self.return_surplus_profit = QComboBox()
        self.return_surplus_profit.addItems(["返还业主", "不返还"])
        self.return_surplus_profit.setStyleSheet("""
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
        """)

        self_use_layout.addRow("💰 向业主收取电费价格", self.charge_price_self)
        self_use_layout.addRow("⚡ 业主自用电价 (电网电价)", self.price_self)
        self_use_layout.addRow("📡 余电上网电价", self.grid_price_self)
        self_use_layout.addRow("🏭 自发自用比例", self.self_use_rate)
        self_use_layout.addRow("🔄 余电收益返还", self.return_surplus_profit)

        info_label2 = QLabel("💡 适用于：工商业光伏、有自用电需求的户用项目\n• 向业主收取电费：项目单位向业主收取的电价（项目收益）\n• 业主自用电价：业主从电网购电的价格（用于计算节省电费）\n• 余电上网：剩余电量出售给电网的价格\n• 余电收益返还：选择是否将余电上网收益返还给业主")
        info_label2.setStyleSheet("color: #666; font-size: 12px; padding: 10px; background: #f5f5f5; border-radius: 6px;")
        info_label2.setWordWrap(True)
        self_use_layout.addRow(info_label2)

        mode_tabs.addTab(self_use_widget, "🏭 自发自用余电上网")

        self.profit_mode_tabs = mode_tabs
        main_layout.addWidget(mode_tabs)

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
            QPushButton:hover {
                background-color: #0550ae;
            }
            QPushButton:pressed {
                background-color: #033d8b;
            }
        """)
        btn_calc.clicked.connect(self.calculate_profit)
        btn_layout.addWidget(btn_calc)
        btn_layout.addStretch()
        main_layout.addLayout(btn_layout)

        result_card = QGroupBox("📈 测算结果")
        result_card.setStyleSheet("""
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
        """)
        result_layout = QVBoxLayout(result_card)
        result_layout.setContentsMargins(16, 16, 16, 16)

        self.res_profit = QTextBrowser()
        self.res_profit.setHtml("""
        <div style='color: #666; padding: 20px; text-align: center;'>
            <p style='font-size: 16px;'>请点击「开始测算收益」按钮查看结果</p>
        </div>
        """)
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
        result_layout.addWidget(self.res_profit)

        main_layout.addWidget(result_card)
        main_layout.addStretch()
    
    def calculate_profit(self):
        if not self.project: 
            show_warning_message(self, "选择项目", "请先选择项目！")
            return
        
        kw = self.project.kw
        if kw <= 0:
            show_warning_message(self, "装机容量错误", "请先设置项目装机容量！")
            return

        from services.profit_service import ProfitService

        # 尝试从设备配置中获取逆变器效率
        inv_eff = 0.0
        try:
            if self.project and hasattr(self.project, 'device'):
                inv_model = self.project.device.inv_model
                if inv_model:
                    from db import get_pv_spec
                    spec = get_pv_spec(inv_model)
                    if spec:
                        inv_eff = spec.get('efficiency', 0) / 100  # 转换为小数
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
        # 从项目数据回填表单
        profit_data = self.project.profit_data if hasattr(self.project, 'profit_data') else {}
        if profit_data:
            self.sun.setValue(profit_data.get('sun_hours', 4.0))
            self.invest.setValue(profit_data.get('invest', 0.0))
            self.maintain.setValue(profit_data.get('maintain', 1.0))
        # 自动刷新收益计算结果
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
    
    def clear(self):
        self.res_profit.setHtml("""
        <div style='color: #666; padding: 20px; text-align: center;'>
            <p style='font-size: 16px;'>请点击「开始测算收益」按钮查看结果</p>
        </div>
        """)