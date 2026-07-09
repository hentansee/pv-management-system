"""付款模块的 Excel 导出公共样式与辅助函数。

消除 engineering_payment.py / intermediary_payment.py / misc_payment.py
中重复的 openpyxl 样式定义。
"""

from __future__ import annotations

from typing import List, Dict, Any, Optional

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False


# ── 公共样式常量 ──────────────────────────────────────────────────────

THIN_SIDE = Side(style="thin", color="000000")
BORDER_ALL = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)

FONT_TITLE = Font(name="微软雅黑", bold=True, size=16, color="FFFFFF")
FONT_BOLD = Font(name="微软雅黑", bold=True, size=10)
FONT_NORMAL = Font(name="微软雅黑", size=10)

ALIGN_CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
ALIGN_LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)
ALIGN_RIGHT = Alignment(horizontal="right", vertical="center", wrap_text=True)


def make_header_fill(color: str = "BDD7EE") -> PatternFill:
    return PatternFill("solid", start_color=color)


def make_title_fill(color: str = "2F75B6") -> PatternFill:
    return PatternFill("solid", start_color=color)


def apply_header_row(ws, row: int, headers: List[str], fill_color: str = "BDD7EE"):
    """应用表头行样式。"""
    fill = make_header_fill(fill_color)
    for col, h in enumerate(headers, 1):
        c = ws.cell(row=row, column=col, value=h)
        c.font = FONT_BOLD
        c.fill = fill
        c.alignment = ALIGN_CENTER
        c.border = BORDER_ALL


def apply_cell(ws, row: int, col: int, value, number_format: Optional[str] = None):
    """应用数据单元格样式。"""
    c = ws.cell(row=row, column=col, value=value)
    c.font = FONT_NORMAL
    c.alignment = ALIGN_CENTER
    c.border = BORDER_ALL
    if number_format:
        c.number_format = number_format
    return c


def apply_merge_cell(ws, row: int, col: int, end_col: int, value,
                     font=None, fill=None, alignment=None):
    """合并单元格并应用样式。"""
    ws.merge_cells(start_row=row, start_column=col,
                   end_row=row, end_column=end_col)
    c = ws.cell(row=row, column=col, value=value)
    if font:
        c.font = font
    if fill:
        c.fill = fill
    if alignment:
        c.alignment = alignment
    return c
