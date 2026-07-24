"""
安全修复回归测试（C1+S1）。

- delete_safety.build_recycle_command：路径作为单独命令行参数传入，
  绝不拼接进 PowerShell 脚本字符串，杜绝单引号等字符导致的命令注入（RCE）。
- utils.remove_invalid_chars：剔除单引号/反引号/`` $ ``/`` % `` 等外壳元字符。
"""

import pytest


# ====================== C1: PowerShell 命令注入 ======================

class TestBuildRecycleCommand:
    """构造回收站命令时，路径必须作为独立参数，不得出现在脚本字符串内"""

    def test_path_passed_as_separate_arg(self):
        from delete_safety import build_recycle_command
        evil = "a'; Remove-Item C:\\x; '.txt"
        argv = build_recycle_command(evil)
        assert argv[0] == "powershell"
        # 路径是命令列表的最后一个元素（独立参数），而非脚本内容的一部分
        assert argv[-1] == evil

    def test_path_not_interpolated_into_script(self):
        from delete_safety import build_recycle_command
        evil = "a'; Remove-Item C:\\x; '.txt"
        argv = build_recycle_command(evil)
        ps_script = argv[3]  # -Command 之后的脚本字符串
        assert evil not in ps_script
        # 脚本内仅引用 $args[0]，不内联真实路径
        assert "$args[0]" in ps_script
        assert "'" not in ps_script or "$args[0]" in ps_script


# ====================== S1: remove_invalid_chars ======================

class TestRemoveInvalidChars:
    """文件名/目录名清洗应剔除外壳元字符，防止命令注入"""

    def test_strips_single_quote(self):
        from utils import remove_invalid_chars
        assert "'" not in remove_invalid_chars("a'b")

    def test_strips_shell_metachars(self):
        from utils import remove_invalid_chars
        for ch in ("`", "$", "%"):
            assert ch not in remove_invalid_chars(f"x{ch}y")

    def test_keeps_normal_name(self):
        from utils import remove_invalid_chars
        assert remove_invalid_chars("项目A-光伏") == "项目A-光伏"

    def test_strips_and_limits_length(self):
        from utils import remove_invalid_chars
        name = remove_invalid_chars("  a/b*c  ", max_len=5)
        assert "/" not in name
        assert "*" not in name
        assert len(name) <= 5

    def test_empty_falls_back(self):
        from utils import remove_invalid_chars
        assert remove_invalid_chars("") == "untitled"
        # 全为非法字符 → 替换为下划线并保留（见 test_all_invalid 契约）
        assert remove_invalid_chars("///") == "___"
