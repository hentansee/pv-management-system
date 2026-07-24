"""防回归：launcher.py 必须在启动期（模块顶层）可被加载，不得 NameError。

历史回归：加全局异常兜底时新增了 `logger = logging.getLogger(__name__)`，
却漏了 `import logging`，导致启动时模块顶层即抛 NameError、整个程序无法启动。
普通业务单测从不 import launcher，故用独立子进程真实复现加载路径守护。
"""
import os
import subprocess
import sys


def test_launcher_module_loads_without_name_error():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    result = subprocess.run(
        [sys.executable, "-c", "import launcher"],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, (
        f"launcher 加载失败 (returncode={result.returncode}):\n{result.stderr}"
    )
