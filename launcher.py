# -*- coding: utf-8 -*-
"""
光伏智云管理系统 — 启动器

这是本应用的唯一入口点。
直接运行:
    python launcher.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

# 初始化日志配置（必须在其他模块导入前执行）
from logging_config import setup_logging
setup_logging()

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFont


def main():
    """主函数"""
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    font = QFont("Microsoft YaHei UI", 10)
    app.setFont(font)

    from main import PVAllInOne
    window = PVAllInOne()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
