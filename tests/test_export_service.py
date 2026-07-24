"""
ExportService 测试

依赖检查：
- openpyxl 3.1.5 ✅ — 测试 export_projects_excel / export_statistics_report
- python-docx 1.2.0 ✅ — 测试 export_full_report / export_profit_report
- reportlab ❌ — export_pdf_report 通过 mock 测试
"""

import os
import pytest
from services.export_service import (
    _ensure_library, _ensure_dirs,
    export_full_report, export_pdf_report,
    export_zip_archive, export_profit_report,
    export_projects_excel, export_statistics_report,
    EXPORT_HANDLERS,
)


# ==============================
# _ensure_library
# ==============================


class TestEnsureLibrary:
    """库可用性检查"""

    def test_found_openpyxl(self):
        """已安装的库返回 (True, {name: module_or_class})"""
        ok, lib = _ensure_library([("openpyxl", "openpyxl", None)])
        assert ok is True
        assert "openpyxl" in lib

    def test_not_found(self):
        """不存在的库返回 (False, {})"""
        ok, lib = _ensure_library([("nope", "nonexistent_module_xyz", None)])
        assert ok is False
        assert lib == {}

    def test_multiple_all_found(self):
        """多个已安装的库"""
        ok, lib = _ensure_library([
            ("openpyxl", "openpyxl", None),
            ("json", "json", None),
        ])
        assert ok is True

    def test_multiple_one_fail(self):
        """其中一个库不存在 → 整体返回 False"""
        ok, lib = _ensure_library([
            ("openpyxl", "openpyxl", None),
            ("nope", "nonexistent_module_xyz", None),
        ])
        assert ok is False


# ==============================
# _ensure_dirs
# ==============================


class TestEnsureDirs:
    """确保目录存在"""

    def test_create_parent(self, tmp_path):
        """自动创建深层次父目录"""
        path = os.path.join(tmp_path, "a", "b", "c", "test.txt")
        ok = _ensure_dirs(path)
        assert ok is True
        assert os.path.exists(os.path.dirname(path))

    def test_existing_dir(self, tmp_path):
        """已有目录不报错"""
        file_path = os.path.join(tmp_path, "existing.tmp")
        # 创建文件但不触发目录创建
        ok = _ensure_dirs(str(tmp_path))
        assert ok is True


# ==============================
# export_full_report
# ==============================


class TestExportFullReport:
    """Word 完整报告"""

    def test_export_success(self, sample_project, tmp_path):
        """正常导出"""
        path = os.path.join(tmp_path, "report.docx")
        ok, msg = export_full_report(sample_project, path)
        assert ok is True
        assert os.path.exists(path)
        # 验证文件内容（至少包含项目名称）
        import docx
        doc = docx.Document(path)
        texts = [p.text for p in doc.paragraphs]
        assert any("测试项目" in t for t in texts)

    def test_export_with_tankan(self, sample_project, tmp_path):
        """包含踏勘信息的项目"""
        sample_project.tankan.survey_type = "户用"
        path = os.path.join(tmp_path, "report2.docx")
        ok, msg = export_full_report(sample_project, path)
        assert ok is True
        import docx
        doc = docx.Document(path)
        texts = [p.text for p in doc.paragraphs]
        assert any("户用" in t for t in texts)

    def test_export_with_device(self, sample_project, tmp_path):
        """包含设备配置的项目"""
        sample_project.device.pv_model = "JKM600M-72HL4"
        sample_project.device.pv_brand = "晶科"
        path = os.path.join(tmp_path, "report3.docx")
        ok, msg = export_full_report(sample_project, path)
        assert ok is True

    def test_export_non_ascii_name(self, sample_project, tmp_path):
        """中文项目名称正常导出"""
        sample_project.name = "中文项目名称测试"
        path = os.path.join(tmp_path, "report_非英文.docx")
        ok, msg = export_full_report(sample_project, path)
        assert ok is True


# ==============================
# export_pdf_report
# ==============================


class TestExportPDFReport:
    """PDF 报告导出测试"""

    def test_missing_reportlab(self, sample_project, tmp_path):
        """reportlab 已安装 → 应成功生成 PDF 文件"""
        path = os.path.join(tmp_path, "report.pdf")
        ok, msg = export_pdf_report(sample_project, path)
        assert ok is True, f"PDF 导出应成功, 但失败: {msg}"
        assert os.path.exists(path), f"PDF 文件应存在: {path}"


# ==============================
# export_zip_archive
# ==============================


class TestExportZipArchive:
    """ZIP 归档包"""

    def test_export_with_project_dir(self, sample_project, tmp_path):
        """包含项目文件目录"""
        project_dir = os.path.join(tmp_path, "project_files")
        os.makedirs(project_dir)
        # 在项目目录中放一个文件
        with open(os.path.join(project_dir, "note.txt"), "w") as f:
            f.write("测试文件")

        path = os.path.join(tmp_path, "archive.zip")
        ok, msg = export_zip_archive(sample_project, project_dir, path)
        assert ok is True
        assert os.path.exists(path)
        # 验证 zip 内容
        import zipfile
        with zipfile.ZipFile(path, 'r') as zf:
            names = zf.namelist()
            assert any("note.txt" in n for n in names)
            assert any("data.json" in n for n in names)

    def test_export_missing_project_dir(self, sample_project, tmp_path):
        """项目目录不存在也正常导出（只写 JSON）"""
        path = os.path.join(tmp_path, "archive2.zip")
        ok, msg = export_zip_archive(sample_project, "/nonexistent", path)
        assert ok is True
        import zipfile
        with zipfile.ZipFile(path, 'r') as zf:
            names = zf.namelist()
            assert any("data.json" in n for n in names)


# ==============================
# export_profit_report
# ==============================


class TestExportProfitReport:
    """收益测算报告"""

    def test_export_success(self, sample_project, tmp_path):
        """正常导出"""
        path = os.path.join(tmp_path, "profit.docx")
        ok, msg = export_profit_report(sample_project, path)
        assert ok is True
        assert os.path.exists(path)
        import docx
        doc = docx.Document(path)
        texts = [p.text for p in doc.paragraphs]
        assert any("测试项目" in t for t in texts)

    def test_export_with_profit_data(self, sample_project, tmp_path):
        """带收益数据的项目"""
        sample_project.profit_data = {"sun_hours": 4.5, "invest": 30}
        path = os.path.join(tmp_path, "profit2.docx")
        ok, msg = export_profit_report(sample_project, path)
        assert ok is True
        import docx
        doc = docx.Document(path)
        texts = [p.text for p in doc.paragraphs]
        assert any("日照" in t for t in texts)
        assert any("投资" in t for t in texts)


# ==============================
# export_projects_excel
# ==============================


class TestExportProjectsExcel:
    """项目汇总 Excel"""

    def test_export_success(self, sample_projects_list, tmp_path):
        """正常导出"""
        path = os.path.join(tmp_path, "projects.xlsx")
        ok, msg = export_projects_excel(sample_projects_list, path)
        assert ok is True
        assert os.path.exists(path)
        import openpyxl
        wb = openpyxl.load_workbook(path)
        ws = wb.active
        assert ws.title == "项目汇总"
        # 表头行
        assert ws.cell(1, 1).value == "项目名称"
        # 数据行
        assert ws.cell(2, 1).value == "户用项目A"
        assert ws.cell(3, 1).value == "工商业项目B"

    def test_export_empty_list(self, tmp_path):
        """空列表不报错"""
        path = os.path.join(tmp_path, "empty.xlsx")
        ok, msg = export_projects_excel([], path)
        assert ok is True
        assert os.path.exists(path)


# ==============================
# export_statistics_report
# ==============================


class TestExportStatisticsReport:
    """统计分析报表"""

    def test_export_success(self, sample_projects_list, tmp_path):
        """正常导出"""
        path = os.path.join(tmp_path, "stats.xlsx")
        ok, msg = export_statistics_report(sample_projects_list, path)
        assert ok is True
        assert os.path.exists(path)
        import openpyxl
        wb = openpyxl.load_workbook(path)
        ws = wb.active
        assert ws.title == "统计分析"
        # 更多列的表头
        assert ws.cell(1, 1).value == "项目名称"
        assert ws.cell(1, 7).value == "设备品牌"

    def test_export_with_device_data(self, sample_project, tmp_path):
        """带设备配置的项目"""
        sample_project.device.pv_brand = "晶科"
        sample_project.device.pv_model = "JKM600M"
        path = os.path.join(tmp_path, "stats2.xlsx")
        ok, msg = export_statistics_report([sample_project], path)
        assert ok is True

    def test_export_empty_list(self, tmp_path):
        """空列表不报错"""
        path = os.path.join(tmp_path, "empty_stats.xlsx")
        ok, msg = export_statistics_report([], path)
        assert ok is True


# ==============================
# EXPORT_HANDLERS 调度器
# ==============================


class TestExportHandlers:
    """导出调度器表"""

    def test_all_keys_present(self):
        """所有导出类型都在调度器中"""
        expected = {
            'full_report', 'pdf_report', 'zip_archive',
            'profit_report', 'projects_excel', 'statistics_report',
            'grid_docs',
        }
        assert set(EXPORT_HANDLERS.keys()) == expected

    def test_all_handlers_are_callable(self):
        """每个 handler 都是可调用的"""
        for name, handler in EXPORT_HANDLERS.items():
            assert callable(handler), f"{name} is not callable"
