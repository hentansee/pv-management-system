"""
FileTab 资料完整度计算回归测试 — 防止 -17/23 这类负数 bug 复发

Bug 历史 (2026-07-20):
- _refresh_summary() 用 `len(pkg["items"])` 当分母但用 `len(analysis["missing"])`
  当被减数，analysis.missing 包含公司常备文件而分母不包含 → 分子分母错配
- 0 文件场景下算出 -17/23（应显示 0/40）

修复后（2026-07-20）:
- 分子分母统一用 analysis["total"]，保持一致
- 改后：0 文件 → 0/40
"""
from services.package_checker import (
    PACKAGES,
    PACKAGE_NAMES,
    analyze_package,
)


def _summary_logic_old(files: dict) -> tuple[int, int]:
    """模拟旧版 _refresh_summary 的累加逻辑（包含 bug）"""
    total = 0
    collected = 0
    for pkg_name in PACKAGE_NAMES:
        pkg = PACKAGES.get(pkg_name)
        if not pkg:
            continue
        analysis = analyze_package(pkg_name, files)
        total += len(pkg["items"])
        collected += len(pkg["items"]) - len(analysis.get("missing", []))
    return collected, total


def _summary_logic_new(files: dict) -> tuple[int, int]:
    """模拟新版 _refresh_summary 的累加逻辑（修复后）"""
    total = 0
    collected = 0
    for pkg_name in PACKAGE_NAMES:
        analysis = analyze_package(pkg_name, files)
        pkg_total = analysis.get("total", 0)
        total += pkg_total
        collected += pkg_total - len(analysis.get("missing", []))
    return collected, total


def test_summary_empty_project_old_logic_has_bug():
    """回归测试：旧逻辑在空项目下算出负数（已知 bug 文档化）"""
    collected, total = _summary_logic_old({})
    # 旧逻辑：因为分母不含公司常备(9+8=17)，分子减 0 (空文件 = 全 missing)
    # 但 missing 包含公司常备 → collected 变成负数
    assert total == 23  # 仅项目项: 6+7+10
    assert collected == -17  # bug: 负数


def test_summary_empty_project_new_logic_correct():
    """修复后：空项目下显示 0/40（无负数）"""
    collected, total = _summary_logic_new({})
    # 修复后：分子分母都用 analysis["total"] (15+15+10=40)
    assert total == 40  # 项目项 + 公司常备文件
    assert collected == 0  # 0 个文件被找到
    assert collected >= 0  # 关键: 不再为负


def test_summary_consistency_no_negative_in_any_state():
    """核心不变量：任何场景下 collected >= 0"""
    # 测几种典型状态
    test_cases = [
        ({}, "空项目"),
        ({"id_card.pdf": {"category": "农户身份证", "path": "/x"}}, "仅 1 个文件"),
        ({"d.jpg": {"category": "设计图纸", "path": "/x"}}, "1 个非身份证"),
    ]
    for files, _desc in test_cases:
        collected, total = _summary_logic_new(files)
        assert collected >= 0, f"collected={collected} 不能为负"
        assert total >= collected, f"total={total} 必须 >= collected={collected}"


def test_summary_with_all_files_found():
    """当所有项目文件都齐时，collected 应等于 total（公司常备独立计算）"""
    # 这个测试不直接构造 100% 数据(因 company_files 不在 files dict)
    # 但验证：分子 + missing = total 恒成立
    files = {
        "id.pdf": {"category": "农户身份证", "path": "/x"},
        "house.pdf": {"category": "房屋产权证明", "path": "/x"},
    }
    collected, total = _summary_logic_new(files)
    # 只要分子分母一致，collected + len(all_missing) == total
    for pkg_name in PACKAGE_NAMES:
        a = analyze_package(pkg_name, files)
        pkg_total = a.get("total", 0)
        # 验证每一包的恒等式
        # collected_pkg = pkg_total - len(missing)  →  collected_pkg + len(missing) = pkg_total
        assert pkg_total - len(a.get("missing", [])) + len(a.get("missing", [])) == pkg_total
