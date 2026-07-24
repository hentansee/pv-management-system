"""资料包完整性检查引擎（纯函数，可测试）

从光伏管理系统 pv_solar_manager/materials/package_builder.py 移植。
用于判断某项目的某资料包（发改备案/电业局/并网）还缺哪些资料项，并生成出发前清单。

领域常量 PACKAGES / COMPANY_FILES 从源项目固化移植；文件名→资料项归类复用
Phase 1 移植的 services.file_classifier（classification 粒度一致）。

典型调用：
    from services.package_checker import analyze_package, scan_project_files, generate_checklist_text
    project_files = scan_project_files(project_root)          # 遍历文件夹 + 文件名归类
    analysis = analyze_package("并网", project_files)          # 缺项分析
    text = generate_checklist_text("并网", "张三户用", analysis)  # 出发前清单
"""

from __future__ import annotations

import os
from datetime import datetime

from services.file_classifier import classify_file


# ── 领域常量（从源 pv_config 固化移植） ──────────────────────────
COMPANY_FILES: list[str] = [
    "项目公司营业执照",
    "项目公司法人身份证",
    "建设公司营业执照",
    "建设公司建筑资质",
    "建设公司电力资质",
    "建设公司安全生产许可",
    "开户许可证",
    "授权委托书",
    "经办人身份证",
]

PACKAGES: dict[str, dict] = {
    "发改备案": {
        "items": [
            ("农户身份证", ["发改备案", "电业局"]),
            ("房屋产权证明", ["发改备案", "电业局"]),
            ("租赁合同", ["发改备案", "电业局"]),
            ("无人机照片+房屋照", ["发改备案"]),
            ("设计图纸", ["发改备案"]),
            ("荷载报告", ["发改备案", "电业局"]),
        ],
        "company_needed": True,
        "extra_needed": [],
    },
    "电业局": {
        "items": [
            ("农户身份证", ["发改备案", "电业局"]),
            ("房屋产权证明", ["发改备案", "电业局"]),
            ("租赁合同", ["发改备案", "电业局"]),
            ("设计图纸", ["电业局", "发改备案"]),
            ("备案证", ["电业局"]),
            ("荷载报告", ["发改备案"]),
            ("电网登记表", ["电业局"]),
        ],
        "company_needed": True,
        "extra_needed": [],
    },
    "并网": {
        "items": [
            ("并网申请表", ["并网"]),
            ("发票", ["并网"]),
            ("设备技术参数一览表", ["并网"]),
            ("电气设备交接试验记录", ["并网"]),
            ("调试报告", ["并网"]),
            ("电表照片", ["并网"]),
            ("现场验收照片", ["并网"]),
            ("设备清单", ["并网"]),
            ("光伏确认单", ["并网"]),
            ("竣工报告", ["并网"]),
        ],
        "company_needed": False,
        "extra_needed": [],
    },
}

PACKAGE_NAMES: list[str] = list(PACKAGES.keys())

# 所有资料项名 → 所属包列表（用于分类选择器）
ALL_ITEMS: dict[str, list[str]] = {}
for _pkg_name, _pkg in PACKAGES.items():
    for _item_name, _belongs in _pkg["items"]:
        if _item_name not in ALL_ITEMS:
            ALL_ITEMS[_item_name] = list(_belongs)
        else:
            for _b in _belongs:
                if _b not in ALL_ITEMS[_item_name]:
                    ALL_ITEMS[_item_name].append(_b)
ALL_CATEGORIES: list[str] = sorted(ALL_ITEMS.keys()) + ["未分类", "其他"]


def scan_project_files(root: str) -> dict:
    """遍历 root 下所有子文件夹，用文件名归类构造 project_files。

    返回 {filename: {"category": 资料项名, "path": 绝对路径}}。
    无法归类的文件（classify_file 返回 None）不计入，不影响缺项统计。
    """
    result: dict[str, dict] = {}
    if not root or not os.path.isdir(root):
        return result
    for dirpath, _dirnames, filenames in os.walk(root):
        for fname in filenames:
            path = os.path.join(dirpath, fname)
            item = classify_file(fname)
            if item:
                result[fname] = {"category": item, "path": path}
    return result


def analyze_package(
    pkg_name: str,
    project_files: dict[str, dict],
    company_files: dict[str, str] | None = None,
) -> dict:
    """分析指定资料包的完整性，返回分析结果（不产生副作用）

    返回:
    {
        "total": int,
        "copied_candidates": [{"src", "dst_name", "label"}],
        "found_labels": [str],
        "missing": [str],
        "missing_project": [str],
        "missing_company": [str],
        "missing_other": [str],
        "invalid_paths": [{"label", "path"}],
    }
    """
    if company_files is None:
        company_files = {}

    pkg = PACKAGES[pkg_name]
    copied_candidates: list[dict] = []
    found_labels: set[str] = set()
    required_labels: set[str] = set()
    invalid_paths: list[dict] = []

    # 1. 处理项目文件
    for item_name, belongs in pkg["items"]:
        if pkg_name not in belongs:
            continue
        required_labels.add(item_name)
        matched = [
            (fname, info)
            for fname, info in project_files.items()
            if info.get("category") == item_name
        ]
        if matched:
            found_valid = False
            for fname, info in matched:
                src = info.get("path", "")
                if src and os.path.exists(src):
                    copied_candidates.append({
                        "src": src,
                        "dst_name": fname,
                        "label": item_name,
                    })
                    found_valid = True
                    found_labels.add(item_name)
                else:
                    invalid_paths.append({"label": item_name, "path": src or "(空路径)"})
            if not found_valid:
                pass  # 所有匹配路径都无效 → item_name 未加入 found_labels，最终计入 missing
        # else: 无匹配 → 自动计入 missing

    # 2. 公司常备文件
    if pkg.get("company_needed"):
        for cf in COMPANY_FILES:
            required_labels.add(cf)
            cf_path = company_files.get(cf, "")
            if cf_path and os.path.exists(cf_path):
                copied_candidates.append({
                    "src": cf_path,
                    "dst_name": f"{cf}.pdf",
                    "label": cf,
                })
                found_labels.add(cf)

    # 3. 额外文件
    for extra in pkg.get("extra_needed", []):
        required_labels.add(extra)
        cf_path = company_files.get(extra, "")
        if cf_path and os.path.exists(cf_path):
            copied_candidates.append({
                "src": cf_path,
                "dst_name": f"{extra}.pdf",
                "label": extra,
            })
            found_labels.add(extra)

    missing = sorted(required_labels - found_labels)

    project_item_names = {i[0] for i in pkg["items"] if pkg_name in i[1]}
    missing_project = sorted(set(missing) & project_item_names)
    missing_company = sorted(
        set(missing) & set(COMPANY_FILES)
        if pkg.get("company_needed")
        else set()
    )
    missing_other = sorted(
        set(missing) - project_item_names - set(COMPANY_FILES)
    )

    total = len(required_labels)

    return {
        "total": total,
        "copied_candidates": copied_candidates,
        "found_labels": sorted(found_labels),
        "missing": missing,
        "missing_project": missing_project,
        "missing_company": missing_company,
        "missing_other": missing_other,
        "invalid_paths": invalid_paths,
    }


def generate_checklist_text(
    pkg_name: str,
    project_name: str,
    analysis: dict,
) -> str:
    """生成资料包清单文件文本（基于 analyze_package 的分析结果）"""
    pkg = PACKAGES[pkg_name]
    found = set(analysis.get("found_labels", []))
    missing = analysis.get("missing", [])

    lines = []
    lines.append(f"# {pkg_name}资料包 · {project_name}")
    lines.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append("")
    lines.append("出发前逐项打勾 ✓")
    lines.append("")

    # 项目文件
    for item_name, belongs in pkg["items"]:
        if pkg_name not in belongs:
            continue
        status = "✅" if item_name in found else "⬜"
        lines.append(f"{status} □ {item_name}")

    # 公司常备
    if pkg.get("company_needed"):
        for cf in COMPANY_FILES:
            status = "✅" if cf in found else "⬜"
            lines.append(f"{status} □ {cf}")

    # 额外
    for extra in pkg.get("extra_needed", []):
        status = "✅" if extra in found else "⬜"
        lines.append(f"{status} □ {extra}")

    lines.append("")
    total = analysis["total"]
    collected = total - len(missing)
    lines.append(f"共{total}项，已收集{collected}项")

    if missing:
        lines.append(f"\n⚠️ 缺少 {len(missing)} 项:")
        for m in missing:
            lines.append(f"   - {m}")

    return "\n".join(lines)
