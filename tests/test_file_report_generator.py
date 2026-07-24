"""资料包完整性 HTML 报告生成器测试"""

import os

from services.file_report_generator import generate_report_html, save_report


class TestGenerateReportHTML:
    def test_returns_valid_html(self):
        """生成有效的 HTML 字符串"""
        html = generate_report_html("测试项目", {})
        assert "<!DOCTYPE html>" in html
        assert "资料包完整性报告" in html
        assert "测试项目" in html

    def test_has_completeness_stats(self):
        """包含完整性统计信息"""
        html = generate_report_html("项目A", {})
        assert "总体完成度" in html
        assert "已收集资料" in html
        assert "缺失项" in html

    def test_shows_matched_files(self):
        """匹配的文件应显示在报告中"""
        files = {
            "身份证_张三.png": {"path": "/tmp/id.png", "category": "农户身份证"},
            "设计图_v1.pdf": {"path": "/tmp/design.pdf", "category": "设计图纸"},
        }
        html = generate_report_html("项目A", files)
        assert "身份证_张三.png" in html or "设计图_v1.pdf" in html

    def test_empty_project(self):
        """空文件列表仍生成有效报告"""
        html = generate_report_html("空项目", {})
        assert html

    def test_save_report(self, tmp_path):
        """保存报告到文件"""
        html = generate_report_html("测试项目", {})
        out = save_report(html, str(tmp_path), "测试项目")
        assert os.path.exists(out)
        assert out.endswith(".html")
        assert "测试项目" in os.path.basename(out)
