"""
资料包完整性 HTML 报告生成器 — 移植自 光伏资料助手.report_generator

纯函数模块，将项目资料包完整性分析结果渲染为可视化 HTML 报告。
零外部依赖（仅用 Python 标准库 html + datetime）。
"""
import os
import html as html_mod
from datetime import datetime

from services.package_checker import PACKAGES, COMPANY_FILES, analyze_package


def generate_report_html(
    project_name: str,
    files: dict,
    company_data: dict | None = None,
    enabled_packages: list[str] | None = None,
) -> str:
    """生成资料包完整性 HTML 报告

    Args:
        project_name: 项目名称
        files: 项目文件 dict {文件名: {"path": ..., "category": ...}}
        company_data: 公司文件路径 dict {文件名: 路径}
        enabled_packages: 已启用的包列表，None=全部

    Returns:
        完整的 HTML 字符串
    """
    if enabled_packages is None:
        enabled_packages = list(PACKAGES.keys())

    company_data = company_data or {}

    # 构建每个包的分析结果
    package_results = []
    total_items = 0
    total_ok = 0
    total_missing_company = 0

    for pkg_name in enabled_packages:
        if pkg_name not in PACKAGES:
            continue
        analysis = analyze_package(pkg_name, files, company_data)
        pkg = PACKAGES[pkg_name]
        pkg_total = len(pkg["items"])
        pkg_ok = pkg_total - len(analysis.get("missing", []))
        pct = round(pkg_ok / pkg_total * 100) if pkg_total > 0 else 0
        missing_company = analysis.get("missing_company", [])
        total_items += pkg_total
        total_ok += pkg_ok
        total_missing_company += len(missing_company)

        # 构建资料项详情
        item_rows = []
        for item_name, belongs in pkg["items"]:
            if pkg_name not in belongs:
                continue
            matched = [f for f, fi in files.items() if fi.get("category") == item_name]
            status = "ok" if matched else "missing"
            file_str = matched[0] if matched else "—"
            item_rows.append((status, item_name, file_str))

        # 公司文件项
        company_rows = []
        if pkg.get("company_needed"):
            for cf in COMPANY_FILES:
                cf_path = company_data.get(cf, "")
                if cf_path and os.path.exists(cf_path):
                    c_status = "ok"
                    c_short = os.path.basename(cf_path)
                elif cf_path:
                    c_status = "bad"
                    c_short = os.path.basename(cf_path)
                else:
                    c_status = "missing"
                    c_short = "未设置"
                company_rows.append((c_status, cf, c_short))

        package_results.append({
            "name": pkg_name,
            "total": pkg_total,
            "ok": pkg_ok,
            "pct": pct,
            "missing_count": len(analysis.get("missing", [])),
            "item_rows": item_rows,
            "company_rows": company_rows,
            "company_needed": pkg.get("company_needed", False),
        })

    overall_pct = round(total_ok / total_items * 100) if total_items > 0 else 0

    # 公司文件统计
    company_stats = []
    company_ok_count = 0
    for cf in COMPANY_FILES:
        cf_path = company_data.get(cf, "")
        if cf_path and os.path.exists(cf_path):
            company_stats.append(("ok", cf, os.path.basename(cf_path)))
            company_ok_count += 1
        elif cf_path:
            company_stats.append(("bad", cf, os.path.basename(cf_path)))
        else:
            company_stats.append(("missing", cf, "未设置"))

    company_total = len(COMPANY_FILES)
    company_pct = round(company_ok_count / company_total * 100) if company_total > 0 else 0
    total_missing = total_items - total_ok + total_missing_company

    # ── 生成 HTML ──
    date_str = datetime.now().strftime("%Y年%m月%d日 %H:%M")
    safe_name = html_mod.escape(project_name)

    def _bar(pct: int, size: int = 16) -> str:
        filled = round(pct / 100 * size)
        return "█" * filled + "░" * (size - filled)

    def _color(pct: int) -> str:
        if pct >= 80:
            return "#059669"
        elif pct >= 50:
            return "#d97706"
        return "#dc2626"

    html_str = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>资料包完整性报告 - {safe_name}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:-apple-system,"Microsoft YaHei",sans-serif;background:#f5f7fa;color:#1a1a2e;padding:32px}}
.report{{max-width:800px;margin:0 auto}}
.header{{background:linear-gradient(135deg,#1e3a5f,#2563eb);color:#fff;padding:32px;border-radius:12px;margin-bottom:24px}}
.header h1{{font-size:22px;margin-bottom:6px}}
.header .meta{{font-size:13px;opacity:.85;line-height:1.8}}
.summary-card{{background:#fff;border-radius:10px;padding:20px;margin-bottom:20px;border:1px solid #e5e7eb}}
.summary-card h2{{font-size:15px;margin-bottom:12px;color:#374151}}
.grid-4{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}}
.stat-box{{text-align:center;padding:12px}}
.stat-num{{font-size:28px;font-weight:700;}}
.stat-label{{font-size:12px;color:#6b7280;margin-top:4px}}
.pkg-card{{background:#fff;border-radius:10px;margin-bottom:16px;border:1px solid #e5e7eb;overflow:hidden}}
.pkg-header{{padding:14px 18px;display:flex;justify-content:space-between;align-items:center;font-weight:600;font-size:15px}}
.pkg-body{{padding:4px 18px 14px}}
.item-row{{display:flex;align-items:center;padding:6px 0;font-size:13px;border-bottom:1px solid #f3f4f6}}
.item-row:last-child{{border-bottom:none}}
.icon{{width:24px;text-align:center;margin-right:8px}}
.fname{{flex:1;color:#374151}}
.cat{{color:#6b7280;font-size:12px}}
.progress-bar{{height:8px;border-radius:4px;margin:8px 0;position:relative;background:#e5e7eb}}
.progress-fill{{height:8px;border-radius:4px;transition:width .3s}}
.company-section{{margin-top:10px;padding-top:10px;border-top:1px dashed #e5e7eb}}
.company-section .title{{font-size:12px;color:#6b7280;margin-bottom:6px}}
.footer{{text-align:center;color:#9ca3af;font-size:12px;margin-top:32px}}
.missing-list{{background:#fef2f2;border-radius:8px;padding:10px 14px;margin-bottom:16px}}
.missing-list h3{{font-size:13px;color:#dc2626;margin-bottom:6px}}
.missing-list li{{font-size:12px;color:#991b1b;margin:3px 0 3px 16px}}
</style>
</head>
<body>
<div class="report">
<div class="header">
<h1>☀️ 资料包完整性报告</h1>
<div class="meta">
<div>项目：{safe_name}</div>
<div>生成时间：{date_str}</div>
</div></div>

<div class="summary-card">
<h2>📊 总体完成度</h2>
<div class="grid-4">
<div class="stat-box"><div class="stat-num" style="color:{_color(overall_pct)}">{overall_pct}%</div><div class="stat-label">总体进度</div></div>
<div class="stat-box"><div class="stat-num" style="color:#059669">{total_ok}/{total_items}</div><div class="stat-label">已收集资料</div></div>
<div class="stat-box"><div class="stat-num" style="color:#dc2626">{total_missing}</div><div class="stat-label">缺失项</div></div>
<div class="stat-box"><div class="stat-num" style="color:{_color(company_pct)}">{company_ok_count}/{company_total}</div><div class="stat-label">公司文件就绪</div></div>
</div>
</div>"""

    # 各资料包详情
    for pr in package_results:
        bar_color = _color(pr["pct"])
        html_str += f"""
<div class="pkg-card">
<div class="pkg-header" style="border-left:4px solid {bar_color}">
<span>📦 {pr['name']}</span>
<span style="font-size:14px;color:{bar_color}">✅ {pr['ok']}/{pr['total']} ({pr['pct']}%)</span>
</div>
<div class="pkg-body">
<div class="progress-bar"><div class="progress-fill" style="width:{pr['pct']}%;background:{bar_color}"></div></div>"""

        if pr["missing_count"] > 0:
            html_str += f"""<div class="missing-list"><h3>⚠️ 缺失 {pr['missing_count']} 项</h3><ul>"""
            for status, item_name, _ in pr["item_rows"]:
                if status == "missing":
                    html_str += f"<li>{html_mod.escape(item_name)}</li>"
            html_str += "</ul></div>"

        for status, item_name, file_str in pr["item_rows"]:
            icon = "✅" if status == "ok" else "⬜"
            safe_name_row = html_mod.escape(item_name)
            safe_file = html_mod.escape(file_str)
            html_str += f"""<div class="item-row"><span class="icon">{icon}</span><span class="fname">{safe_name_row}</span><span class="cat">{safe_file}</span></div>"""

        if pr["company_rows"]:
            html_str += """<div class="company-section"><div class="title">🏢 公司常备文件</div>"""
            for status, cf_name, cf_short in pr["company_rows"]:
                icon_map = {"ok": "✅", "bad": "❌", "missing": "⬜"}
                safe_cfn = html_mod.escape(cf_name)
                safe_cf = html_mod.escape(cf_short)
                html_str += f"""<div class="item-row"><span class="icon">{icon_map[status]}</span><span class="fname">{safe_cfn}</span><span class="cat">{safe_cf}</span></div>"""
            html_str += "</div>"

        html_str += "</div></div>"

    # 公司文件全景
    html_str += f"""
<div class="summary-card">
<h2>🏢 公司常备文件全景</h2>
<div class="progress-bar"><div class="progress-fill" style="width:{company_pct}%;background:{_color(company_pct)}"></div></div>"""
    for status, cf_name, cf_short in company_stats:
        icon_map = {"ok": "✅", "bad": "❌", "missing": "⬜"}
        color_map = {"ok": "#059669", "bad": "#dc2626", "missing": "#6b7280"}
        safe_cfn = html_mod.escape(cf_name)
        safe_cf = html_mod.escape(cf_short)
        html_str += f"""<div class="item-row"><span class="icon">{icon_map[status]}</span><span class="fname" style="color:{color_map[status]}">{safe_cfn}</span><span class="cat">{safe_cf}</span></div>"""
    html_str += "</div>"

    html_str += f"""
<div class="footer">
光伏资料助手 · 自动生成 · {date_str}
</div>
</div>
</body>
</html>"""
    return html_str


def save_report(html_content: str, output_dir: str, project_name: str) -> str:
    """将 HTML 报告保存到文件，返回文件路径"""
    date_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = "".join(c for c in project_name if c.isalnum() or c in " _-")
    if not safe_name:
        safe_name = "report"
    filename = f"{safe_name}_资料包完整性报告_{date_str}.html"
    filepath = os.path.join(output_dir, filename)
    os.makedirs(output_dir, exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html_content)
    return filepath
