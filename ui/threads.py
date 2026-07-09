"""
UI线程模块
包含后台任务执行的线程组件
"""

import os
import shutil
import logging
from PySide6.QtCore import QThread, Signal

logger = logging.getLogger(__name__)


class FileImportThread(QThread):
    """后台文件导入线程（带进度）"""
    finished = Signal()
    progress = Signal(int)

    def __init__(self, src_paths, dst_folder, parent=None):
        super().__init__(parent)
        self.src_paths = src_paths
        self.dst_folder = dst_folder
        # 延迟到 run() 中创建目录，不阻塞构造函数
        self._dir_ready = False

    def run(self):
        if not self._dir_ready:
            os.makedirs(self.dst_folder, exist_ok=True)
            self._dir_ready = True

        # 先展开所有文件路径
        all_files = []
        for path in self.src_paths:
            if os.path.isfile(path):
                all_files.append(path)
            elif os.path.isdir(path):
                for root, _, files in os.walk(path):
                    for f in files:
                        all_files.append(os.path.join(root, f))

        total = len(all_files)
        if total == 0:
            self.finished.emit()
            return

        for i, file_path in enumerate(all_files):
            try:
                self._copy_file(file_path)
            except Exception as e:
                logger.error("文件处理失败: %s | %s", file_path, e)
            progress = int(min((i + 1) / total * 100, 100))
            self.progress.emit(progress)

        self.finished.emit()

    def _copy_file(self, file_path):
        """复制单个文件（自动重命名）"""
        fname = os.path.basename(file_path)
        dest = os.path.join(self.dst_folder, fname)
        counter = 1
        while os.path.exists(dest):
            name, ext = os.path.splitext(fname)
            dest = os.path.join(self.dst_folder, f"{name}({counter}){ext}")
            counter += 1
        shutil.copy2(file_path, dest)


class ExportWorker(QThread):
    """通用异步导出工作线程"""
    finished = Signal(str)
    error = Signal(str)
    progress = Signal(int)

    def __init__(self, export_func, save_path, status_text="导出中...", parent=None):
        super().__init__(parent)
        self.export_func = export_func
        self.save_path = save_path
        self.status_text = status_text

    def run(self):
        try:
            self.progress.emit(10)
            result = self.export_func(self.save_path)
            self.progress.emit(100)
            self.finished.emit(result or self.save_path)
        except Exception as e:
            self.error.emit(str(e))
