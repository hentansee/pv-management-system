"""
安全删除工具模块 - 提供高风险删除操作的统一安全机制

功能：
1. 路径安全校验（项目目录内、非系统路径、非关键路径）
2. 优先移至回收站（send2trash），回退到 PowerShell Move-Item
3. CLI 确认机制（y/N 提示 + --force 参数）
4. GUI 确认机制（QMessageBox）
"""

import os
import sys
import shutil
import argparse
import logging
from pathlib import Path
from typing import List, Optional, Union

logger = logging.getLogger(__name__)

# ============================================================
# 系统关键路径黑名单
# ============================================================
SYSTEM_CRITICAL_PATHS = [
    r"C:\Windows",
    r"C:\Program Files",
    r"C:\Program Files (x86)",
    r"C:\ProgramData",
    r"C:\Users\Default",
    r"C:\System Volume Information",
    r"C:\$Recycle.Bin",
    r"/System",
    r"/Library",
    r"/Applications",
    r"/usr",
    r"/bin",
    r"/sbin",
    r"/etc",
    r"/var",
    r"/boot",
    r"/root",
    r"/opt",
]


def is_safe_path(path: Union[str, Path], project_root: Optional[Union[str, Path]] = None) -> bool:
    """
    检查路径是否安全可删除。

    规则：
    1. 路径必须在项目目录内（如果指定了 project_root）
    2. 不能是系统关键路径
    3. 不能是盘符根目录

    Args:
        path: 要检查的路径
        project_root: 项目根目录，如果指定则要求 path 在其内部

    Returns:
        True 表示安全，False 表示不安全
    """
    path_obj = Path(path).resolve()

    # 检查是否是系统关键路径
    path_str = str(path_obj).replace("\\", "/").lower()
    for critical in SYSTEM_CRITICAL_PATHS:
        critical_norm = critical.replace("\\", "/").lower()
        if path_str == critical_norm or path_str.startswith(critical_norm + "/"):
            logger.warning(f"[安全检查] 拒绝删除系统关键路径: {path_obj}")
            return False

    # 检查是否是盘符根目录
    if path_obj.parent == path_obj:  # 根目录
        logger.warning(f"[安全检查] 拒绝删除根目录: {path_obj}")
        return False

    # 如果指定了项目根目录，检查路径是否在项目目录内
    if project_root is not None:
        root_obj = Path(project_root).resolve()
        try:
            path_obj.relative_to(root_obj)
        except ValueError:
            logger.warning(f"[安全检查] 路径不在项目目录内: {path_obj} (项目根: {root_obj})")
            return False

    # 额外的危险路径检查
    dangerous_patterns = [".git", ".svn", ".ssh", ".aws", ".kube", ".env"]
    for part in path_obj.parts:
        if part in dangerous_patterns:
            logger.warning(f"[安全检查] 拒绝删除敏感配置目录: {path_obj}")
            return False

    return True


def build_recycle_command(path: str) -> List[str]:
    """构造 Windows 回收站删除命令（PowerShell）。

    路径作为单独命令行参数传入（绑定 ``$args[0]``），绝不拼接进脚本字符串，
    杜绝文件名中的单引号/特殊字符造成命令注入（RCE）。
    """
    ps_script = (
        "$path = $args[0];"
        "$shell = New-Object -ComObject Shell.Application;"
        "$item = $shell.Namespace(0).ParseName($path);"
        "if ($item) { $item.InvokeVerb('delete'); Write-Output 'OK' }"
        " else { Write-Output 'FAIL: not found' }"
    )
    return ["powershell", "-NoProfile", "-Command", ps_script, path]


def safe_delete(path: Union[str, Path], project_root: Optional[Union[str, Path]] = None) -> bool:
    """
    安全删除文件或目录（优先移至回收站）。

    Args:
        path: 要删除的路径
        project_root: 项目根目录（用于安全检查）

    Returns:
        True 表示删除成功，False 表示失败
    """
    path_obj = Path(path)

    if not path_obj.exists():
        logger.debug(f"[安全删除] 路径不存在，跳过: {path_obj}")
        return True

    # 安全检查
    if not is_safe_path(path_obj, project_root):
        logger.error(f"[安全删除] 安全检查未通过，拒绝删除: {path_obj}")
        return False

    try:
        # 优先使用 send2trash（移至回收站）
        from send2trash import send2trash
        send2trash(str(path_obj))
        logger.info(f"[安全删除] 已移至回收站: {path_obj}")
        return True
    except ImportError:
        logger.debug("[安全删除] send2trash 不可用，回退到 PowerShell Move-Item")
    except Exception as e:
        logger.debug(f"[安全删除] send2trash 失败: {e}，回退到 PowerShell Move-Item")

    # 回退方案：Windows 使用 PowerShell Shell.Application 模拟回收站操作
    try:
        if sys.platform == "win32":
            import subprocess
            # 路径作为单独命令行参数传入，绝不拼接进脚本字符串（防 RCE）
            result = subprocess.run(
                build_recycle_command(str(path_obj)),
                capture_output=True, text=True, timeout=30,
            )
            if "OK" in result.stdout:
                logger.info(f"[安全删除] 已通过 Shell 移至回收站: {path_obj}")
                return True
            else:
                logger.error(f"[安全删除] Shell 删除失败: {result.stderr}")
                return False
        else:
            # Linux/macOS 回退：移动到 ~/.Trash
            trash_dir = Path.home() / ".Trash"
            trash_dir.mkdir(exist_ok=True)
            dest = trash_dir / path_obj.name
            # 处理重名
            if dest.exists():
                dest = trash_dir / f"{path_obj.stem}_{os.urandom(4).hex()}{path_obj.suffix}"
            shutil.move(str(path_obj), str(dest))
            logger.info(f"[安全删除] 已移至 ~/.Trash: {dest}")
            return True
    except Exception as e:
        logger.error(f"[安全删除] 删除失败 {path_obj}: {e}")
        return False


def confirm_delete_cli(paths: List[Union[str, Path]], force: bool = False) -> bool:
    """
    CLI 环境下的删除确认机制。

    如果 force=True，跳过确认直接返回 True。
    否则列出所有待删除路径并等待用户输入 y/N。

    Args:
        paths: 待删除的路径列表
        force: 是否强制删除（--force 参数）

    Returns:
        True 表示确认删除，False 表示取消
    """
    if force:
        logger.info("[确认机制] --force 已启用，跳过确认")
        return True

    if not paths:
        return True

    print("\n" + "=" * 60)
    print("⚠  高风险操作：即将删除以下路径")
    print("=" * 60)
    for i, p in enumerate(paths, 1):
        path_obj = Path(p)
        if path_obj.exists():
            if path_obj.is_dir():
                # 统计目录内的文件数
                try:
                    file_count = sum(1 for _ in path_obj.rglob("*") if _.is_file())
                    dir_count = sum(1 for _ in path_obj.rglob("*") if _.is_dir())
                    print(f"  {i}. 📁 {path_obj} (目录, 含 {file_count} 文件, {dir_count} 子目录)")
                except Exception:
                    print(f"  {i}. 📁 {path_obj} (目录)")
            else:
                size = path_obj.stat().st_size
                print(f"  {i}. 📄 {path_obj} ({size:,} 字节)")
        else:
            print(f"  {i}. ❓ {path_obj} (不存在)")
    print("=" * 60)

    try:
        answer = input("确认删除以上路径？(y/N): ").strip().lower()
        return answer in ("y", "yes")
    except (EOFError, KeyboardInterrupt):
        print("\n已取消。")
        return False


def add_force_argument(parser: argparse.ArgumentParser) -> None:
    """为 argparse 解析器添加 --force 参数。"""
    parser.add_argument(
        "--force", "-f",
        action="store_true",
        default=False,
        help="跳过删除确认，强制执行删除操作"
    )


def safe_delete_gui(
    path: Union[str, Path],
    parent_widget=None,
    title: str = "确认删除",
    project_root: Optional[Union[str, Path]] = None
) -> bool:
    """
    GUI 环境下的安全删除（带 QMessageBox 确认）。

    Args:
        path: 要删除的路径
        parent_widget: 父窗口组件
        title: 确认对话框标题
        project_root: 项目根目录

    Returns:
        True 表示删除成功，False 表示取消或失败
    """
    path_obj = Path(path)

    if not path_obj.exists():
        return True

    # 安全检查
    if not is_safe_path(path_obj, project_root):
        try:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.critical(
                parent_widget, "安全警告",
                f"安全检查未通过，拒绝删除：\n{path_obj}\n\n该路径不在项目目录内或为系统关键路径。"
            )
        except ImportError:
            # 非 GUI 环境，继续执行
            pass
        return False

    try:
        from PySide6.QtWidgets import QMessageBox

        # 统计信息
        if path_obj.is_dir():
            try:
                file_count = sum(1 for _ in path_obj.rglob("*") if _.is_file())
                msg = f"确定删除目录及其所有内容？\n\n{path_obj}\n\n包含 {file_count} 个文件\n\n文件将被移至回收站，可恢复。"
            except Exception:
                msg = f"确定删除目录？\n\n{path_obj}\n\n文件将被移至回收站，可恢复。"
        else:
            msg = f"确定删除文件？\n\n{path_obj}\n\n文件将被移至回收站，可恢复。"

        reply = QMessageBox.question(
            parent_widget, title, msg,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return False

    except ImportError:
        # 非 GUI 环境，记录日志并继续
        logger.warning(f"[安全删除-GUI] PySide6 不可用，跳过确认对话框")

    return safe_delete(path_obj, project_root)