"""项目级公共 Excel 样式与辅助函数。

统一所有 Tab 的 openpyxl 样式，消除 cost_tab.py / engineering_payment.py /
intermediary_payment.py / misc_payment.py / data_io.py 中重复的样式定义。
"""

from __future__ import annotations

from typing import List, Optional

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False


# ── 边线 ────────────────────────────────────────────────────────────────

THIN_SIDE = Side(style="thin", color="000000")
THIN_SIDE_GRAY = Side(style="thin", color="dee2e6")
BORDER_THIN = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)
BORDER_THIN_GRAY = Border(left=THIN_SIDE_GRAY, right=THIN_SIDE_GRAY,
                          top=THIN_SIDE_GRAY, bottom=THIN_SIDE_GRAY)


# ── 字体 ────────────────────────────────────────────────────────────────

FONT_DEFAULT_NAME = "微软雅黑"

FONT_TITLE = Font(name=FONT_DEFAULT_NAME, bold=True, size=16, color="FFFFFF")
FONT_SECTION = Font(name=FONT_DEFAULT_NAME, bold=True, size=14)
FONT_SUBTITLE = Font(name=FONT_DEFAULT_NAME, bold=True, size=13)
FONT_BOLD_11 = Font(name=FONT_DEFAULT_NAME, bold=True, size=11)
FONT_BOLD = Font(name=FONT_DEFAULT_NAME, bold=True, size=10)
FONT_NORMAL = Font(name=FONT_DEFAULT_NAME, size=10)

# 成本相关专用
FONT_TOTAL = Font(name=FONT_DEFAULT_NAME, bold=True, size=11, color="006100")
FONT_CAT = Font(name=FONT_DEFAULT_NAME, bold=True, size=11)


# ── 填充色 ──────────────────────────────────────────────────────────────

def make_fill(color: str) -> PatternFill:
    return PatternFill("solid", fgColor=color)


FILL_HEADER_BLUE = make_fill("4472C4")     # 深蓝表头
FILL_HEADER_LIGHT = make_fill("BDD7EE")    # 浅蓝表头
FILL_HEADER_PURPLE = make_fill("E9D5FF")   # 浅紫表头
FILL_HEADER_SOFT = make_fill("DDEBF7")     # 柔和蓝表头
FILL_HEADER_GREEN = make_fill("D9E2F3")    # 淡蓝灰表头
FILL_TOTAL_GREEN = make_fill("E2EFDA")     # 浅绿合计
FILL_TITLE_BLUE = make_fill("2F75B6")     # 深蓝标题
FILL_TITLE_PURPLE = make_fill("7C3AED")   # 紫色标题
FILL_TITLE_SKY = make_fill("58A6FF")       # 天蓝标题


# ── 对齐方式 ────────────────────────────────────────────────────────────

ALIGN_CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
ALIGN_LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)
ALIGN_RIGHT = Alignment(horizontal="right", vertical="center", wrap_text=False)


# ── 辅助函数 ────────────────────────────────────────────────────────────

def set_cell(ws, row, col, value, font=None, fill=None, alignment=None,
             border=None, number_format=None):
    """设置单元格并应用可选样式。"""
    c = ws.cell(row=row, column=col, value=value)
    if font:
        c.font = font
    if fill:
        c.fill = fill
    if alignment:
        c.alignment = alignment
    if border:
        c.border = border
    if number_format:
        c.number_format = number_format
    return c


def write_headers(ws, row, headers, fill=FILL_HEADER_BLUE, font=FONT_BOLD,
                  alignment=ALIGN_CENTER, border=BORDER_THIN):
    """写入表头行。"""
    for col, h in enumerate(headers, 1):
        set_cell(ws, row, col, h, font=font, fill=fill, alignment=alignment, border=border)


def write_data_row(ws, row, values, font=FONT_NORMAL, alignment=ALIGN_CENTER,
                   border=BORDER_THIN, number_formats: Optional[List[Optional[str]]] = None):
    """写入数据行。"""
    nf = number_formats or [None] * len(values)
    for col, val in enumerate(values, 1):
        set_cell(ws, row, col, val, font=font, alignment=alignment,
                 border=border, number_format=nf[col - 1] if col <= len(nf) else None)


def merge_title(ws, row, col, end_col, value, font=FONT_TITLE, fill=None,
                alignment=ALIGN_CENTER):
    """合并单元格作为标题。"""
    ws.merge_cells(start_row=row, start_column=col, end_row=row, end_column=end_col)
    c = ws.cell(row=row, column=col, value=value)
    if font:
        c.font = font
    if fill:
        c.fill = fill
    if alignment:
        c.alignment = alignment
    return c


def set_col_widths(ws, widths: dict):
    """批量设置列宽，widths 为 {列字母: 宽度} dict。"""
    for letter, w in widths.items():
        ws.column_dimensions[letter].width = w
