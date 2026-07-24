"""付款模块的 Excel 导出公共样式与辅助函数。

消除 engineering_payment.py / intermediary_payment.py / misc_payment.py
中重复的 openpyxl 样式定义。
"""

from __future__ import annotations

from typing import List, Dict, Any, Optional, Tuple, Union
from dataclasses import dataclass, field

try:
    import openpyxl
    from openpyxl.utils import get_column_letter
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

# 样式统一收口到 utils.excel_style（单一来源）：本模块不再重复定义样式常量。
from utils.excel_style import (
    BORDER_THIN as BORDER_ALL,
    FONT_TITLE, FONT_BOLD, FONT_NORMAL,
    ALIGN_CENTER, ALIGN_LEFT, ALIGN_RIGHT,
    make_fill, make_align,
)


def make_header_fill(color: str = "BDD7EE") -> "PatternFill":
    """表头填充（委托 excel_style.make_fill，保持默认色兼容）。"""
    return make_fill(color)


def make_title_fill(color: str = "2F75B6") -> "PatternFill":
    """标题填充（委托 excel_style.make_fill，保持默认色兼容）。"""
    return make_fill(color)


# ── write_payment_sheet 深模块（F5 提取） ───────────────────────────────
# 把三个付款导出的 openpyxl 样板（标题/表头/数据/合计/签字区/列宽）收口到
# 一个数据驱动的渲染器。调用方只构造 PaymentSheetSpec（纯数据），不再手写
# 任何 ws.cell(...).font = ... 样板。contract：输入 spec，产出样式化 worksheet。

@dataclass
class InfoLabel:
    """信息行上的「标签(右对齐加粗) + 值(左对齐)」单元格组。"""
    text: str
    col: int
    value: Any = ""
    value_col: Optional[int] = None
    label_merge_to: Optional[int] = None
    value_merge_to: Optional[int] = None
    bold_value: bool = False


@dataclass
class InfoFree:
    """信息行上的独立值单元格（无标签），如「总价：xxx」。"""
    value: Any
    col: int
    merge_to: Optional[int] = None
    bold: bool = False


@dataclass
class InfoRowSpec:
    row: int
    fields: List[Union[InfoLabel, InfoFree]]
    spacer_row: Optional[int] = None
    spacer_height: int = 8


@dataclass
class TotalSpec:
    values: List[Tuple[int, Any, Optional[str]]]
    label: str = "合计"
    label_col: int = 1
    label_merge_to: Optional[int] = None
    fill_cols: List[int] = field(default_factory=list)
    gap: int = 0  # 数据结束后空几行再画合计


@dataclass
class SigCell:
    text: str
    merge_from: int
    merge_to: int
    align_h: str = "left"
    align_v: str = "center"
    bold: bool = True
    border: bool = False


@dataclass
class SignatureSpec:
    blocks: List[Tuple[int, List[SigCell]]]      # (绝对行号, 该行单元格)
    row_heights: Dict[int, int] = field(default_factory=dict)


@dataclass
class PaymentSheetSpec:
    sheet_name: str
    title_text: str
    headers: List[str]
    rows: List[List[Any]]
    title_fill: str
    header_fill: str
    title_cols: int
    title_height: int = 40
    header_row: int = 5
    header_height: Optional[int] = 28
    info: Optional[InfoRowSpec] = None
    data_number_formats: Dict[int, str] = field(default_factory=dict)
    total: Optional[TotalSpec] = None
    signature: Optional[SignatureSpec] = None
    col_widths: Union[List[float], Dict[str, float]] = field(default_factory=list)


def _set_cell(ws, row, col, value, *, font=FONT_NORMAL, align=ALIGN_CENTER,
              border=None, fill=None, number_format=None):
    c = ws.cell(row=row, column=col, value=value)
    c.font = font
    c.alignment = align
    if border is not None:
        c.border = border
    if fill is not None:
        c.fill = fill
    if number_format is not None:
        c.number_format = number_format
    return c


def _make_align(h: str = "center", v: str = "center"):
    return make_align(h, v)


def _render_title(ws, text, ncols, title_fill, height):
    tf = make_title_fill(title_fill)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    c = ws.cell(row=1, column=1, value=text)
    c.font = FONT_TITLE
    c.fill = tf
    c.alignment = ALIGN_CENTER
    ws.row_dimensions[1].height = height


def _render_info(ws, info: InfoRowSpec):
    for f in info.fields:
        if isinstance(f, InfoLabel):
            _set_cell(ws, info.row, f.col, f.text, font=FONT_BOLD, align=ALIGN_RIGHT)
            if f.label_merge_to:
                ws.merge_cells(start_row=info.row, start_column=f.col,
                               end_row=info.row, end_column=f.label_merge_to)
            vc = f.value_col if f.value_col is not None else f.col + 1
            _set_cell(ws, info.row, vc, f.value,
                      font=FONT_BOLD if f.bold_value else FONT_NORMAL, align=ALIGN_LEFT,
                      border=BORDER_ALL if f.bold_value else None)
            if f.value_merge_to:
                ws.merge_cells(start_row=info.row, start_column=vc,
                               end_row=info.row, end_column=f.value_merge_to)
        else:
            _set_cell(ws, info.row, f.col, f.value,
                      font=FONT_BOLD if f.bold else FONT_NORMAL, align=ALIGN_LEFT)
            if f.merge_to:
                ws.merge_cells(start_row=info.row, start_column=f.col,
                               end_row=info.row, end_column=f.merge_to)
    if info.spacer_row is not None:
        ws.row_dimensions[info.spacer_row].height = info.spacer_height


def _render_header(ws, row, headers, header_fill, height):
    hf = make_header_fill(header_fill)
    for col, h in enumerate(headers, start=1):
        _set_cell(ws, row, col, h, font=FONT_BOLD, align=ALIGN_CENTER,
                  fill=hf, border=BORDER_ALL)
    if height is not None:
        ws.row_dimensions[row].height = height


def _render_data(ws, start_row, rows, number_formats):
    for i, row in enumerate(rows):
        r = start_row + i
        for ci, val in enumerate(row, start=1):
            _set_cell(ws, r, ci, val, font=FONT_NORMAL, align=ALIGN_CENTER,
                      border=BORDER_ALL, number_format=number_formats.get(ci))


def _render_total(ws, total, header_fill, total_row):
    hf = make_header_fill(header_fill)
    _set_cell(ws, total_row, total.label_col, total.label,
              font=FONT_BOLD, align=ALIGN_CENTER, fill=hf, border=BORDER_ALL)
    if total.label_merge_to:
        ws.merge_cells(start_row=total_row, start_column=total.label_col,
                       end_row=total_row, end_column=total.label_merge_to)
    for col in total.fill_cols:
        if col == total.label_col:
            continue
        _set_cell(ws, total_row, col, "", fill=hf, border=BORDER_ALL)
    for col, val, fmt in total.values:
        _set_cell(ws, total_row, col, val, font=FONT_BOLD, align=ALIGN_CENTER,
                  border=BORDER_ALL, number_format=fmt)


def _render_signature(ws, sig: SignatureSpec):
    for row, cells in sig.blocks:
        if row in sig.row_heights:
            ws.row_dimensions[row].height = sig.row_heights[row]
        for cell in cells:
            _set_cell(ws, row, cell.merge_from, cell.text,
                      font=FONT_BOLD if cell.bold else FONT_NORMAL,
                      align=_make_align(cell.align_h, cell.align_v),
                      border=BORDER_ALL if cell.border else None)
            ws.merge_cells(start_row=row, start_column=cell.merge_from,
                           end_row=row, end_column=cell.merge_to)


def _apply_col_widths(ws, col_widths):
    if isinstance(col_widths, dict):
        for letter, w in col_widths.items():
            ws.column_dimensions[letter].width = w
    else:
        for i, w in enumerate(col_widths, start=1):
            ws.column_dimensions[get_column_letter(i)].width = w


def write_payment_sheet(ws, spec: PaymentSheetSpec):
    """按 PaymentSheetSpec 渲染一张付款明细表到给定 worksheet。"""
    ws.title = spec.sheet_name
    _render_title(ws, spec.title_text, spec.title_cols, spec.title_fill, spec.title_height)
    if spec.info is not None:
        _render_info(ws, spec.info)
    _render_header(ws, spec.header_row, spec.headers, spec.header_fill, spec.header_height)
    data_start = spec.header_row + 1
    _render_data(ws, data_start, spec.rows, spec.data_number_formats)
    if spec.total is not None:
        total_row = data_start + len(spec.rows) + spec.total.gap
        _render_total(ws, spec.total, spec.header_fill, total_row)
    if spec.signature is not None:
        _render_signature(ws, spec.signature)
    _apply_col_widths(ws, spec.col_widths)


