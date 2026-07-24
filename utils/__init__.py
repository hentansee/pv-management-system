"""
utils — 通用工具包。

从单文件 utils.py 迁移而来（Phase 2.6）。
保持所有 from utils import XXX 导入兼容。

子模块：
  dialogs.py   — UI 消息弹窗（show_error_message 等）
  validators.py — 数据校验（is_id_card_valid 等）
  excel_style.py — openpyxl 导出样式体系
"""

import re
import os
import json
import logging
from datetime import datetime
from typing import Any, Dict, Optional, List

logger = logging.getLogger(__name__)

# ====================== 通用工具 ======================

def generate_id(prefix: str = "id") -> str:
    """生成唯一ID"""
    timestamp = int(datetime.now().timestamp() * 1000)
    return f"{prefix}_{timestamp}"

def ensure_dir(path: str) -> None:
    """确保目录存在"""
    os.makedirs(path, exist_ok=True)

def format_number(num: float, decimals: int = 2) -> str:
    """格式化数字"""
    return f"{num:.{decimals}f}"

def get_file_size(filepath: str) -> str:
    """获取文件大小"""
    if os.path.exists(filepath):
        size = os.path.getsize(filepath)
        if size < 1024:
            return f"{size} B"
        elif size < 1024 * 1024:
            return f"{size / 1024:.2f} KB"
        else:
            return f"{size / (1024 * 1024):.2f} MB"
    return "0 B"

def is_valid_file(filepath: str) -> bool:
    """检查文件是否有效"""
    return os.path.exists(filepath) and os.path.isfile(filepath)

def safe_get(d: dict, key: str, default: Any = None) -> Any:
    """安全获取字典值"""
    return d.get(key, default)

def clamp(value: float, min_val: float, max_val: float) -> float:
    """限制值在范围内"""
    return max(min_val, min(value, max_val))

def parse_float(value: str, default: float = 0.0) -> float:
    """安全解析浮点数"""
    try:
        if value is None:
            return default
        return float(value.strip())
    except (ValueError, TypeError, AttributeError):
        logger.warning(f"浮点数解析失败: {value}")
        return default

def parse_int(value: str, default: int = 0) -> int:
    """安全解析整数"""
    try:
        return int(value.strip())
    except (ValueError, TypeError):
        logger.warning(f"整数解析失败: {value}")
        return default

def remove_invalid_chars(filename: str, max_len: int = 200) -> str:
    """移除文件名/目录名中的非法与危险字符。

    覆盖 Windows 路径非法字符（`` \\ / : * ? " < > | ``）以及外壳元字符
    （单引号 `` ' ``、反引号 `` ` ``、`` $ ``、`` % ``），防止这些字符进入命令行
    （如 PowerShell 删除回退路径）造成命令注入（RCE，见审查 C1/S1）。
    同时做长度截断，避免超长目录名。
    """
    # 逐字符 literal 替换，避免正则字符类对反斜杠的转义歧义（确保 \\ 也被剔除）
    invalid_chars = "\\/:*?\"<>|'`$%"
    name = filename or ""
    for ch in invalid_chars:
        name = name.replace(ch, "_")
    # 仅剥首尾空白与英文句点（下划线合法且可能为全替换结果，不可剥）
    name = name.strip().strip(".")
    if len(name) > max_len:
        name = name[:max_len].strip().strip(".")
    return name or "untitled"

def get_relative_path(base_path: str, target_path: str) -> str:
    """获取相对路径"""
    return os.path.relpath(target_path, base_path)

def convert_to_absolute_path(relative_path: str) -> str:
    """转换为绝对路径"""
    return os.path.abspath(relative_path)

# ====================== JSON IO ======================

def save_json_data(filepath: str, data: Any) -> bool:
    """保存数据到 JSON 文件"""
    try:
        ensure_dir(os.path.dirname(filepath))
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        logger.warning(f"保存 JSON 文件失败: {filepath} - {e}")
        return False

def load_json_data(filepath: str) -> Any:
    """从 JSON 文件加载数据"""
    try:
        if os.path.exists(filepath):
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None
    except Exception as e:
        logger.warning(f"加载 JSON 文件失败: {filepath} - {e}")
        return None

# ====================== 反向兼容 re-export ======================
# 以下模块已拆分到子文件，此处保留 re-export 确保旧导入不中断

from utils.dialogs import (
    show_error_message, show_success_message,
    show_warning_message, confirm_action,
)
from utils.validators import (
    is_id_card_valid, is_bank_card_valid,
)

# 注：Excel 样式统一在 utils.excel_style（write_headers/write_data_row/
# set_col_widths(dict) + 样式常量）；组件预设统一在 services.equipment_catalog
# （get_panel_presets/format_panel_display）。此处原有的 [Legacy] 转发壳已删除，
# 调用方请直接使用上述单一数据源。
