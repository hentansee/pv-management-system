from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QGroupBox, QLabel, QPushButton
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from tabs.base_tab import BaseTab
from event_bus import EventBus


class ReportTab(BaseTab):
    def __init__(self, parent=None):
        super().__init__(parent=parent)

    def init_ui(self):
        # 延迟检查库可用性（避免模块加载时卡顿）
        HAS_REPORTLAB = self._check_reportlab()
        HAS_DOCX2PDF = self._check_docx2pdf()
        HAS_OPENPYXL = self._check_openpyxl()

        w = QWidget()
        l = QVBoxLayout(self)
        l.setSpacing(20)
        
        title = QLabel("📤 项目数据导出")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setAlignment(Qt.AlignCenter)
        l.addWidget(title)
        
        l.addSpacing(20)
        
        gb_word = QGroupBox("📄 Word 报告")
        word_layout = QVBoxLayout(gb_word)
        lbl_word = QLabel("导出项目可行性研究报告（Word格式）")
        lbl_word.setWordWrap(True)
        btn_word = QPushButton("导出 Word 报告")
        btn_word.setMinimumHeight(40)
        word_layout.addWidget(lbl_word)
        word_layout.addWidget(btn_word)
        btn_word.clicked.connect(self.on_export_full_report)
        l.addWidget(gb_word)
        
        gb_pdf = QGroupBox("📑 PDF 报告")
        pdf_layout = QVBoxLayout(gb_pdf)
        lbl_pdf = QLabel("导出项目可行性研究报告（PDF格式，适合打印分享）")
        if not HAS_REPORTLAB and not HAS_DOCX2PDF:
            lbl_pdf.setText("⚠️ 需要安装 reportlab 库才能导出 PDF\npip install reportlab")
        lbl_pdf.setWordWrap(True)
        btn_pdf = QPushButton("导出 PDF 报告")
        btn_pdf.setMinimumHeight(40)
        btn_pdf.setEnabled(HAS_REPORTLAB or HAS_DOCX2PDF)
        pdf_layout.addWidget(lbl_pdf)
        pdf_layout.addWidget(btn_pdf)
        btn_pdf.clicked.connect(self.on_export_pdf_report)
        l.addWidget(gb_pdf)
        
        gb_zip = QGroupBox("🗂️ 完整项目归档")
        zip_layout = QVBoxLayout(gb_zip)
        lbl_zip = QLabel("导出 ZIP 压缩包，包含：Word 报告、所有文件（踏勘、备案、合同等）、所有照片")
        lbl_zip.setWordWrap(True)
        lbl_zip.setMinimumHeight(40)
        btn_zip = QPushButton("导出 ZIP 归档包")
        btn_zip.setMinimumHeight(40)
        zip_layout.addWidget(lbl_zip)
        zip_layout.addWidget(btn_zip)
        btn_zip.clicked.connect(self.on_export_zip_archive)
        l.addWidget(gb_zip)
        
        gb_profit = QGroupBox("💰 收益测算报告")
        profit_layout = QVBoxLayout(gb_profit)
        lbl_profit = QLabel("单独导出收益测算分析报告（Word格式）\n包含：发电收益、投资回报、回收期等详细数据")
        lbl_profit.setWordWrap(True)
        btn_profit = QPushButton("导出收益测算报告")
        btn_profit.setMinimumHeight(40)
        btn_profit.setStyleSheet("""
            QPushButton {
                background-color: #0969da;
                color: white;
                border: none;
                border-radius: 6px;
                font-weight: 600;
                font-size: 14px;
                padding: 8px 16px;
            }
            QPushButton:hover {
                background-color: #0550ae;
            }
        """)
        profit_layout.addWidget(lbl_profit)
        profit_layout.addWidget(btn_profit)
        btn_profit.clicked.connect(self.on_export_profit_report)
        l.addWidget(gb_profit)
        
        gb_excel = QGroupBox("📊 Excel 项目汇总")
        excel_layout = QVBoxLayout(gb_excel)
        lbl_excel = QLabel("导出所有项目的统计汇总表（Excel格式）")
        if not HAS_OPENPYXL:
            lbl_excel.setText("⚠️ 需要安装 openpyxl 库才能导出 Excel\npip install openpyxl")
        lbl_excel.setWordWrap(True)
        btn_excel = QPushButton("导出项目汇总 Excel")
        btn_excel.setMinimumHeight(40)
        btn_excel.setEnabled(HAS_OPENPYXL)
        excel_layout.addWidget(lbl_excel)
        excel_layout.addWidget(btn_excel)
        btn_excel.clicked.connect(self.on_export_projects_excel)
        l.addWidget(gb_excel)
        
        l.addStretch()
    
    def on_export_full_report(self):
        EventBus.instance().export_requested.emit('full_report')
    
    def on_export_pdf_report(self):
        EventBus.instance().export_requested.emit('pdf_report')
    
    def on_export_zip_archive(self):
        EventBus.instance().export_requested.emit('zip_archive')
    
    def on_export_profit_report(self):
        EventBus.instance().export_requested.emit('profit_report')
    
    def on_export_projects_excel(self):
        EventBus.instance().export_requested.emit('projects_excel')
    
    def set_project(self, project):
        self.project = project
    
    def load_data(self):
        pass
    
    def save_data(self):
        pass
    
    def clear(self):
        pass

    # ── 库可用性检查（延迟加载） ──────────────────────────────────────

    @staticmethod
    def _check_reportlab() -> bool:
        try:
            import reportlab  # noqa: F401
            return True
        except ImportError:
            return False

    @staticmethod
    def _check_docx2pdf() -> bool:
        try:
            from docx2pdf import convert  # noqa: F401
            return True
        except ImportError:
            return False

    @staticmethod
    def _check_openpyxl() -> bool:
        try:
            import openpyxl  # noqa: F401
            return True
        except ImportError:
            return False