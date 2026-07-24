"""
UI 消息弹窗 — 从 utils/__init__.py 拆分（Phase 2.7）

保持 from utils import show_error_message 等导入兼容
（通过 utils/__init__.py 的 re-export）
"""

from typing import Optional
from PySide6.QtWidgets import QMessageBox, QWidget


def show_error_message(parent: Optional[QWidget], title: str, message: str) -> None:
    """统一错误提示"""
    QMessageBox.critical(parent, f"❌ {title}", message)


def show_success_message(parent: Optional[QWidget], title: str, message: str) -> None:
    """统一成功提示"""
    QMessageBox.information(parent, f"✅ {title}", message)


def show_warning_message(parent: Optional[QWidget], title: str, message: str) -> None:
    """统一警告提示"""
    QMessageBox.warning(parent, f"⚠️ {title}", message)


def confirm_action(parent: Optional[QWidget], title: str, message: str) -> bool:
    """统一确认对话框"""
    return QMessageBox.question(parent, title, message) == QMessageBox.Yes
