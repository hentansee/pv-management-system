"""
导出服务 — 纯业务逻辑，不依赖 QWidget

导出类型与签名：
  export_full_report(project, path) -> (bool, str)
  export_pdf_report(project, path) -> (bool, str)
  export_zip_archive(project, project_dir, path) -> (bool, str)
  export_profit_report(project, path) -> (bool, str)
  export_projects_excel(projects, path) -> (bool, str)
  export_statistics_report(projects, path) -> (bool, str)

所有方法返回 (success: bool, message: str) 元组。
"""
import logging
import os
import json
import zipfile
from typing import List, Tuple

logger = logging.getLogger(__name__)


def _ensure_library(imports: List[Tuple[str, str, str]]) -> Tuple[bool, dict]:
    """通用库可用性检查

    Args:
        imports: [(name, module_path, items), ...]
                 e.g. [("docx", "docx", "Document"),
                       ("Pt", "docx.shared", "Pt")]

    Returns:
        (True, {name: resolved_import, ...}) or (False, {})
    """
    try:
        result = {}
        for name, module_path, item in imports:
            if item:
                mod = __import__(module_path, fromlist=[item])
                result[name] = getattr(mod, item)
            else:
                result[name] = __import__(module_path)
        return True, result
    except ImportError:
        return False, {}


def _ensure_dirs(path: str) -> bool:
    """确保文件父目录存在"""
    parent = os.path.dirname(path)
    if parent and not os.path.exists(parent):
        try:
            os.makedirs(parent, exist_ok=True)
        except OSError:
            return False
    return True


def _format_status(p) -> str:
    """统一项目三态状态文字（已完成 / 进行中 / 未开始）。

    消除 export_projects_excel 与 export_statistics_report 中
    重复的三态判断逻辑，作为单一来源。
    """
    info = getattr(p, 'progress_info', None)
    if info and info.is_completed:
        return "已完成"
    if info and info.is_progress:
        return "进行中"
    return "未开始"


# ──────────────────────────────────────────────────────────────────


def export_full_report(project, path: str) -> Tuple[bool, str]:
    """导出 Word 完整报告"""
    ok, lib = _ensure_library([
        ("Document", "docx", "Document"),
        ("Pt", "docx.shared", "Pt"),
        ("Inches", "docx.shared", "Inches"),
        ("RGBColor", "docx.shared", "RGBColor"),
    ])
    if not ok:
        return False, "请安装 python-docx：pip install python-docx"
    Document = lib["Document"]

    _ensure_dirs(path)
    try:
        doc = Document()
        doc.add_heading(f"光伏项目报告：{project.name}", 0)
        doc.add_heading("一、基本信息", 1)
        doc.add_paragraph(f"项目名称：{project.name}")
        doc.add_paragraph(f"项目类型：{project.type}")
        doc.add_paragraph(f"并网模式：{project.mode}")
        doc.add_paragraph(f"装机容量：{project.kw} kW")
        if project.station_addr:
            doc.add_paragraph(f"项目地址：{project.station_addr}")
        if project.tankan and project.tankan.survey_type:
            doc.add_heading("二、踏勘信息", 1)
            doc.add_paragraph(f"踏勘类型：{project.tankan.survey_type}")
        device = getattr(project, 'device', None)
        if device:
            doc.add_heading("三、设备配置", 1)
            if hasattr(device, 'zhiliu_kw') and device.zhiliu_kw:
                doc.add_paragraph(f"直流侧容量：{device.zhiliu_kw} kW")
            if hasattr(device, 'pv_model') and device.pv_model:
                doc.add_paragraph(f"光伏组件型号：{device.pv_model}")
        profit = getattr(project, 'profit_data', None)
        if profit:
            doc.add_heading("四、收益测算", 1)
            doc.add_paragraph(f"日照小时数：{profit.get('sun_hours', '')}")
            doc.add_paragraph(f"总投资：{profit.get('invest', '')} 万元")
        doc.save(path)
        logger.info(f"完整报告已导出: {path}")
        return True, "完整报告导出成功"
    except Exception as e:
        logger.error(f"Word 报告生成失败: {e}", exc_info=True)
        return False, f"Word 报告生成失败：{str(e)}"


def export_pdf_report(project, path: str) -> Tuple[bool, str]:
    """导出 PDF 报告"""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.units import mm
        from reportlab.pdfgen import canvas as pdf_canvas
        from font_utils import get_font, register_fonts
    except ImportError:
        return False, "请安装 reportlab：pip install reportlab"

    _ensure_dirs(path)
    try:
        register_fonts()
        c = pdf_canvas.Canvas(path, pagesize=A4)
        pw, ph = A4
        font_cn = get_font()
        c.setFont(font_cn, 20)
        c.drawString(50 * mm, ph - 40 * mm, f"光伏项目报告：{project.name}")
        c.setFont(font_cn, 12)
        y = ph - 60 * mm
        for line in [
            f"项目类型：{project.type}",
            f"并网模式：{project.mode}",
            f"装机容量：{project.kw} kW",
            f"项目地址：{project.station_addr or '未填写'}",
        ]:
            c.drawString(50 * mm, y, line)
            y -= 8 * mm
        c.showPage()
        c.save()
        logger.info(f"PDF 报告已导出: {path}")
        return True, "PDF 报告导出成功"
    except Exception as e:
        logger.error(f"PDF 报告生成失败: {e}", exc_info=True)
        return False, f"PDF 报告生成失败：{str(e)}"


def export_zip_archive(project, project_dir: str, path: str) -> Tuple[bool, str]:
    """导出 ZIP 归档包（项目文件 + JSON 数据）"""
    _ensure_dirs(path)
    try:
        with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as zf:
            if os.path.exists(project_dir):
                for root, _, files in os.walk(project_dir):
                    for fn in files:
                        fp = os.path.join(root, fn)
                        arcname = os.path.relpath(fp, os.path.dirname(project_dir))
                        zf.write(fp, arcname)
            zf.writestr(f"{project.name}_data.json",
                        json.dumps(project.to_dict(), ensure_ascii=False, indent=2))
        logger.info(f"归档包已导出: {path}")
        return True, "归档包导出成功"
    except Exception as e:
        logger.error(f"归档失败: {e}", exc_info=True)
        return False, f"归档失败：{str(e)}"


def export_profit_report(project, path: str) -> Tuple[bool, str]:
    """导出收益测算报告 (Word)"""
    ok, lib = _ensure_library([
        ("Document", "docx", "Document"),
    ])
    if not ok:
        return False, "请安装 python-docx：pip install python-docx"
    Document = lib["Document"]

    _ensure_dirs(path)
    try:
        profit_data = getattr(project, 'profit_data', None)
        doc = Document()
        doc.add_heading(f"收益测算报告：{project.name}", 0)
        doc.add_paragraph(f"装机容量：{project.kw} kW")
        if profit_data:
            doc.add_heading("测算参数", 1)
            doc.add_paragraph(f"日照小时数：{profit_data.get('sun_hours', '')}")
            doc.add_paragraph(f"总投资：{profit_data.get('invest', '')} 万元")
        doc.save(path)
        logger.info(f"收益报告已导出: {path}")
        return True, "收益报告导出成功"
    except Exception as e:
        logger.error(f"收益报告生成失败: {e}", exc_info=True)
        return False, f"收益报告生成失败：{str(e)}"


def export_projects_excel(projects: List, path: str) -> Tuple[bool, str]:
    """导出项目汇总 Excel"""
    ok, lib = _ensure_library([
        ("openpyxl", "openpyxl", None),
    ])
    if not ok:
        return False, "请安装 openpyxl：pip install openpyxl"
    import openpyxl
    from utils.excel_style import (
        write_headers, write_data_row, set_col_widths,
        FONT_HEADER_WHITE, ALIGN_CENTER, BORDER_THIN,
    )

    _ensure_dirs(path)
    try:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "项目汇总"
        headers = ["项目名称", "类型", "模式", "装机容量(kW)", "踏勘类型", "状态"]
        write_headers(ws, 1, headers, font=FONT_HEADER_WHITE)
        for i, p in enumerate(projects, 2):
            row_data = [
                p.name, p.type, p.mode, p.kw,
                p.tankan.survey_type if p.tankan else "",
                _format_status(p),
            ]
            write_data_row(ws, i, row_data, alignment=ALIGN_CENTER, border=BORDER_THIN)
        set_col_widths(ws, {'A': 20, 'B': 12, 'C': 14, 'D': 14, 'E': 12, 'F': 10})
        wb.save(path)
        logger.info(f"项目汇总已导出: {path}")
        return True, "项目汇总导出成功"
    except Exception as e:
        logger.error(f"项目汇总导出失败: {e}", exc_info=True)
        return False, f"项目汇总导出失败：{str(e)}"


def export_statistics_report(projects: List, path: str) -> Tuple[bool, str]:
    """导出统计分析报表"""
    ok, lib = _ensure_library([
        ("openpyxl", "openpyxl", None),
    ])
    if not ok:
        return False, "请安装 openpyxl：pip install openpyxl"
    import openpyxl

    _ensure_dirs(path)
    try:
        from utils.excel_style import (
            write_headers, write_data_row, set_col_widths,
            FONT_HEADER_WHITE, ALIGN_LEFT,
        )

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "统计分析"

        headers = ["项目名称", "类型", "模式", "装机容量(kW)", "状态",
                   "踏勘类型", "设备品牌", "设备型号"]
        write_headers(ws, 1, headers, font=FONT_HEADER_WHITE)

        for i, p in enumerate(projects, 2):
            dev = getattr(p, 'device', None) or None
            row_data = [
                p.name, p.type, p.mode, p.kw,
                _format_status(p),
                p.tankan.survey_type if p.tankan and hasattr(p.tankan, 'survey_type') else "",
                dev.pv_brand if dev and hasattr(dev, 'pv_brand') else "",
                dev.pv_model if dev and hasattr(dev, 'pv_model') else "",
            ]
            write_data_row(ws, i, row_data, alignment=ALIGN_LEFT)

        set_col_widths(ws, {'A': 20, 'B': 10, 'C': 12, 'D': 12,
                            'E': 10, 'F': 12, 'G': 12, 'H': 20})
        wb.save(path)
        logger.info(f"统计分析报表已导出: {path}")
        return True, "统计分析报表导出成功"
    except Exception as e:
        logger.error(f"统计分析报表导出失败: {e}", exc_info=True)
        return False, f"统计分析报表导出失败：{str(e)}"


# ===== 调度器 =====

def export_grid_docs(project, output_dir: str) -> Tuple[bool, str]:
    """批量生成并网报批文档（设备清单/电网登记表/调试交接）到指定目录

    Args:
        project: 本系统 Project 实例
        output_dir: 输出目录

    Returns:
        (success, message)
    """
    ok, lib = _ensure_library([
        ("openpyxl", "openpyxl", None),
        ("docx", "docx", None),
    ])
    if not ok:
        return False, "请安装 openpyxl 和 python-docx：pip install openpyxl python-docx"

    _ensure_dirs(output_dir)
    try:
        from services.grid_docs import generate_grid_docs
        results = generate_grid_docs(project, output_dir)
        failed = [k for k, v in results.items()
                  if isinstance(v, str) and v.startswith("[失败]")]
        if failed:
            detail = "; ".join(f"{k}: {v}" for k, v in results.items()
                                if isinstance(v, str) and v.startswith("[失败]"))
            logger.error(f"并网文档部分生成失败: {detail}")
            return False, f"部分文档生成失败：{detail}"
        names = "、".join(results.keys())
        logger.info(f"并网文档已生成: {names} -> {output_dir}")
        return True, f"并网报批文档已生成：{names}\n保存目录：{output_dir}"
    except Exception as e:
        logger.error(f"并网文档生成失败: {e}", exc_info=True)
        return False, f"并网文档生成失败：{str(e)}"


EXPORT_HANDLERS = {
    'full_report':     export_full_report,
    'pdf_report':      export_pdf_report,
    'zip_archive':     export_zip_archive,
    'profit_report':   export_profit_report,
    'projects_excel':  export_projects_excel,
    'statistics_report': export_statistics_report,
    'grid_docs':      export_grid_docs,
}
# ===== 概览导出（HTML + PNG + 腾讯文档） =====


def _build_overview_data(projects):
    """从 Project 列表构建 projects_data dict"""
    from services.overview_export import build_overview_data as _bod
    return _bod(projects)


def export_overview_html(projects, path: str) -> Tuple[bool, str]:
    """导出全局项目概览 HTML"""
    from services.overview_export import generate_overview_html
    _ensure_dirs(path)
    try:
        data = _build_overview_data(projects)
        generate_overview_html(data, path)
        logger.info(f"概览 HTML 已导出: {path}")
        return True, f"概览 HTML 已保存：\n{path}"
    except Exception as e:
        logger.error(f"概览 HTML 导出失败: {e}", exc_info=True)
        return False, f"概览 HTML 导出失败：{str(e)}"


def export_overview_png(projects, path: str) -> Tuple[bool, str]:
    """导出全局项目概览 PNG 长图"""
    from services.overview_export import generate_overview_png
    _ensure_dirs(path)
    try:
        data = _build_overview_data(projects)
        generate_overview_png(data, path)
        logger.info(f"概览 PNG 已导出: {path}")
        return True, f"概览 PNG 已保存：\n{path}"
    except RuntimeError as e:
        return False, str(e)
    except Exception as e:
        logger.error(f"概览 PNG 导出失败: {e}", exc_info=True)
        return False, f"概览 PNG 导出失败：{str(e)}"
