"""
库存数据导入/导出 — Excel 和备份数据库的读写逻辑

纯函数模块，不依赖 Qt UI。
"""
import logging
import sqlite3
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)


def export_stock_to_excel(rows: list, path: str) -> bool:
    """将库存数据导出为 Excel"""
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "库存清单"

        thin = Side(style="thin")
        border = Border(left=thin, right=thin, top=thin, bottom=thin)
        header_fill = PatternFill("solid", fgColor="4472C4")
        header_font = Font(bold=True, color="FFFFFF", size=11)

        headers = ["物料编码", "物料名称", "规格", "单位", "库存", "预警", "单价", "分类"]
        for col, h in enumerate(headers, 1):
            c = ws.cell(row=1, column=col, value=h)
            c.font = header_font; c.fill = header_fill
            c.alignment = Alignment(horizontal="center"); c.border = border

        for i, r in enumerate(rows, 2):
            vals = [
                r["code"], r["name"], r.get("spec", ""), r.get("unit", ""),
                r["stock"], r.get("warning", 0), r.get("unit_price", 0), r.get("category", ""),
            ]
            for col, val in enumerate(vals, 1):
                c = ws.cell(row=i, column=col, value=val)
                c.border = border
                c.alignment = Alignment(horizontal="center")

        wb.save(path)
        return True
    except Exception as e:
        logger.error("导出库存Excel失败: %s", e)
        return False


def export_history_to_excel(rows: list, path: str) -> bool:
    """将历史记录导出为 Excel"""
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "进出记录"

        thin = Side(style="thin")
        border = Border(left=thin, right=thin, top=thin, bottom=thin)
        header_fill = PatternFill("solid", fgColor="4472C4")
        header_font = Font(bold=True, color="FFFFFF", size=11)

        headers = ["日期", "物料编码", "类型", "数量", "单价", "操作人", "项目", "备注"]
        for col, h in enumerate(headers, 1):
            c = ws.cell(row=1, column=col, value=h)
            c.font = header_font; c.fill = header_fill
            c.alignment = Alignment(horizontal="center"); c.border = border

        for i, r in enumerate(rows, 2):
            vals = [
                r["time"], r["code"], r["type"], r["qty"],
                r.get("unit_price", 0), r["operator"], r["project_id"], r["remark"],
            ]
            for col, val in enumerate(vals, 1):
                c = ws.cell(row=i, column=col, value=val)
                c.border = border
                c.alignment = Alignment(horizontal="center")

        wb.save(path)
        return True
    except Exception as e:
        logger.error("导出历史Excel失败: %s", e)
        return False


def import_materials_from_excel(path: str) -> tuple[list, list]:
    """从 Excel 导入物料清单

    Returns
    -------
    (success_list, error_list)
    """
    import openpyxl
    wb = openpyxl.load_workbook(path)
    ws = wb.active

    success, errors = [], []
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row[0]:
            continue
        try:
            item = {
                "code": str(row[0] or "").strip(),
                "name": str(row[1] or "").strip(),
                "spec": str(row[2] or "").strip(),
                "unit": str(row[3] or "").strip(),
                "stock": float(row[4] or 0),
                "warning": float(row[5] or 0),
                "unit_price": float(row[6] or 0),
                "category": str(row[7] or "").strip(),
            }
            if item["code"] and item["name"]:
                success.append(item)
            else:
                errors.append(f"第{row[0]}行: 编码或名称为空")
        except (ValueError, IndexError) as e:
            errors.append(f"第{row[0] if row[0] else '?'}行: {e}")

    return success, errors


def import_materials_from_backup_db(backup_path: str) -> tuple[list, list]:
    """从备份数据库导入物料清单"""
    success, errors = [], []
    try:
        old_conn = sqlite3.connect(backup_path)
        old_conn.row_factory = sqlite3.Row
        rows = old_conn.execute("SELECT * FROM materials").fetchall()
        old_conn.close()

        for r in rows:
            success.append({
                "code": r["code"],
                "name": r["name"],
                "spec": r.get("spec", "") or "",
                "unit": r.get("unit", "") or "",
                "stock": float(r["stock"] or 0),
                "warning": float(r.get("warning", 0) or 0),
                "unit_price": float(r.get("unit_price", 0) or 0),
                "category": r.get("category", "") or "",
                "supplier": r.get("supplier", "") or "",
            })
    except Exception as e:
        errors.append(str(e))

    return success, errors
