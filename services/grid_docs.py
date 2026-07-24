"""
并网报批文档套打引擎 — 从「光伏管理系统」(tkinter) 移植并适配本系统。

生成三类并网报批模板文档（纯逻辑，不依赖 QWidget）：
  1. 设备清单.xlsx        — 逆变器 + 光伏板设备明细
  2. 电网登记表.xlsx      — 项目备案登记表（含户主/容量/并网信息）
  3. 调试交接.docx        — 主要设备技术参数一览表

设计说明（架构决策，区别于源项目）：
  - 源项目 template_engine 拆成 8 个文件（common/device_list/grid_register/
    commissioning/external/marker_matcher/docx_helpers/__init__），其中 external/
    marker_matcher 是「外部模板降级方案」，依赖缺失的 .docx/.xlsx 模板文件。
    本系统主推「代码生成优先」策略，且无可复用模板文件，故只移植代码生成路径
    + 可扩展钩子，不移植外部模板降级（避免脆弱的文件依赖）。
  - 设备参数统一走 services.equipment_catalog（单一数据源），不再直接读源
    pv_config 的中文键 dict。
  - 样式系统（品牌色/字体/边框/页面设置）从源 common.py 忠実移植，剥离对源
    项目 constants/models 的依赖。
"""

import os
from datetime import datetime
from typing import Dict, List, Optional

from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn, nsdecls
from docx.oxml import parse_xml

from services.equipment_catalog import get_inverter_presets, get_panel_presets
from utils.excel_style import (
    ALIGN_CENTER, ALIGN_LEFT, ALIGN_RIGHT,
    FONT_TITLE_BLUE, FONT_DEFAULT_NAME,
    Color,
    FONT_HEADER, FONT_CELL, FONT_CELL_BOLD, FONT_SMALL, FONT_LINK,
    DOCX_FONT, DOCX_TITLE_SIZE, DOCX_HEADER_SIZE, DOCX_CELL_SIZE, DOCX_SMALL_SIZE,
    FILL_HEADER, FILL_TITLE, FILL_ZEBRA, FILL_WHITE,
    SIDE_THICK, SIDE_THIN, SIDE_NONE,
    BORDER_OUTER, BORDER_INNER, BORDER_ALL,
)


# ═══════════════════════════════════════════
# 品牌色板 / 样式收口到 utils.excel_style（单一来源，禁止此处重复定义）
FONT_NAME = FONT_DEFAULT_NAME          # 兼容本地遗留引用
FONT_TITLE = FONT_TITLE_BLUE          # 并网报批蓝标题（区别于 excel_style 白标题 FONT_TITLE）


# ═══════════════════════════════════════════
# 公用辅助函数（xlsx）
# ═══════════════════════════════════════════

def cln(v) -> str:
    """清洗值：去除首尾空白和换行符"""
    return str(v).strip() if v else ""


def set_cell(ws, row, col, value, font=None, alignment=None, border=None, fill=None):
    cell = ws.cell(row=row, column=col, value=value)
    if font:
        cell.font = font
    if alignment:
        cell.alignment = alignment
    if border:
        cell.border = border
    if fill:
        cell.fill = fill


def write_header_row(ws, row, headers, start_col=1):
    for i, h in enumerate(headers):
        c = ws.cell(row=row, column=start_col + i, value=h)
        c.font = FONT_HEADER
        c.fill = FILL_HEADER
        c.alignment = ALIGN_CENTER


def apply_professional_border(ws, min_row, max_row, min_col, max_col):
    """给区域加专业边框：外粗内细"""
    for r in range(min_row, max_row + 1):
        for c in range(min_col, max_col + 1):
            cell = ws.cell(row=r, column=c)
            is_edge = (r == min_row or r == max_row or c == min_col or c == max_col)
            cell.border = BORDER_OUTER if is_edge else BORDER_INNER




def setup_xlsx_page(ws, title_text: str, freeze_row: int = 2,
                    fit_to_page: bool = True, agent_name: str = ""):
    """设置 xlsx 工作表页面：页眉、页脚、冻结窗格、打印设置"""
    agent = agent_name or ""
    now = datetime.now().strftime("%Y-%m-%d")

    ws.page_setup.oddHeader = (
        f"&L&9{agent}"
        f"&C&9{title_text}"
        f"&R&9{now}"
    )
    ws.page_setup.oddFooter = "&C&9第 &P 页 / 共 &N 页"

    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.orientation = 'portrait'
    if fit_to_page:
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
    ws.page_setup.topMargin = 1.5
    ws.page_setup.bottomMargin = 1.5
    ws.page_setup.leftMargin = 1.0
    ws.page_setup.rightMargin = 1.0

    if freeze_row > 1:
        ws.freeze_panes = f"A{freeze_row + 1}"

    max_col = ws.max_column or 1
    max_row = ws.max_row or 1
    ws.print_area = f"A1:{get_column_letter(max_col)}{max_row}"


def write_xlsx_title(ws, row, text, merge_end_col: int):
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=merge_end_col)
    c = ws.cell(row=row, column=1, value=text)
    c.font = FONT_TITLE
    c.fill = FILL_TITLE
    c.alignment = ALIGN_CENTER


# ═══════════════════════════════════════════
# docx 页面 / 表格样式（从源 common.py 移植）
# ═══════════════════════════════════════════

def setup_docx_section(section, title_text: str, agent_name: str = ""):
    """设置 docx 节：页眉、页脚、边距、纸张"""
    agent = agent_name or ""
    now = datetime.now().strftime("%Y-%m-%d")

    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)

    header = section.header
    header.is_linked_to_previous = False
    hp = header.paragraphs[0]
    hp.text = ""
    run = hp.add_run(f"{agent}    |    {title_text}")
    run.font.name = DOCX_FONT
    run.font.size = DOCX_SMALL_SIZE
    run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
    hp.alignment = WD_ALIGN_PARAGRAPH.CENTER

    footer = section.footer
    footer.is_linked_to_previous = False
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fld_char_begin = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>')
    instr_text = parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> PAGE </w:instrText>')
    fld_char_end = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>')
    run_page = fp.add_run()
    run_page.font.name = DOCX_FONT
    run_page.font.size = DOCX_SMALL_SIZE
    run_page.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
    run_page._r.append(fld_char_begin)
    run_page._r.append(instr_text)
    run_page._r.append(fld_char_end)
    run_of = fp.add_run(" / ")
    run_of.font.name = DOCX_FONT
    run_of.font.size = DOCX_SMALL_SIZE
    run_of.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
    run_total = fp.add_run()
    run_total.font.name = DOCX_FONT
    run_total.font.size = DOCX_SMALL_SIZE
    run_total.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
    fld_begin2 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>')
    instr_text2 = parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> NUMPAGES </w:instrText>')
    fld_end2 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>')
    run_total._r.append(fld_begin2)
    run_total._r.append(instr_text2)
    run_total._r.append(fld_end2)


def set_docx_table_style(table):
    """设置 docx 表格专业样式：深蓝表头 + 边框"""
    from docx.oxml import OxmlElement
    table.style = None
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement('w:tblBorders')
    for edge, style_val in [
        ('top', 'single'), ('bottom', 'single'),
        ('left', 'single'), ('right', 'single'),
        ('insideH', 'single'), ('insideV', 'single'),
    ]:
        elem = OxmlElement(f'w:{edge}')
        elem.set(qn('w:val'), style_val)
        elem.set(qn('w:sz'), '12' if edge in ('top', 'bottom', 'left', 'right') else '4')
        elem.set(qn('w:color'), Color.BORDER_DARK if edge in ('top', 'bottom', 'left', 'right') else Color.BORDER_LIGHT)
        borders.append(elem)
    tbl_pr.append(borders)
    return table


def set_docx_cell(cell, text, bold=False, font_size=9, alignment=None, color=None):
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(1)
    run = p.add_run(cln(text))
    run.font.name = DOCX_FONT
    run._element.rPr.rFonts.set(qn('w:eastAsia'), DOCX_FONT)
    run.font.size = Pt(font_size)
    run.font.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*[int(color[i:i+2], 16) for i in (0, 2, 4)])
    if alignment is not None:
        p.alignment = alignment


def set_docx_header_cell(cell, text):
    set_docx_cell(cell, text, bold=True, font_size=9,
                  alignment=WD_ALIGN_PARAGRAPH.CENTER, color="FFFFFF")
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{Color.PRIMARY}" w:val="clear"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def add_docx_table_row(table, cells, bold=False, font_size=9, alignment=None):
    row = table.add_row()
    for i, val in enumerate(cells):
        if i < len(row.cells):
            set_docx_cell(row.cells[i], str(val), bold=bold,
                          font_size=font_size, alignment=alignment)
    return row


# ═══════════════════════════════════════════
# 设备参数查询 — 统一走 equipment_catalog（单一数据源）
# ═══════════════════════════════════════════

_inverter_index: Optional[Dict[str, dict]] = None
_panel_index: Optional[Dict[str, dict]] = None


def _build_spec_index(presets, key_of) -> Dict[str, dict]:
    """构建设备参数索引：key_of(p) 归一化后作为查询键"""
    idx: Dict[str, dict] = {}
    for p in presets:
        key = cln(key_of(p)).lower()
        if key:
            idx[key] = p
    return idx


def _lookup_spec(index: Dict[str, dict], model: str) -> dict:
    """在索引中按型号/代码查询（兼容大小写与前后空格）"""
    return index.get(cln(model).lower(), {})


def _lookup_inverter(model: str) -> dict:
    """按型号/代码查逆变器参数"""
    global _inverter_index
    if _inverter_index is None:
        _inverter_index = _build_spec_index(
            get_inverter_presets(), lambda p: p.get("model") or p.get("code") or ""
        )
    return _lookup_spec(_inverter_index, model)


def _lookup_panel(model: str) -> dict:
    """按型号/代码查光伏板参数"""
    global _panel_index
    if _panel_index is None:
        _panel_index = _build_spec_index(
            get_panel_presets(), lambda p: p.get("model") or p.get("code") or ""
        )
    return _lookup_spec(_panel_index, model)


def reset_spec_cache():
    """重置设备参数查询缓存（测试用）"""
    global _inverter_index, _panel_index
    _inverter_index = None
    _panel_index = None


# ═══════════════════════════════════════════
# 生成器 1：设备清单.xlsx
# ═══════════════════════════════════════════

def create_device_list(info: dict) -> Workbook:
    """生成专业设备清单.xlsx"""
    wb = Workbook()
    ws = wb.active
    ws.title = "设备清单"

    ws.column_dimensions['A'].width = 14
    ws.column_dimensions['B'].width = 12
    ws.column_dimensions['C'].width = 24
    ws.column_dimensions['D'].width = 14
    ws.column_dimensions['E'].width = 10
    ws.column_dimensions['F'].width = 16
    ws.column_dimensions['G'].width = 16

    ws.row_dimensions[1].height = 30
    ws.row_dimensions[2].height = 22
    ws.row_dimensions[3].height = 22
    ws.row_dimensions[4].height = 22

    write_xlsx_title(ws, 1, "光伏项目设备清单", 7)
    write_header_row(ws, 2, ["户名", "设备类型", "设备型号", "功率（W）", "数量", "合计功率（W）", "电压（V）"])

    proj_name = cln(info.get("project_name"))
    inv_model = cln(info.get("inverter_model"))
    inv_power = cln(info.get("inverter_power"))
    panel_model = cln(info.get("panel_model"))
    panel_power = cln(info.get("panel_power"))
    panel_count = cln(info.get("panel_count"))

    panel_total = ""
    if panel_power and panel_count:
        try:
            pwr = float(str(panel_power).replace("W", "").strip())
            cnt = float(panel_count)
            panel_total = f"{int(pwr * cnt)}W"
        except (ValueError, AttributeError):
            panel_total = ""

    inv = _lookup_inverter(info.get("inverter_model", ""))
    # 目标 spec 用额定功率(kW)；逆变器输出电压常用 380V/400V
    inv_voltage = "380V/400V"
    pnl = _lookup_panel(info.get("panel_model", ""))
    pnl_voc = cln(pnl.get("voc")) if pnl else ""

    # 逆变器行
    ws.merge_cells('A3:A4')
    ws.cell(row=3, column=1, value=proj_name).font = FONT_CELL_BOLD
    ws.cell(row=3, column=1).alignment = ALIGN_CENTER
    ws.cell(row=3, column=2, value="逆变器").font = FONT_CELL
    ws.cell(row=3, column=2).alignment = ALIGN_CENTER
    ws.cell(row=3, column=2).fill = FILL_ZEBRA
    ws.cell(row=3, column=3, value=inv_model).font = FONT_CELL
    ws.cell(row=3, column=3).alignment = ALIGN_CENTER
    ws.cell(row=3, column=4, value=inv_power).font = FONT_CELL
    ws.cell(row=3, column=4).alignment = ALIGN_CENTER
    ws.cell(row=3, column=5, value=1).font = FONT_CELL
    ws.cell(row=3, column=5).alignment = ALIGN_CENTER
    ws.cell(row=3, column=6, value=inv_power).font = FONT_CELL
    ws.cell(row=3, column=6).alignment = ALIGN_CENTER
    ws.cell(row=3, column=7, value=inv_voltage).font = FONT_CELL
    ws.cell(row=3, column=7).alignment = ALIGN_CENTER

    # 光伏板行
    ws.cell(row=4, column=2, value="光伏板").font = FONT_CELL
    ws.cell(row=4, column=2).alignment = ALIGN_CENTER
    ws.cell(row=4, column=3, value=panel_model).font = FONT_CELL
    ws.cell(row=4, column=3).alignment = ALIGN_CENTER
    ws.cell(row=4, column=4, value=panel_power).font = FONT_CELL
    ws.cell(row=4, column=4).alignment = ALIGN_CENTER
    ws.cell(row=4, column=5, value=panel_count).font = FONT_CELL
    ws.cell(row=4, column=5).alignment = ALIGN_CENTER
    ws.cell(row=4, column=6, value=panel_total).font = FONT_CELL
    ws.cell(row=4, column=6).alignment = ALIGN_CENTER
    ws.cell(row=4, column=7, value=pnl_voc).font = FONT_CELL
    ws.cell(row=4, column=7).alignment = ALIGN_CENTER

    apply_professional_border(ws, 1, 4, 1, 7)
    setup_xlsx_page(ws, "设备清单", freeze_row=2, agent_name=info.get("agent_name", ""))

    return wb


# ═══════════════════════════════════════════
# 生成器 2：电网登记表.xlsx
# ═══════════════════════════════════════════

def create_grid_register(info: dict) -> Workbook:
    """生成专业电网登记表.xlsx"""
    wb = Workbook()
    ws = wb.active
    ws.title = "电网登记表"

    col_widths = {
        'A': 5, 'B': 22, 'C': 22, 'D': 22, 'E': 10, 'F': 15, 'G': 14,
        'H': 12, 'I': 12, 'J': 14, 'K': 14, 'L': 12, 'M': 18, 'N': 20,
        'O': 18, 'P': 18,
    }
    for col, w in col_widths.items():
        ws.column_dimensions[col].width = w

    write_xlsx_title(ws, 1, "项城市分布式光伏发电项目备案登记表", 16)
    ws.row_dimensions[1].height = 35

    agent = info.get("agent_name", "")
    ws.merge_cells('A2:P2')
    c2 = ws.cell(row=2, column=1, value=f"填表单位盖章：{agent}")
    c2.font = FONT_CELL_BOLD
    c2.alignment = ALIGN_LEFT

    headers = ["序号", "项目名称", "项目业主身份证号码", "项目所在地",
               "联系人", "联系电话", "项目容量（千瓦）", "并网电压等级（千伏）",
               "总投资（万元）", "设计年发电量（千千瓦时）", "预计年发电量（千千瓦时）",
               "自发自用比例（%）", "电户号", "银行卡号", "项目代码", "预受理编号"]
    for i, h in enumerate(headers, 1):
        col_letter = chr(64 + i) if i <= 16 else ""
        if col_letter:
            ws.merge_cells(f'{col_letter}3:{col_letter}4')
        c = ws.cell(row=3, column=i, value=h)
        c.font = FONT_HEADER
        c.fill = FILL_HEADER
        c.alignment = ALIGN_CENTER

    capacity = cln(info.get("capacity_kw"))
    try:
        investment = float(capacity) * 0.35 if capacity else ""
    except ValueError:
        investment = info.get("investment", "")

    data = [
        1,
        cln(info.get("project_name")),
        cln(info.get("id_card")),
        cln(info.get("address")),
        cln(info.get("contact_person")),
        cln(info.get("contact_phone")),
        capacity,
        0.38,
        investment,
        capacity,
        capacity,
        "全额上网",
        cln(info.get("meter_no")),
        cln(info.get("bank_card")),
        cln(info.get("project_code")),
        cln(info.get("generation_meter_no")),
    ]
    for i, v in enumerate(data, 1):
        c = ws.cell(row=5, column=i, value=v)
        c.font = FONT_CELL
        c.alignment = ALIGN_CENTER

    ws.row_dimensions[5].height = 22

    for r in range(6, 16):
        for c in range(1, 17):
            cell = ws.cell(row=r, column=c)
            cell.font = FONT_CELL
            cell.alignment = ALIGN_CENTER

    ws.merge_cells('B16:P16')
    c16 = ws.cell(row=16, column=2,
                  value="业务办理人：（填写办理人及联系方式）            "
                        "（填表单位）交通银行股份有限公司，联行号：301588000208")
    c16.font = FONT_SMALL
    c16.alignment = ALIGN_LEFT
    ws.row_dimensions[16].height = 30

    apply_professional_border(ws, 3, 16, 1, 16)

    ws.page_setup.orientation = 'landscape'
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    setup_xlsx_page(ws, "电网登记表", freeze_row=4, agent_name=info.get("agent_name", ""))
    ws.freeze_panes = "A5"

    return wb


# ═══════════════════════════════════════════
# 生成器 3：调试交接.docx — 主要设备技术参数一览表
# ═══════════════════════════════════════════

def _set_col_widths(table, widths_cm: List[float]):
    for row in table.rows:
        for i, w in enumerate(widths_cm):
            if i < len(row.cells):
                row.cells[i].width = Cm(w)


def _merge_col_vertical(table, start_row, end_row, col_idx):
    cell = table.rows[start_row].cells[col_idx]
    for r in range(start_row + 1, end_row + 1):
        cell.merge(table.rows[r].cells[col_idx])
    body = cell._tc
    paras = body.findall(qn('w:p'))
    for p in paras[1:]:
        body.remove(p)
    return cell


def create_commissioning(info: dict):
    """生成主要设备技术参数一览表.docx

    参数项适配本系统设备库字段（额定功率/最大直流电压/MPPT/效率/开路电压等），
    缺失值显示「—」。
    """
    import docx
    doc = docx.Document()

    setup_docx_section(doc.sections[0], "主要设备技术参数一览表",
                       agent_name=info.get("agent_name", ""))

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("主要设备技术参数一览表")
    run.font.name = DOCX_FONT
    run._element.rPr.rFonts.set(qn('w:eastAsia'), DOCX_FONT)
    run.font.size = Pt(16)
    run.font.bold = True
    run.font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)
    title.paragraph_format.space_after = Pt(12)

    inv = _lookup_inverter(info.get("inverter_model", "")) or {}
    pnl = _lookup_panel(info.get("panel_model", "")) or {}

    groups = [
        (
            "1", "并网逆变器",
            [
                ("额定功率(kW)", inv.get("rated_power", "—")),
                ("最大直流电压(V)", inv.get("max_dc_voltage", "—")),
                ("MPPT 路数", inv.get("mppt_count", "—")),
                ("最大效率(%)", inv.get("efficiency", "—")),
            ]
        ),
        (
            "2", "光伏板",
            [
                ("开路电压(V)", pnl.get("voc", "—")),
                ("短路电流(A)", pnl.get("isc", "—")),
                ("最大功率点电压(V)", pnl.get("vmp", "—")),
                ("最大功率点电流(A)", pnl.get("imp", "—")),
                ("最大功率(W)", pnl.get("power", "—")),
            ]
        ),
        (
            "3", "交流配电箱",
            [
                ("额定电压", info.get("ac_voltage", "380V/400V")),
                ("额定电流", info.get("ac_current", "63A")),
                ("额定频率", "50Hz"),
            ]
        ),
        (
            "4", "光伏电缆",
            [
                ("工作温度", "-40~+120℃"),
                ("最大电压(V)", "DC 1800V / AC 1000V"),
                ("型号", "PV1-F 1×4mm²"),
            ]
        ),
    ]

    table = doc.add_table(rows=1, cols=5)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_docx_table_style(table)
    _set_col_widths(table, [1.2, 3.0, 5.0, 5.0, 2.0])

    for i, h in enumerate(["序号", "设备名称", "技术参数", "技术参数值", "备注"]):
        set_docx_header_cell(table.rows[0].cells[i], h)

    for seq, dev_name, params in groups:
        start_row = len(table.rows)
        for idx, (key, value) in enumerate(params):
            s = seq if idx == 0 else ""
            d = dev_name if idx == 0 else ""
            add_docx_table_row(table, [s, d, key, value, ""], font_size=9)
        end_row = len(table.rows) - 1
        if start_row <= end_row:
            _merge_col_vertical(table, start_row, end_row, 0)
            _merge_col_vertical(table, start_row, end_row, 1)

    return doc


# ═══════════════════════════════════════════
# 项目 → info 映射 & 批量生成
# ═══════════════════════════════════════════

TEMPLATES: Dict[str, dict] = {
    "设备清单": {
        "file": "设备清单.xlsx",
        "type": "xlsx",
        "label": "设备清单",
        "description": "逆变器+光伏板设备明细表",
        "generator": create_device_list,
    },
    "电网登记表": {
        "file": "电网登记表.xlsx",
        "type": "xlsx",
        "label": "电网登记表",
        "description": "项目备案登记表（含户主/银行信息）",
        "generator": create_grid_register,
    },
    "调试交接": {
        "file": "调试交接.docx",
        "type": "docx",
        "label": "调试交接",
        "description": "设备参数+施工报告+调试报告",
        "generator": create_commissioning,
    },
}


def build_project_doc_info(project) -> dict:
    """从本系统 Project 模型抽取并网文档所需的 info 字段"""
    d = project.device
    cust = project.customer
    bank = project.bank

    inv_model = d.inv_model
    if not inv_model and d.inv_list:
        inv_model = d.inv_list[0].model
    inv = _lookup_inverter(inv_model)
    panel = _lookup_panel(d.pv_model)

    inv_power = ""
    if inv.get("rated_power"):
        try:
            inv_power = f"{int(float(inv['rated_power']) * 1000)}"
        except (ValueError, TypeError):
            inv_power = str(inv.get("rated_power"))

    return {
        "project_name": project.name,
        "inverter_model": inv_model or "",
        "inverter_power": inv_power,
        "panel_model": d.pv_model or "",
        "panel_power": str(panel.get("power", "")) if panel.get("power") else "",
        "panel_count": d.pv_num,
        "capacity_kw": project.kw,
        "id_card": cust.id_card,
        "address": project.station_addr,
        "contact_person": cust.name,
        "contact_phone": cust.id_number or "",
        "meter_no": "",            # 本系统暂未采集电户号
        "bank_card": bank.bank_card,
        "project_code": project.station_code or "",
        "generation_meter_no": "",  # 本系统暂未采集预受理编号
        "agent_name": project.proj_company or "",
        "ac_voltage": "380V/400V",
        "ac_current": "63A",
    }


def generate_grid_docs(project, output_dir: str,
                        templates: Optional[List[str]] = None) -> Dict[str, str]:
    """批量生成并网报批文档

    Args:
        project: 本系统 Project 实例
        output_dir: 输出目录
        templates: 要生成的模板名列表，None=全部

    Returns:
        {模板名: 输出文件路径 或 错误信息}
    """
    info = build_project_doc_info(project)
    os.makedirs(output_dir, exist_ok=True)
    date_str = datetime.now().strftime("%Y%m%d")
    results: Dict[str, str] = {}

    if templates is None:
        templates = list(TEMPLATES.keys())

    for tmpl_name in templates:
        tmpl = TEMPLATES.get(tmpl_name)
        if not tmpl:
            continue
        ext = ".xlsx" if tmpl["type"] == "xlsx" else ".docx"
        dst_name = f"{project.name}_{tmpl['label']}_{date_str}{ext}"
        dst_path = os.path.join(output_dir, dst_name)

        generator = tmpl["generator"]
        try:
            if tmpl["type"] == "xlsx":
                wb = generator(info)
                wb.save(dst_path)
                wb.close()
            else:
                doc = generator(info)
                doc.save(dst_path)
            results[tmpl_name] = dst_path
        except Exception as e:
            results[tmpl_name] = f"[失败] {e}"

    return results
