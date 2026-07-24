"""FileTab — 文件操作 Mixin（上传、导入、清空）"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QFileDialog
from PySide6.QtCore import QTimer

from utils import show_warning_message, show_success_message, confirm_action
from event_bus import EventBus
import delete_safety

if TYPE_CHECKING:
    from PySide6.QtWidgets import QTreeWidgetItem


class FileOperationsMixin:
    """文件上传/导入/清空操作。

    期望宿主类提供：
    - ``self.project`` — 当前项目对象
    - ``self._get_project_path()`` — 返回项目文件存储目录
    - ``self._refresh_all()`` — 刷新所有 UI
    - ``self.progress_bar`` — QProgressBar 实例
    """

    def _assert_host_contract(self):
        assert hasattr(self, 'project'), (
            f"{type(self).__name__} 宿主必须提供 project 属性"
        )
        assert hasattr(self, '_get_project_path'), (
            f"{type(self).__name__} 宿主必须提供 _get_project_path()"
        )

    def upload_file(self):
        """链接文件到当前项目"""
        self._assert_host_contract()
        if not self.project:
            show_warning_message(self, "选择项目", "请先选择项目！")
            return
        files, _ = QFileDialog.getOpenFileNames()
        if not files:
            return
        dst = self._get_project_path()
        self._start_import(files, dst)

    def upload_folder(self):
        """扫描文件夹并导入匹配项目名的文件"""
        self._assert_host_contract()
        if not self.project:
            show_warning_message(self, "选择项目", "请先选择项目！")
            return
        folder = QFileDialog.getExistingDirectory(self, "选择要扫描的文件夹")
        if not folder:
            return
        dst = self._get_project_path()
        self._start_import([folder], dst)

    def _start_import(self, paths, dst):
        EventBus.instance().status_message.emit("正在导入文件...", 0)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        from ui.threads import FileImportThread
        self.import_thread = FileImportThread(paths, dst)
        self.import_thread.finished.connect(self._on_import_finished)
        self.import_thread.progress.connect(self.progress_bar.setValue)
        self.import_thread.start()

    def _on_import_finished(self):
        self.progress_bar.setVisible(False)
        self._refresh_all()
        EventBus.instance().status_message.emit("文件导入完成！", 2000)
        show_success_message(self, "导入成功", "文件导入完成！")

    def clear_project_files(self):
        """清空当前项目的所有文件"""
        self._assert_host_contract()
        if not self.project:
            return
        pkg_path = self._get_project_path()
        if not os.path.isdir(pkg_path):
            show_warning_message(self, "无文件", "当前项目目录不存在")
            return
        if not confirm_action(self, "确认清空", f"确定清空项目「{self.project.name}」的所有文件？"):
            return
        count = 0
        for root, _dirs, files in os.walk(pkg_path):
            for f in files:
                fp = os.path.join(root, f)
                try:
                    delete_safety.safe_delete(fp)
                    count += 1
                except Exception:
                    pass
        self._refresh_all()
        show_success_message(self, "清空完成", f"已清空 {count} 个文件")
