# -*- coding: utf-8 -*-
"""
安全删除模块测试 - test_delete_safety.py

测试覆盖：
1. is_safe_path 路径安全检查
2. safe_delete 安全删除（回收站）
3. safe_delete_gui GUI确认（无GUI回退）
4. confirm_delete_cli 命令行确认
5. add_force_argument argparse集成
6. 系统关键路径拒绝测试
7. 项目目录边界测试
"""

import os
import sys
import tempfile
import shutil
import argparse
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

# 将项目根目录加入 sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import delete_safety


# ============================================================
# Fixtures
# ============================================================

@pytest.fixture
def temp_dir():
    """创建临时目录用于测试"""
    d = tempfile.mkdtemp()
    yield Path(d)
    # 清理
    if os.path.exists(d):
        shutil.rmtree(d, ignore_errors=True)


@pytest.fixture
def temp_file(temp_dir):
    """创建临时文件用于测试"""
    f = temp_dir / "test_file.txt"
    f.write_text("test content")
    return f


@pytest.fixture
def temp_subdir(temp_dir):
    """创建含文件的临时子目录"""
    sub = temp_dir / "subdir"
    sub.mkdir()
    (sub / "a.txt").write_text("a")
    (sub / "b.txt").write_text("b")
    return sub


@pytest.fixture
def project_root(temp_dir):
    """模拟项目根目录"""
    return temp_dir


# ============================================================
# 1. is_safe_path 测试
# ============================================================

class TestIsSafePath:
    """路径安全检查测试"""

    def test_normal_file_is_safe(self, temp_file, project_root):
        """普通文件应通过安全检查"""
        assert delete_safety.is_safe_path(temp_file, project_root) is True

    def test_normal_dir_is_safe(self, temp_subdir, project_root):
        """普通目录应通过安全检查"""
        assert delete_safety.is_safe_path(temp_subdir, project_root) is True

    def test_system_path_windows_rejected(self):
        """Windows 系统关键路径应被拒绝"""
        assert delete_safety.is_safe_path(r"C:\Windows\System32") is False
        assert delete_safety.is_safe_path(r"C:\Program Files") is False
        assert delete_safety.is_safe_path(r"C:\Program Files (x86)") is False
        assert delete_safety.is_safe_path(r"C:\ProgramData") is False
        assert delete_safety.is_safe_path(r"C:\Windows") is False

    def test_system_path_linux_rejected(self):
        """Linux 系统关键路径应被拒绝（仅 Linux 验证）"""
        if sys.platform == "linux":
            assert delete_safety.is_safe_path("/usr/bin") is False
            assert delete_safety.is_safe_path("/etc/nginx") is False
            assert delete_safety.is_safe_path("/bin") is False
            assert delete_safety.is_safe_path("/boot") is False
        else:
            pass

    def test_path_outside_project_root_rejected(self, temp_file):
        """项目目录外的路径应被拒绝"""
        # 创建一个与 temp_file 无关的目录作为 project_root
        unrelated_root = Path(tempfile.gettempdir()) / "unrelated_test_root"
        unrelated_root.mkdir(exist_ok=True)
        try:
            assert delete_safety.is_safe_path(temp_file, project_root=unrelated_root) is False
        finally:
            unrelated_root.rmdir()

    def test_path_inside_project_root_accepted(self, temp_file, project_root):
        """项目目录内的路径应通过"""
        assert delete_safety.is_safe_path(temp_file, project_root) is True

    def test_root_directory_rejected(self):
        """盘符根目录应被拒绝"""
        assert delete_safety.is_safe_path("C:\\") is False

    def test_sensitive_config_rejected(self, temp_dir):
        """敏感配置目录应被拒绝"""
        git_dir = temp_dir / ".git"
        git_dir.mkdir(exist_ok=True)
        assert delete_safety.is_safe_path(git_dir) is False

    def test_nonexistent_path_still_checked(self):
        """不存在的路径也应进行安全检查"""
        assert delete_safety.is_safe_path(r"C:\Windows\fake_dir") is False


# ============================================================
# 2. safe_delete 测试
# ============================================================

class TestSafeDelete:
    """安全删除测试"""

    def test_delete_nonexistent_path(self):
        """删除不存在的路径应返回 True（幂等）"""
        assert delete_safety.safe_delete("/tmp/nonexistent_xyz123") is True

    def test_delete_system_path_rejected(self):
        """删除系统路径应返回 False（路径存在时安全检查拒绝）"""
        if sys.platform == "win32":
            result = delete_safety.safe_delete(r"C:\Windows\System32")
            assert result is False

    @patch("send2trash.send2trash")
    def test_delete_file(self, mock_send2trash, temp_file):
        """删除普通文件应成功"""
        assert temp_file.exists()
        result = delete_safety.safe_delete(temp_file)
        assert result is True
        mock_send2trash.assert_called_once()

    @patch("send2trash.send2trash")
    def test_delete_directory(self, mock_send2trash, temp_subdir):
        """删除目录应成功"""
        assert temp_subdir.exists()
        result = delete_safety.safe_delete(temp_subdir)
        assert result is True
        mock_send2trash.assert_called_once()

    def test_delete_sensitive_config(self, temp_dir):
        """删除敏感配置目录应被拒绝"""
        git_dir = temp_dir / ".git"
        git_dir.mkdir(exist_ok=True)
        (git_dir / "config").write_text("test")
        assert delete_safety.safe_delete(git_dir) is False


# ============================================================
# 3. safe_delete_gui 测试（无GUI环境回退）
# ============================================================

class TestSafeDeleteGUI:
    """GUI 安全删除测试（模拟无GUI环境）"""

    @patch("send2trash.send2trash")
    def test_gui_delete_file_without_qt(self, mock_send2trash, temp_file):
        """无 PySide6 时应回退到普通安全删除"""
        with patch.dict(sys.modules, {"PySide6": None, "PySide6.QtWidgets": None}):
            result = delete_safety.safe_delete_gui(temp_file)
            assert result is True
            mock_send2trash.assert_called_once()

    def test_gui_delete_system_path(self):
        """GUI 删除系统路径应拒绝（路径存在时安全检查拒绝）"""
        with patch.dict(sys.modules, {"PySide6": None, "PySide6.QtWidgets": None}):
            if sys.platform == "win32":
                result = delete_safety.safe_delete_gui(r"C:\Windows\System32")
                assert result is False

    @patch("send2trash.send2trash")
    def test_gui_delete_with_qt_mocked(self, mock_send2trash, temp_file):
        """存在 PySide6 时，模拟用户点击 Yes"""
        mock_qmessagebox = MagicMock()
        mock_qmessagebox.Yes = 0x00004000
        mock_qmessagebox.No = 0x00010000
        mock_qmessagebox.question.return_value = 0x00004000  # Yes

        with patch.dict(sys.modules, {
            "PySide6": MagicMock(),
            "PySide6.QtWidgets": MagicMock(QMessageBox=mock_qmessagebox),
        }):
            result = delete_safety.safe_delete_gui(temp_file)
            assert result is True
            mock_send2trash.assert_called_once()


# ============================================================
# 4. confirm_delete_cli 测试
# ============================================================

class TestConfirmDeleteCLI:
    """CLI 确认机制测试"""

    def test_force_skips_confirmation(self, temp_file):
        """--force 参数应跳过确认"""
        result = delete_safety.confirm_delete_cli([temp_file], force=True)
        assert result is True

    def test_empty_paths_returns_true(self):
        """空路径列表应返回 True"""
        result = delete_safety.confirm_delete_cli([], force=False)
        assert result is True

    def test_user_confirms_yes(self, temp_file):
        """用户输入 y 应返回 True"""
        with patch("builtins.input", return_value="y"):
            result = delete_safety.confirm_delete_cli([temp_file], force=False)
            assert result is True

    def test_user_confirms_yes_uppercase(self, temp_file):
        """用户输入 Y 应返回 True"""
        with patch("builtins.input", return_value="Y"):
            result = delete_safety.confirm_delete_cli([temp_file], force=False)
            assert result is True

    def test_user_confirms_full_word(self, temp_file):
        """用户输入 yes 应返回 True"""
        with patch("builtins.input", return_value="yes"):
            result = delete_safety.confirm_delete_cli([temp_file], force=False)
            assert result is True

    def test_user_declines_no(self, temp_file):
        """用户输入 n 应返回 False"""
        with patch("builtins.input", return_value="n"):
            result = delete_safety.confirm_delete_cli([temp_file], force=False)
            assert result is False

    def test_user_declines_other(self, temp_file):
        """用户输入其他内容应返回 False"""
        with patch("builtins.input", return_value="maybe"):
            result = delete_safety.confirm_delete_cli([temp_file], force=False)
            assert result is False

    def test_eof_interrupt(self, temp_file):
        """EOF/KeyboardInterrupt 应返回 False"""
        with patch("builtins.input", side_effect=EOFError):
            result = delete_safety.confirm_delete_cli([temp_file], force=False)
            assert result is False


# ============================================================
# 5. add_force_argument 测试
# ============================================================

class TestAddForceArgument:
    """--force 参数集成测试"""

    def test_add_force_argument_default_false(self):
        """默认 --force 应为 False"""
        parser = argparse.ArgumentParser()
        delete_safety.add_force_argument(parser)
        args = parser.parse_args([])
        assert args.force is False

    def test_add_force_argument_explicit(self):
        """--force 参数应被正确解析"""
        parser = argparse.ArgumentParser()
        delete_safety.add_force_argument(parser)
        args = parser.parse_args(["--force"])
        assert args.force is True

    def test_add_force_argument_short_flag(self):
        """-f 短参数应被正确解析"""
        parser = argparse.ArgumentParser()
        delete_safety.add_force_argument(parser)
        args = parser.parse_args(["-f"])
        assert args.force is True


# ============================================================
# 6. SYSTEM_CRITICAL_PATHS 定义完整性测试
# ============================================================

class TestSystemCriticalPaths:
    """系统关键路径黑名单测试"""

    def test_windows_paths_present(self):
        """Windows 关键路径应在黑名单中"""
        paths_lower = [p.lower() for p in delete_safety.SYSTEM_CRITICAL_PATHS]
        assert "c:\\windows" in paths_lower
        assert "c:\\program files" in paths_lower
        assert "c:\\program files (x86)" in paths_lower
        assert "c:\\programdata" in paths_lower

    def test_linux_paths_present(self):
        """Linux 关键路径应在黑名单中"""
        paths_lower = [p.lower() for p in delete_safety.SYSTEM_CRITICAL_PATHS]
        assert "/usr" in paths_lower
        assert "/etc" in paths_lower
        assert "/bin" in paths_lower
        assert "/boot" in paths_lower

    def test_all_paths_are_absolute(self):
        """所有黑名单路径应为绝对路径"""
        for p in delete_safety.SYSTEM_CRITICAL_PATHS:
            assert p.startswith("/") or p.startswith("C:") or p.startswith("c:")


# ============================================================
# 7. 集成测试：完整删除流程
# ============================================================

class TestIntegration:
    """集成测试：端到端删除流程"""

    @patch("send2trash.send2trash")
    def test_cli_workflow_force(self, mock_send2trash, temp_file, temp_subdir):
        """CLI 模式下 --force 直接删除"""
        paths = [temp_file, temp_subdir]
        assert temp_file.exists()
        assert temp_subdir.exists()

        for p in paths:
            if delete_safety.confirm_delete_cli([p], force=True):
                delete_safety.safe_delete(p)

        assert mock_send2trash.call_count >= 1

    @patch("send2trash.send2trash")
    def test_gui_workflow_no_qt(self, mock_send2trash, temp_file):
        """无 GUI 环境下 workflow 应回退正常"""
        with patch.dict(sys.modules, {"PySide6": None, "PySide6.QtWidgets": None}):
            assert temp_file.exists()
            result = delete_safety.safe_delete_gui(temp_file)
            assert result is True
            mock_send2trash.assert_called_once()

    def test_project_root_boundary(self, temp_dir, project_root):
        """项目目录边界测试"""
        # 在项目目录内的文件
        inside = temp_dir / "inside.txt"
        inside.write_text("inside")
        assert delete_safety.is_safe_path(inside, project_root) is True

        # 在项目目录外的文件
        outside = Path(tempfile.gettempdir()) / "outside_test.txt"
        outside.write_text("outside")
        try:
            assert delete_safety.is_safe_path(outside, project_root) is False
        finally:
            outside.unlink(missing_ok=True)