"""测试 utils/excel_style.py 公共 Excel 样式模块。

Phase 2.6: 新增的公共样式模块，统一所有 Tab 的 openpyxl 样式。
"""

from __future__ import annotations

import pytest


def test_has_openpyxl_check():
    """常量 HAS_OPENPYXL 正确反映 openpyxl 是否可用。"""
    from utils.excel_style import HAS_OPENPYXL
    assert HAS_OPENPYXL is True


def test_styles_are_valid():
    """所有样式常量可正常导入且类型正确。"""
    from openpyxl.styles import Font, PatternFill, Alignment, Border
    from utils.excel_style import (
        BORDER_THIN, BORDER_THIN_GRAY,
        FONT_TITLE, FONT_BOLD, FONT_NORMAL,
        ALIGN_CENTER, ALIGN_LEFT, ALIGN_RIGHT,
        FILL_HEADER_BLUE, FILL_TOTAL_GREEN,
    )

    assert isinstance(BORDER_THIN, Border)
    assert isinstance(BORDER_THIN_GRAY, Border)
    assert isinstance(FONT_TITLE, Font)
    assert isinstance(FONT_BOLD, Font)
    assert isinstance(FONT_NORMAL, Font)
    assert isinstance(ALIGN_CENTER, Alignment)
    assert isinstance(ALIGN_LEFT, Alignment)
    assert isinstance(ALIGN_RIGHT, Alignment)
    assert isinstance(FILL_HEADER_BLUE, PatternFill)
    assert isinstance(FILL_TOTAL_GREEN, PatternFill)


def test_font_title_bold():
    """标题字体为粗体。"""
    from utils.excel_style import FONT_TITLE
    assert FONT_TITLE.bold is True
    assert FONT_TITLE.size >= 14


def test_make_fill():
    """make_fill 工厂函数返回正确的 PatternFill。"""
    from openpyxl.styles import PatternFill
    from utils.excel_style import make_fill

    fill = make_fill("FF0000")
    assert isinstance(fill, PatternFill)
    assert fill.fgColor.rgb == "00FF0000" or "FF0000" in str(fill.fgColor.rgb)


def test_set_cell():
    """set_cell 创建单元格并应用样式。"""
    import openpyxl
    from utils.excel_style import set_cell, FONT_BOLD, ALIGN_CENTER

    wb = openpyxl.Workbook()
    ws = wb.active

    c = set_cell(ws, 1, 1, "测试", font=FONT_BOLD, alignment=ALIGN_CENTER)
    assert c.value == "测试"
    assert c.font.bold is True
    assert c.alignment.horizontal == "center"

    # 带 number_format
    c2 = set_cell(ws, 1, 2, 1234.5, number_format='#,##0.00')
    assert c2.value == 1234.5
    assert c2.number_format == '#,##0.00'

    # 最小参数
    c3 = set_cell(ws, 1, 3, "bare")
    assert c3.value == "bare"


def test_write_headers():
    """write_headers 写入表头行。"""
    import openpyxl
    from utils.excel_style import write_headers

    wb = openpyxl.Workbook()
    ws = wb.active

    headers = ["序号", "名称", "金额"]
    write_headers(ws, 1, headers)

    assert ws.cell(row=1, column=1).value == "序号"
    assert ws.cell(row=1, column=2).value == "名称"
    assert ws.cell(row=1, column=3).value == "金额"
    # 样式应用
    assert ws.cell(row=1, column=1).font.bold is True
    assert ws.cell(row=1, column=1).border is not None


def test_write_data_row():
    """write_data_row 写入数据行并可选应用数字格式。"""
    import openpyxl
    from utils.excel_style import write_data_row, BORDER_THIN

    wb = openpyxl.Workbook()
    ws = wb.active

    vals = ["物料A", 10.5, 100.0]
    write_data_row(ws, 2, vals, border=BORDER_THIN,
                   number_formats=[None, '#,##0.00', '#,##0.00'])

    assert ws.cell(row=2, column=1).value == "物料A"
    assert ws.cell(row=2, column=2).value == 10.5
    assert ws.cell(row=2, column=2).number_format == '#,##0.00'


def test_merge_title():
    """merge_title 合并单元格并写入标题。"""
    import openpyxl
    from utils.excel_style import merge_title, FONT_SECTION

    wb = openpyxl.Workbook()
    ws = wb.active

    merge_title(ws, 1, 1, 4, "测试标题", font=FONT_SECTION)
    assert ws.cell(row=1, column=1).value == "测试标题"
    assert ws["A1"].font.bold is True
    assert ws.merged_cells.ranges is not None


def test_set_col_widths():
    """set_col_widths 批量设置列宽。"""
    import openpyxl
    from utils.excel_style import set_col_widths

    wb = openpyxl.Workbook()
    ws = wb.active

    set_col_widths(ws, {'A': 20, 'B': 15, 'C': 10})
    assert ws.column_dimensions['A'].width == 20
    assert ws.column_dimensions['B'].width == 15
    assert ws.column_dimensions['C'].width == 10
