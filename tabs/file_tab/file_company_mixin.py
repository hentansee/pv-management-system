"""FileTab — 公司常备文件 Mixin（路径管理、对话框）"""

from __future__ import annotations

import os
import json

from PySide6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QDialog, QLabel, QPushButton, QTreeWidget,
    QTreeWidgetItem, QFileDialog,
)
from PySide6.QtCore import Qt

from utils import show_success_message
from config import ROOT_PATH
from services.package_checker import COMPANY_FILES


class FileCompanyMixin:
    """公司常备文件路径管理。

    期望宿主类提供：
    - ``self.project`` — 当前项目对象（可选）
    """

    def _company_data_path(self) -> str:
        """公司常备文件数据存储路径"""
        return os.path.join(ROOT_PATH, "_company_files.json")

    def _load_company_data(self) -> dict:
        """加载公司常备文件路径（带内存缓存，避免每次刷新读磁盘 JSON）"""
        if hasattr(self, '_company_data_cache') and self._company_data_cache is not None:
            return self._company_data_cache
        p = self._company_data_path()
        if os.path.exists(p):
            try:
                data = json.load(open(p, encoding="utf-8"))
            except Exception:
                data = {}
        else:
            data = {}
        self._company_data_cache = data
        return data

    def _save_company_data(self, data: dict):
        """保存公司常备文件路径（更新内存缓存 + 写磁盘）"""
        self._company_data_cache = data
        os.makedirs(os.path.dirname(self._company_data_path()), exist_ok=True)
        with open(self._company_data_path(), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def _invalidate_company_cache(self):
        """失效公司常备文件缓存（切换项目或清理时调用）"""
        self._company_data_cache = None

    def _on_company_files(self):
        """编辑公司常备文件"""
        data = self._load_company_data()
        dlg = QDialog(self)
        dlg.setWindowTitle("🏢 公司常备文件")
        dlg.resize(500, 400)
        lo = QVBoxLayout(dlg)

        tree = QTreeWidget()
        tree.setHeaderLabels(["文件项", "路径"])
        tree.setColumnWidth(0, 180)
        tree.setAlternatingRowColors(True)
        lo.addWidget(QLabel("设置各公司常备文件的路径："))
        lo.addWidget(tree, 1)

        rows = {}
        for cf in COMPANY_FILES:
            item = QTreeWidgetItem([cf, data.get(cf, "")])
            rows[cf] = item
            tree.addTopLevelItem(item)

        btn_row = QHBoxLayout()
        btn_set = QPushButton("📁 选择文件")
        btn_clear = QPushButton("🗑️ 清除")
        btn_ok = QPushButton("✅ 保存")
        btn_row.addWidget(btn_set)
        btn_row.addWidget(btn_clear)
        btn_row.addStretch(1)
        btn_row.addWidget(btn_ok)
        lo.addLayout(btn_row)

        def on_set():
            sel = tree.currentItem()
            if not sel:
                return
            fp, _ = QFileDialog.getOpenFileName(dlg, "选择文件")
            if fp:
                sel.setText(1, fp)

        def on_clear():
            sel = tree.currentItem()
            if sel:
                sel.setText(1, "")

        btn_set.clicked.connect(on_set)
        btn_clear.clicked.connect(on_clear)

        def on_save():
            new_data = {}
            for cf in COMPANY_FILES:
                path = rows[cf].text(1)
                if path:
                    new_data[cf] = path
            self._save_company_data(new_data)
            show_success_message(dlg, "保存成功", "公司常备文件路径已保存")
            dlg.accept()

        btn_ok.clicked.connect(on_save)
        dlg.exec()
