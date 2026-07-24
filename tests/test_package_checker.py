import os

from services.package_checker import (
    PACKAGES, PACKAGE_NAMES, COMPANY_FILES,
    analyze_package, scan_project_files, generate_checklist_text,
)


def test_packages_structure():
    assert set(PACKAGE_NAMES) == {"发改备案", "电业局", "并网"}
    assert PACKAGES["并网"]["company_needed"] is False
    assert len(PACKAGES["并网"]["items"]) == 10


def test_company_files_constant():
    # 公司常备文件应被发改备案 / 电业局两个包要求
    assert "项目公司营业执照" in COMPANY_FILES
    assert "授权委托书" in COMPANY_FILES


def test_scan_project_files_classifies_by_filename(tmp_path):
    (tmp_path / "张三身份证.jpg").write_bytes(b"x")
    (tmp_path / "屋顶设计图.pdf").write_bytes(b"x")
    (tmp_path / "notes.txt").write_bytes(b"x")  # 无法归类
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "荷载报告.docx").write_bytes(b"x")

    files = scan_project_files(str(tmp_path))
    assert files["张三身份证.jpg"]["category"] == "农户身份证"
    # 源规则「屋顶」优先于「设计图」 → 命中无人机照片+房屋照
    assert files["屋顶设计图.pdf"]["category"] == "无人机照片+房屋照"
    assert files["荷载报告.docx"]["category"] == "荷载报告"
    assert "notes.txt" not in files


def test_analyze_package_detects_missing(tmp_path):
    (tmp_path / "张三身份证.jpg").write_bytes(b"x")
    (tmp_path / "设计图.pdf").write_bytes(b"x")
    files = scan_project_files(str(tmp_path))

    analysis = analyze_package("发改备案", files)
    assert "农户身份证" in analysis["found_labels"]
    assert "设计图纸" in analysis["found_labels"]
    assert "房屋产权证明" in analysis["missing"]
    assert "荷载报告" in analysis["missing"]
    # 发改备案：6 项项目资料 + 9 项公司常备
    assert analysis["total"] == 6 + len(COMPANY_FILES)
    assert analysis["missing_company"]  # 公司文件全缺（未提供路径）
    assert analysis["copied_candidates"]


def test_analyze_package_company_files_supplied(tmp_path):
    (tmp_path / "张三身份证.jpg").write_bytes(b"x")
    files = scan_project_files(str(tmp_path))
    # 提供全部公司文件路径
    company = {cf: str(tmp_path / f"{cf}.pdf") for cf in COMPANY_FILES}
    for p in company.values():
        os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
        open(p, "w").close()

    analysis = analyze_package("发改备案", files, company_files=company)
    assert not analysis["missing_company"]  # 公司文件已齐全
    assert "项目公司营业执照" in analysis["found_labels"]


def test_generate_checklist_text_format(tmp_path):
    (tmp_path / "张三身份证.jpg").write_bytes(b"x")
    files = scan_project_files(str(tmp_path))
    analysis = analyze_package("并网", files)

    text = generate_checklist_text("并网", "张三户用", analysis)
    assert "并网资料包 · 张三户用" in text
    assert "已收集" in text
    assert "缺少" in text
    assert "并网申请表" in text  # 缺项列出具体资料名
