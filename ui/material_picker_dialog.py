# -*- coding: utf-8 -*-
"""
库存物料选择对话框 — 从 materials 表选取物料，快照其单价到设备配置
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTableWidget,
    QTableWidgetItem, QHeaderView, QPushButton, QLabel,
    QLineEdit, QComboBox, QAbstractItemView,
)
from PySide6.QtCore import Qt


class MaterialPickerDialog(QDialog):
    """库存物料选择对话框

    展示 materials 表中的物料清单，选中后通过 selected_material 属性获取。
    返回: {"code": str, "name": str, "spec": str, "unit_price": float}
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("选择库存物料 - 快照价格")
        self.resize(700, 500)
        self._selected = None

        layout = QVBoxLayout(self)

        # 筛选行
        filter_row = QHBoxLayout()
        self.filter_category = QComboBox()
        self.filter_category.setMinimumWidth(120)
        self.filter_category.currentTextChanged.connect(self._refresh)
        filter_row.addWidget(QLabel("分类:"))
        filter_row.addWidget(self.filter_category)

        self.filter_search = QLineEdit()
        self.filter_search.setPlaceholderText("搜索物料名称/规格...")
        self.filter_search.textChanged.connect(self._refresh)
        filter_row.addWidget(self.filter_search, 1)
        layout.addLayout(filter_row)

        # 物料表格
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["物料编码", "物料名称", "规格", "单价(元)", "库存"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.doubleClicked.connect(self._confirm)
        layout.addWidget(self.table, stretch=1)

        # 提示
        layout.addWidget(QLabel("双击或选中后点击确认，将自动填入物料单价（快照锁定）"))

        # 按钮行
        btn_row = QHBoxLayout()
        btn_cancel = QPushButton("取消")
        btn_cancel.clicked.connect(self.reject)
        btn_confirm = QPushButton("确认选择")
        btn_confirm.setStyleSheet(
            "background:#2196F3; color:white; font-weight:bold; padding:6px 20px; border-radius:4px;"
        )
        btn_confirm.clicked.connect(self._confirm)
        btn_row.addStretch()
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_confirm)
        layout.addLayout(btn_row)

        self._load_categories()
        self._refresh()

    @property
    def selected_material(self):
        """获取选中的物料信息"""
        return self._selected

    def _load_categories(self):
        """加载物料分类列表"""
        from db import get_material_categories
        self.filter_category.addItem("全部", "")
        try:
            for cat in get_material_categories():
                self.filter_category.addItem(cat, cat)
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"加载物料分类失败: {e}")

    def _refresh(self):
        """刷新物料表格"""
        from db import get_materials
        category = self.filter_category.currentData()
        keyword = self.filter_search.text().strip()

        try:
            rows = get_materials(category=category or "", keyword=keyword)

            self.table.setRowCount(len(rows))
            for i, r in enumerate(rows):
                self.table.setItem(i, 0, QTableWidgetItem(str(r["code"])))
                self.table.setItem(i, 1, QTableWidgetItem(r["name"]))
                self.table.setItem(i, 2, QTableWidgetItem(r["spec"] or ""))
                price_item = QTableWidgetItem(f"{r['unit_price']:.2f}")
                price_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(i, 3, price_item)
                stock_item = QTableWidgetItem(str(r["stock"]))
                stock_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(i, 4, stock_item)
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"加载物料列表失败: {e}")

    def _confirm(self):
        """确认选择"""
        row = self.table.currentRow()
        if row < 0:
            return
        try:
            self._selected = {
                "code": self.table.item(row, 0).text(),
                "name": self.table.item(row, 1).text(),
                "spec": self.table.item(row, 2).text(),
                "unit_price": float(self.table.item(row, 3).text()),
                "stock": self.table.item(row, 4).text(),
            }
            self.accept()
        except (ValueError, AttributeError):
            pass
