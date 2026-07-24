"""F2 Excel 样式统一收口回归测试。

验证：
- payment_excel_helper 的样式常量来自 utils.excel_style（单一来源，无重复定义）
- cost_tab 强调标题色（1a237e）由 excel_style.FONT_TITLE_ACCENT 提供
- data_io 两导出函数生成有效 xlsx 且套用统一表头样式（FILL_HEADER_BLUE）
"""

import pytest
from openpyxl import load_workbook


def test_payment_helper_uses_excel_style_source():
    """payment_excel_helper 的样式常量应来自 excel_style 单一来源。"""
    from utils import excel_style
    from tabs.payment.payment_excel_helper import (
        BORDER_ALL, FONT_TITLE, FONT_BOLD, FONT_NORMAL,
        ALIGN_CENTER, ALIGN_LEFT, ALIGN_RIGHT,
        make_header_fill, make_title_fill,
    )
    # 收口后应为同一对象，而非重复定义
    assert BORDER_ALL is excel_style.BORDER_THIN
    assert FONT_TITLE is excel_style.FONT_TITLE
    assert FONT_BOLD is excel_style.FONT_BOLD
    assert FONT_NORMAL is excel_style.FONT_NORMAL
    assert ALIGN_CENTER is excel_style.ALIGN_CENTER
    # make_* 委托 excel_style.make_fill（等价路径）
    assert make_header_fill("4472C4").fgColor.rgb == excel_style.make_fill("4472C4").fgColor.rgb
    assert make_title_fill("2F75B6").fgColor.rgb == excel_style.make_fill("2F75B6").fgColor.rgb


def test_cost_tab_title_accent_color():
    """cost_tab 的强调标题色 1a237e 由 excel_style 单一来源提供。"""
    from utils.excel_style import FONT_TITLE_ACCENT
    assert str(FONT_TITLE_ACCENT.color.rgb).endswith("1a237e")


def test_data_io_export_stock(tmp_path):
    from tabs.inventory_tab.data_io import export_stock_to_excel
    rows = [{
        "code": "M001", "name": "组件", "spec": "550W", "unit": "块",
        "stock": 100, "warning": 10, "unit_price": 1.2, "category": "组件",
    }]
    p = tmp_path / "stock.xlsx"
    assert export_stock_to_excel(rows, str(p)) is True
    wb = load_workbook(str(p))
    ws = wb.active
    assert ws.cell(row=1, column=1).value == "物料编码"
    # 表头套用统一样式 FILL_HEADER_BLUE（4472C4）
    assert str(ws.cell(row=1, column=1).fill.fgColor.rgb).endswith("4472C4")


def test_data_io_export_history(tmp_path):
    from tabs.inventory_tab.data_io import export_history_to_excel
    rows = [{
        "time": "2026-01-01", "code": "M001", "type": "out", "qty": 5,
        "unit_price": 1.2, "operator": "张三", "project_id": "P1", "remark": "",
    }]
    p = tmp_path / "hist.xlsx"
    assert export_history_to_excel(rows, str(p)) is True
    wb = load_workbook(str(p))
    ws = wb.active
    assert ws.cell(row=1, column=1).value == "日期"
    assert str(ws.cell(row=1, column=1).fill.fgColor.rgb).endswith("4472C4")
