# -*- coding: utf-8 -*-
"""
utils — 通用工具包。

从单文件 utils.py 迁移而来（Phase 2.6）。
保持所有 from utils import XXX 导入兼容。
"""

import re
import os
import json
import logging
from datetime import datetime
from typing import Any, Dict, Optional, List
from PySide6.QtWidgets import QMessageBox, QWidget

logger = logging.getLogger(__name__)

# ====================== 通用工具 ======================

def generate_id(prefix: str = "id") -> str:
    """生成唯一ID"""
    timestamp = int(datetime.now().timestamp() * 1000)
    return f"{prefix}_{timestamp}"

def format_date(date_str: str) -> str:
    """格式化日期"""
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
        return dt.strftime("%Y年%m月%d日")
    except ValueError as e:
        logger.warning(f"日期格式化失败: {date_str} - {e}")
        return date_str

def ensure_dir(path: str) -> None:
    """确保目录存在"""
    os.makedirs(path, exist_ok=True)

def format_number(num: float, decimals: int = 2) -> str:
    """格式化数字"""
    return f"{num:.{decimals}f}"

def format_currency(amount: float) -> str:
    """格式化金额"""
    return f"¥ {amount:,.2f}"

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
    except (ValueError, TypeError, AttributeError) as e:
        logger.warning(f"浮点数解析失败: {value} - {e}")
        return default

def parse_int(value: str, default: int = 0) -> int:
    """安全解析整数"""
    try:
        return int(value.strip())
    except (ValueError, TypeError) as e:
        logger.warning(f"整数解析失败: {value} - {e}")
        return default

def remove_invalid_chars(filename: str) -> str:
    """移除文件名中的非法字符"""
    invalid_chars = r'[\\/:*?"<>|]'
    return re.sub(invalid_chars, "_", filename)

def get_relative_path(base_path: str, target_path: str) -> str:
    """获取相对路径"""
    return os.path.relpath(target_path, base_path)

def convert_to_absolute_path(relative_path: str) -> str:
    """转换为绝对路径"""
    return os.path.abspath(relative_path)

def merge_dicts(*dicts: dict) -> dict:
    """合并多个字典"""
    result = {}
    for d in dicts:
        result.update(d)
    return result

def deep_merge_dicts(dict1: dict, dict2: dict) -> dict:
    """深度合并字典"""
    result = dict1.copy()
    for key, value in dict2.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge_dicts(result[key], value)
        else:
            result[key] = value
    return result

def get_nested_value(data: dict, path: str, default: Any = None) -> Any:
    """获取嵌套字典值"""
    keys = path.split(".")
    result = data
    for key in keys:
        if isinstance(result, dict) and key in result:
            result = result[key]
        else:
            return default
    return result

# ====================== 校验工具 ======================

def is_id_card_valid(id_card: str) -> bool:
    """校验身份证号格式（支持空值不校验）"""
    if not id_card:
        return True
    if len(id_card) != 18:
        return False
    pattern = r'^[1-9]\d{5}(19|20)\d{2}((0[1-9])|(1[0-2]))(([0-2][1-9])|10|20|30|31)\d{3}[0-9Xx]$'
    return re.match(pattern, id_card) is not None

def is_bank_card_valid(bank_card: str) -> bool:
    """校验银行卡号格式（支持公司账户和个人账户）"""
    if not bank_card:
        return True
    if not bank_card.isdigit():
        return False
    return 6 <= len(bank_card) <= 30

# ====================== 消息弹窗 ======================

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

# ====================== JSON 操作 ======================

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

# ====================== Excel 样式（向后兼容） ======================

def get_excel_styles() -> Dict[str, Any]:
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    thin = Side(style='thin')
    return {
        'header_font': Font(bold=True, size=11, color="FFFFFF"),
        'header_fill': PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid"),
        'header_fill_light': PatternFill(start_color="5B9BD5", end_color="5B9BD5", fill_type="solid"),
        'title_font': Font(name="微软雅黑", bold=True, size=16, color="FFFFFF"),
        'bold_font': Font(name="微软雅黑", bold=True, size=10),
        'normal_font': Font(name="微软雅黑", size=10),
        'thin_border': Border(left=thin, right=thin, top=thin, bottom=thin),
        'center_align': Alignment(horizontal='center', vertical='center', wrap_text=True),
        'left_align': Alignment(horizontal='left', vertical='center', wrap_text=True),
        'right_align': Alignment(horizontal='right', vertical='center', wrap_text=True),
    }

def apply_header_style(ws: Any, headers: List[str], row: int = 1, styles: Optional[Dict[str, Any]] = None) -> None:
    if styles is None:
        styles = get_excel_styles()
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=row, column=col, value=h)
        cell.font = styles['header_font']
        cell.fill = styles['header_fill']
        cell.alignment = styles['center_align']
        cell.border = styles['thin_border']

def apply_data_row(ws: Any, row: int, data: List[Any], styles: Optional[Dict[str, Any]] = None) -> None:
    if styles is None:
        styles = get_excel_styles()
    for col, val in enumerate(data, 1):
        cell = ws.cell(row=row, column=col, value=val)
        cell.border = styles['thin_border']
        cell.alignment = styles['left_align']

def set_col_widths(ws: Any, widths: List[float]) -> None:
    from openpyxl.utils import get_column_letter
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

# ==================== 组件预设相关函数 ====================

def build_panel_presets():
    """构建组件预设列表 — 从 DeviceSpecLoader 读取真实参数"""
    from services.device_service import DeviceSpecLoader
    loader = DeviceSpecLoader()
    presets = []
    for m in loader.get_modules():
        presets.append({
            "manufacturer": m.brand,
            "model": m.code,
            "power": m.power,
            "length": m.length,
            "width": m.width,
            "voc": m.voc,
            "isc": m.isc,
            "vmp": m.vmp,
            "imp": m.imp,
        })
    return presets


def format_panel_display(panel):
    """格式化组件显示文本"""
    try:
        return f"{panel['manufacturer']} {panel['model']} ({panel['power']}W)"
    except (KeyError, TypeError) as e:
        logger.warning(f"组件显示格式化失败: {panel} - {e}")
        return str(panel)
