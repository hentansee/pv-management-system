"""导出事件处理器 — 从 main.py 拆分而来"""

import os
import logging
from datetime import datetime
from typing import Callable, Optional, Any, Tuple

from PySide6.QtWidgets import QFileDialog
from utils import show_success_message, show_error_message, show_warning_message
from config import ROOT_PATH

logger = logging.getLogger(__name__)


class ExportHandler:
    """导出事件处理器 — 负责所有导出操作的 UI 交互和调度"""

    def __init__(self, main_window):
        self._main = main_window

    @property
    def _current_project(self):
        return self._main.current_project

    @property
    def _projects(self):
        return self._main.projects

    # ──── 导出分发 ────

    def handle_export_request(self, export_type: str):
        """导出请求分发 — 委派给 ExportService 处理"""
        handlers = {
            'full_report':     lambda: self._generic_export(
                require_project=True,
                export_func=lambda p, path: _call_export("export_full_report", p, path),
                file_suffix="完整报告",
                ext=".docx", filter_str="Word (*.docx)"),
            'pdf_report':      lambda: self._generic_export(
                require_project=True,
                export_func=lambda p, path: _call_export("export_pdf_report", p, path),
                file_suffix="报告",
                ext=".pdf", filter_str="PDF (*.pdf)"),
            'zip_archive':     lambda: self._generic_export(
                require_project=True,
                export_func=lambda p, path: _call_export("export_zip_archive", p,
                    self._main.get_project_path(), path),
                file_suffix="归档",
                ext=".zip", filter_str="ZIP (*.zip)"),
            'profit_report':   lambda: self._generic_export(
                require_project=True,
                export_func=lambda p, path: _call_export("export_profit_report", p, path),
                file_suffix="收益报告",
                ext=".docx", filter_str="Word (*.docx)"),
            'projects_excel':  self._do_export_projects_excel,
        }
        handler = handlers.get(export_type)
        if handler:
            handler()
        else:
            self._main.statusBar().showMessage(f"「{export_type}」导出功能待实现", 3000)
            show_warning_message(self._main, "功能待实现",
                f"导出类型「{export_type}」尚未实现，后续版本将完善。")

    # ──── 通用导出模板方法 ────

    def _generic_export(
        self,
        export_func: Callable,
        file_suffix: str,
        ext: str = ".docx",
        filter_str: str = "",
        require_project: bool = True,
    ) -> None:
        """通用导出流程模板

        Args:
            export_func: 接收 (project, path) 或 (project, extra_arg, path) 并返回 (ok, msg) 的调用
            file_suffix: 文件名后缀（如"完整报告"、"归档"）
            ext: 文件扩展名（如 .docx）
            filter_str: 文件对话框过滤器
            require_project: 是否需要当前项目
        """
        if require_project and not self._current_project:
            show_warning_message(self._main, "请选择项目", "请先选择一个项目")
            return

        filename = f"{self._current_project.name}_{file_suffix}_{datetime.now().strftime('%Y%m%d')}{ext}"
        path, _ = QFileDialog.getSaveFileName(
            self._main, f"保存{file_suffix}", filename, filter_str)
        if not path:
            return

        ok, msg = export_func(self._current_project, path)
        if ok:
            show_success_message(self._main, "导出成功", f"{file_suffix}已保存：\n{path}")
        else:
            show_error_message(self._main, "导出失败", msg)

    # ──── 特殊导出（不走模板的项目汇总） ────

    def _do_export_projects_excel(self):
        """导出项目汇总 Excel（不走通用模板：使用目录选择器，无单个项目依赖）"""
        from services.export_service import export_projects_excel
        folder = QFileDialog.getExistingDirectory(self._main, "选择导出目录", ROOT_PATH)
        if not folder:
            return
        path = os.path.join(folder, f"项目汇总_{datetime.now().strftime('%Y%m%d')}.xlsx")
        ok, msg = export_projects_excel(self._projects, path)
        if ok:
            show_success_message(self._main, "导出成功", f"项目汇总已导出：\n{path}")
        else:
            show_error_message(self._main, "导出失败", msg)

    # ──── 统计分析报表 ────

    def export_statistics_report(self):
        """导出统计分析报表 — 汇总所有项目为 Excel"""
        if not self._projects:
            show_warning_message(self._main, "无数据", "当前没有项目数据可导出")
            return
        from services.export_service import export_statistics_report
        folder = QFileDialog.getExistingDirectory(self._main, "选择导出目录")
        if not folder:
            return
        path = os.path.join(folder, f"统计分析报表_{datetime.now().strftime('%Y%m%d')}.xlsx")
        ok, msg = export_statistics_report(self._projects, path)
        if ok:
            show_success_message(self._main, "导出成功", f"统计分析报表已保存:\n{path}")
        else:
            show_error_message(self._main, "导出失败", msg)


def _call_export(func_name: str, *args) -> Tuple[bool, str]:
    """动态调用 export_service 中的导出函数"""
    import importlib
    module = importlib.import_module("services.export_service")
    func = getattr(module, func_name)
    return func(*args)
