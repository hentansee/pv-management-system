"""FileTab — 文件预览与操作 Mixin（双击、分类编辑、PDF合并、HTML报告）"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QDialog, QLabel, QComboBox, QPushButton, QFileDialog,
)
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from utils import show_warning_message, show_error_message, show_success_message

if TYPE_CHECKING:
    from PySide6.QtWidgets import QTreeWidgetItem


class FilePreviewMixin:
    """文件预览、分类编辑、PDF 合并、HTML 报告生成。

    期望宿主类提供：
    - ``self.project`` — 当前项目对象
    - ``self._get_project_path()`` — 返回项目文件存储目录
    - ``self._scan_project_files()`` — 扫描项目文件
    - ``self._refresh_all()`` — 刷新所有 UI
    - ``self.file_tree`` — QTreeWidget 实例
    """

    def _on_file_double_click(self, item: "QTreeWidgetItem", col: int):
        """双击：普通文件弹分类修改对话框；Ctrl+双击直接打开文件"""
        path = item.data(0, Qt.UserRole)
        if not path or path == "__category__":
            return
        modifiers = QApplication.keyboardModifiers()
        if modifiers == Qt.ControlModifier:
            if os.path.exists(path):
                os.startfile(path)
            return
        # 修改文件分类
        self._edit_file_category(item, path)

    def _edit_file_category(self, item: "QTreeWidgetItem", filepath: str):
        """弹出分类修改对话框，确认后移动文件到对应子目录"""
        from services.package_checker import ALL_CATEGORIES
        categories = ALL_CATEGORIES
        current_cat = item.text(1) if item.columnCount() > 1 else "未分类"
        dlg = QDialog(self)
        dlg.setWindowTitle("修改文件分类")
        dlg.resize(300, 120)
        lo = QVBoxLayout(dlg)
        lo.addWidget(QLabel(f"文件：{item.text(0)}"))
        combo = QComboBox()
        combo.addItems(categories)
        if current_cat in categories:
            combo.setCurrentText(current_cat)
        lo.addWidget(combo)
        btn_lo = QHBoxLayout()
        btn_ok = QPushButton("确定")
        btn_ok.clicked.connect(dlg.accept)
        btn_cancel = QPushButton("取消")
        btn_cancel.clicked.connect(dlg.reject)
        btn_lo.addStretch(1)
        btn_lo.addWidget(btn_ok)
        btn_lo.addWidget(btn_cancel)
        lo.addLayout(btn_lo)
        if dlg.exec() != QDialog.Accepted:
            return
        new_cat = combo.currentText()
        if new_cat == current_cat:
            return
        # 移动到分类子目录
        pkg_path = self._get_project_path()
        target_dir = os.path.join(pkg_path, new_cat)
        os.makedirs(target_dir, exist_ok=True)
        dest = os.path.join(target_dir, os.path.basename(filepath))
        try:
            if os.path.normpath(filepath) != os.path.normpath(dest):
                if os.path.exists(dest):
                    base, ext = os.path.splitext(dest)
                    i = 1
                    while os.path.exists(f"{base}_{i}{ext}"):
                        i += 1
                    dest = f"{base}_{i}{ext}"
                os.rename(filepath, dest)
            self._refresh_all()
            show_success_message(self, "分类已修改", f"已移动到：{new_cat}")
        except Exception as e:
            show_error_message(self, "移动失败", str(e))

    def on_merge_pdf(self):
        """合并选中文件为 PDF"""
        if not self.project:
            show_warning_message(self, "选择项目", "请先选择项目！")
            return
        items = self.file_tree.selectedItems()
        items = [it for it in items if it.data(0, Qt.UserRole) and it.data(0, Qt.UserRole) != "__category__"]
        if not items:
            show_warning_message(self, "选择文件", "请选择要合并的文件！")
            return
        candidates = []
        for it in items:
            p = it.data(0, Qt.UserRole)
            if p and os.path.exists(p):
                candidates.append({"src": p, "label": it.text(0)})
        if not candidates:
            show_error_message(self, "无可合并文件", "选中的文件不存在！")
            return
        out_path, _ = QFileDialog.getSaveFileName(
            self, "保存合并PDF",
            os.path.join(self._get_project_path(), f"{self.project.name}_合并.pdf"),
            "PDF (*.pdf)",
        )
        if not out_path:
            return
        from services.pdf_merge import merge_files_to_pdf
        result = merge_files_to_pdf(candidates, out_path, normalize_to_a4=self.chk_a4.isChecked())
        if result["success"]:
            msg = f"已合并 {result['files_merged']} 个文件 → {result['pages']} 页\n{out_path}"
            skipped = result["files_skipped"]
            if skipped:
                msg += "\n\n跳过 {} 个:\n".format(len(skipped)) + "\n".join(
                    f"  - {os.path.basename(s)}: {r}" for s, r in skipped
                )
            show_success_message(self, "合并完成", msg)
        else:
            errs = "\n".join(f"  - {os.path.basename(s)}: {r}" for s, r in result["files_skipped"])
            show_error_message(self, "合并失败", f"未能合并任何文件。\n{errs}")

    def on_generate_report(self):
        """生成资料包完整性 HTML 报告"""
        if not self.project:
            show_warning_message(self, "选择项目", "请先选择项目！")
            return
        out_dir = QFileDialog.getExistingDirectory(self, "选择HTML报告保存目录", self._get_project_path())
        if not out_dir:
            return
        files = self._scan_project_files()
        from services.file_report_generator import generate_report_html, save_report
        html = generate_report_html(self.project.name, files)
        filepath = save_report(html, out_dir, self.project.name)
        show_success_message(self, "导出成功", f"HTML报告已生成:\n{filepath}")
