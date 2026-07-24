"""
光伏智云管理系统 — 启动器

这是本应用的唯一入口点。
直接运行:
    python launcher.py
"""

import sys
import os
import logging

sys.path.insert(0, os.path.dirname(__file__))

# 初始化日志配置（必须在其他模块导入前执行）
from logging_config import setup_logging
setup_logging()

from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtGui import QFont

logger = logging.getLogger(__name__)


class PVApplication(QApplication):
    """捕获事件循环（slot 回调）中未处理的异常，避免被 PySide 静默吞掉。"""

    def notify(self, receiver, event):
        try:
            return super().notify(receiver, event)
        except Exception:
            logger.exception("事件循环中捕获到未处理异常")
            return False


def _global_except_hook(exc_type, exc_value, exc_tb):
    """顶层未捕获异常的兜底：记录日志并弹窗提示。"""
    logger.error("未捕获的顶层异常", exc_info=(exc_type, exc_value, exc_tb))
    app = QApplication.instance()
    if app is not None:
        try:
            QMessageBox.critical(
                None, "未预期的错误",
                f"程序遇到未预期错误：{exc_value}\n已记录到日志，请重启软件。",
            )
        except Exception:
            pass


def main():
    """主函数"""
    sys.excepthook = _global_except_hook
    app = PVApplication(sys.argv)
    app.setStyle("Fusion")

    font = QFont("Microsoft YaHei UI", 10)
    app.setFont(font)

    from main import PVAllInOne
    window = PVAllInOne()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
