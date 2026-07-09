"""库存管理 Tab — 入口文件。

Phase 2.6: 拆分到以下 Mixin 模块：
- stock_io_mixin.py: 入库/出库对话框、导入/导出
- history_mixin.py: 历史记录查询
- project_usage_mixin.py: 项目用料统计
"""

from __future__ import annotations

import logging
from datetime import datetime
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QListWidget, QLabel,
    QLineEdit, QPushButton, QTabWidget, QTableWidget, QTableWidgetItem,
    QComboBox, QDateEdit, QAbstractItemView, QStackedWidget, QHeaderView,
)
from PySide6.QtCore import Qt, QDate
from tabs.base_tab import BaseTab
from utils import show_error_message, show_success_message, confirm_action
from event_bus import EventBus
from tabs.inventory_tab.stock_io_mixin import StockIOMixin
from tabs.inventory_tab.history_mixin import HistoryMixin
from tabs.inventory_tab.project_usage_mixin import ProjectUsageMixin
from tabs.inventory_tab.table_mixin import TableMixin

logger = logging.getLogger(__name__)


class InventoryTab(StockIOMixin, HistoryMixin, ProjectUsageMixin, TableMixin, BaseTab):
    """库存管理 Tab — 组合了库存查询、入库/出库、历史记录、项目用料。"""

    def __init__(self, parent=None):
        self._inv_loading = False
        super().__init__(parent=parent)

    def init_ui(self):
        root = QWidget()
        root_vbox = QVBoxLayout(self)
        root_vbox.setContentsMargins(8, 8, 8, 8)
        root_vbox.setSpacing(6)

        top = QHBoxLayout()
        self.inv_search = QLineEdit()
        self.inv_search.setPlaceholderText("搜索物料编号或名称...")
        btn_search = QPushButton("🔍 搜索")
        btn_import_excel = QPushButton("📥 导入Excel")
        btn_import_db = QPushButton("💾 导入备份DB")
        btn_export_excel = QPushButton("📤 导出库存")
        btn_clear = QPushButton("🗑 清空数据", objectName="danger")
        top.addWidget(QLabel("搜索："))
        top.addWidget(self.inv_search, 1)
        top.addWidget(btn_search)
        top.addSpacing(16)
        top.addWidget(btn_import_excel)
        top.addWidget(btn_import_db)
        top.addWidget(btn_export_excel)
        top.addWidget(btn_clear)
        root_vbox.addLayout(top)

        body_splitter = QSplitter(Qt.Horizontal)
        body_splitter.setHandleWidth(1)

        left_container = QWidget()
        left_vbox = QVBoxLayout(left_container)
        left_vbox.setContentsMargins(0, 0, 0, 0)
        left_vbox.setSpacing(8)

        menu_title = QLabel("📦 库存管理")
        menu_title.setStyleSheet("""
            QLabel {
                font-size: 16px; font-weight: bold; color: #1565c0;
                padding: 8px 4px; border-bottom: 1px solid #dee2e6;
                background-color: #f1f8ff;
            }
        """)
        left_vbox.addWidget(menu_title)

        self.inv_menu = QListWidget()
        self.inv_menu.addItems(["📦 库存查询", "📥 入库操作", "📤 出库操作", "📋 历史记录", "🏗️ 项目用料"])
        self.inv_menu.setMinimumWidth(120)
        self.inv_menu.setMaximumWidth(180)
        self.inv_menu.setStyleSheet("""
            QListWidget {
                background-color: #f8f9fa; border: 1px solid #dee2e6;
                border-radius: 4px; padding: 4px;
            }
            QListWidget::item {
                padding: 10px 8px; font-size: 13px;
                border-radius: 3px; margin: 2px 0px;
            }
            QListWidget::item:selected {
                background-color: #007bff; color: white; font-weight: bold;
            }
            QListWidget::item:hover:!selected {
                background-color: #e9ecef;
            }
        """)
        self.inv_menu.setSelectionMode(QAbstractItemView.SingleSelection)
        left_vbox.addWidget(self.inv_menu)

        tip_label = QLabel("💡 选择一个功能")
        tip_label.setStyleSheet("color:#666; font-size:11px; padding:4px;")
        tip_label.setAlignment(Qt.AlignCenter)
        left_vbox.addWidget(tip_label)

        btn_cache_refresh = QPushButton("🔄 刷新缓存")
        btn_cache_refresh.setStyleSheet("""
            QPushButton {
                background-color: #e8f4fd; border: 1px solid #90caf9;
                border-radius: 4px; padding: 6px; font-size: 12px; color: #1565c0;
            }
            QPushButton:hover { background-color: #bbdefb; }
        """)
        btn_cache_refresh.clicked.connect(self._on_cache_refresh)
        left_vbox.addWidget(btn_cache_refresh)
        left_vbox.addStretch()

        self.inv_stack = QStackedWidget()

        # ── 库存查询页 ──
        page_stock = QWidget()
        stock_vbox = QVBoxLayout(page_stock)
        self.inv_category_tabs = QTabWidget()
        self.inv_category_tabs.setMaximumHeight(32)
        self.inv_category_tabs.addTab(QWidget(), "全部")
        stock_vbox.addWidget(self.inv_category_tabs)
        tip = QLabel("💡 双击库存表可修改，右键单击可删除物料或设置分类。")
        tip.setStyleSheet("color:#666; font-size:12px;")
        stock_vbox.addWidget(tip)
        self.inv_table_stock = QTableWidget()
        self.inv_table_stock.setColumnCount(8)
        self.inv_table_stock.setHorizontalHeaderLabels(
            ["物料名称", "规格", "单位", "当前库存", "预警阈值", "单价(元)", "库存状态", "分类"]
        )
        self.inv_table_stock.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.inv_table_stock.setSortingEnabled(True)
        self.inv_table_stock.setAlternatingRowColors(True)
        self.inv_table_stock.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.inv_table_stock.setContextMenuPolicy(Qt.CustomContextMenu)
        self.inv_table_stock.customContextMenuRequested.connect(self._on_table_context_menu)
        self.inv_table_stock.itemChanged.connect(self._on_item_changed)
        self.inv_table_stock.cellDoubleClicked.connect(self._on_stock_double_click)
        stock_vbox.addWidget(self.inv_table_stock)
        self.inv_stack.addWidget(page_stock)

        # ── 历史记录页 ──
        page_hist = QWidget()
        hist_vbox = QVBoxLayout(page_hist)
        hist_filter = QHBoxLayout()
        self.inv_cb_material = QComboBox()
        self.inv_cb_material.addItem("全部物料", "")
        self.inv_date_start = QDateEdit()
        self.inv_date_start.setCalendarPopup(True)
        self.inv_date_start.setDate(QDate.currentDate().addMonths(-1))
        self.inv_date_end = QDateEdit()
        self.inv_date_end.setCalendarPopup(True)
        self.inv_date_end.setDate(QDate.currentDate())
        btn_hist_query = QPushButton("查询")
        btn_hist_export = QPushButton("📤 导出历史")
        hist_filter.addWidget(QLabel("物料："))
        hist_filter.addWidget(self.inv_cb_material, 1)
        hist_filter.addWidget(QLabel("开始："))
        hist_filter.addWidget(self.inv_date_start)
        hist_filter.addWidget(QLabel("结束："))
        hist_filter.addWidget(self.inv_date_end)
        hist_filter.addWidget(btn_hist_query)
        hist_filter.addWidget(btn_hist_export)
        hist_vbox.addLayout(hist_filter)
        self.inv_table_hist = QTableWidget()
        self.inv_table_hist.setColumnCount(8)
        self.inv_table_hist.setHorizontalHeaderLabels(
            ["时间", "物料编码", "类型", "数量", "单价", "经办人", "项目", "备注"]
        )
        self.inv_table_hist.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.inv_table_hist.setAlternatingRowColors(True)
        self.inv_table_hist.setEditTriggers(QAbstractItemView.NoEditTriggers)
        hist_vbox.addWidget(self.inv_table_hist)
        self.inv_stack.addWidget(page_hist)

        # ── 项目用料页 ──
        page_proj = QWidget()
        proj_vbox = QVBoxLayout(page_proj)
        proj_filter = QHBoxLayout()
        self.inv_cb_proj = QComboBox()
        self._refresh_project_combo()
        btn_proj_query = QPushButton("查询用料")
        proj_filter.addWidget(QLabel("选择项目："))
        proj_filter.addWidget(self.inv_cb_proj, 1)
        proj_filter.addWidget(btn_proj_query)
        proj_vbox.addLayout(proj_filter)
        self.inv_table_proj = QTableWidget()
        self.inv_table_proj.setColumnCount(7)
        self.inv_table_proj.setHorizontalHeaderLabels(
            ["时间", "物料编号", "物料名称", "数量", "单位", "经办人", "备注"]
        )
        self.inv_table_proj.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.inv_table_proj.setAlternatingRowColors(True)
        self.inv_table_proj.setEditTriggers(QAbstractItemView.NoEditTriggers)
        proj_vbox.addWidget(self.inv_table_proj)
        self.inv_proj_summary = QLabel("用料汇总：暂无数据")
        self.inv_proj_summary.setStyleSheet("color:#1565c0;font-weight:bold;padding:4px;")
        proj_vbox.addWidget(self.inv_proj_summary)
        self.inv_stack.addWidget(page_proj)

        body_splitter.addWidget(left_container)
        body_splitter.addWidget(self.inv_stack)
        body_splitter.setSizes([200, 800])
        body_splitter.setStretchFactor(1, 1)
        root_vbox.addWidget(body_splitter, 1)

        bottom = QHBoxLayout()
        self.inv_lb_total = QLabel("库存总数：0")
        self.inv_lb_warn = QLabel("预警物料：0")
        self.inv_lb_msg = QLabel("就绪")
        self.inv_lb_msg.setStyleSheet("color:#666;")
        bottom.addWidget(self.inv_lb_total)
        bottom.addSpacing(20)
        bottom.addWidget(self.inv_lb_warn)
        bottom.addStretch()
        bottom.addWidget(self.inv_lb_msg)
        root_vbox.addLayout(bottom)

        # 信号连接
        self.inv_menu.currentRowChanged.connect(self._on_menu_changed)
        btn_search.clicked.connect(self._search_stock)
        self.inv_search.returnPressed.connect(self._search_stock)
        btn_import_excel.clicked.connect(self._import_excel)
        btn_import_db.clicked.connect(self._import_db)
        btn_export_excel.clicked.connect(self._export_stock)
        btn_clear.clicked.connect(self._clear_all)
        btn_hist_query.clicked.connect(self._load_history)
        btn_hist_export.clicked.connect(self._export_history)
        btn_proj_query.clicked.connect(self._load_proj_usage)

        self.inv_menu.setCurrentRow(0)
        self._search_stock()

    # ── 数据库连接 ───────────────────────────────────────────────────

    # ── 菜单路由 ─────────────────────────────────────────────────────

    def _on_menu_changed(self, idx):
        if idx < 0:
            return
        if idx == 0:
            self.inv_stack.setCurrentIndex(0)
            self._search_stock()
        elif idx == 1:
            self._io_dialog("入库")
            self.inv_menu.blockSignals(True)
            self.inv_menu.setCurrentRow(0)
            self.inv_menu.blockSignals(False)
        elif idx == 2:
            self._io_dialog("出库")
            self.inv_menu.blockSignals(True)
            self.inv_menu.setCurrentRow(0)
            self.inv_menu.blockSignals(False)
        elif idx == 3:
            self.inv_stack.setCurrentIndex(1)
            self._refresh_material_combo()
            self._load_history()
        elif idx == 4:
            self.inv_stack.setCurrentIndex(2)
            self._refresh_project_combo()

    # ── 清空数据 ─────────────────────────────────────────────────────

    def _clear_all(self):
        if confirm_action(self, "确认清空", "确定清空所有库存数据？此操作不可恢复！"):
            try:
                from db import clear_all_materials
                if clear_all_materials():
                    self._search_stock()
                    show_success_message(self, "清空成功", "所有库存数据已清空")
                else:
                    show_error_message(self, "清空失败", "数据库操作失败")
            except Exception as e:
                show_error_message(self, "清空失败", str(e))

    # ── BaseTab 接口 ────────────────────────────────────────────────

    def set_project(self, project):
        pass

    def load_data(self):
        self._search_stock()

    def save_data(self):
        pass

    def clear(self):
        self.inv_table_stock.setRowCount(0)
        self.inv_table_hist.setRowCount(0)
        self.inv_table_proj.setRowCount(0)
