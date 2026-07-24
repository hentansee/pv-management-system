"""概览导出测试 — HTML / Tencent Docs cells / 数据构建"""

import json
import os
from unittest.mock import MagicMock

import pytest

from services.kanban_engine import (
    STAGES, STATUS_TODO, STATUS_DOING, STATUS_DONE, new_project,
)


# ═══════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════

@pytest.fixture
def sample_projects_data():
    """构建 3 个项目的 projects_data dict（模拟从 Project + kanban 构建的结果）"""
    data = {}
    for name, kw_val, stage_override in [
        ("户用项目A", 30.0, ("踏勘", STATUS_DOING)),
        ("工商业项目B", 200.0, ("备案", STATUS_DONE)),
        ("户用项目C", 50.0, None),
    ]:
        kb = new_project(name)
        kb["kw"] = kw_val
        kb["note"] = ""
        if stage_override:
            stage, status = stage_override
            kb["stages"][stage] = status
            kb["stage_dates"][stage] = "2026-07-18"
            # 标记前一个阶段也完成（实现状态推进）
            prev_done = True
            for s in STAGES:
                if s == stage:
                    break
                if prev_done:
                    kb["stages"][s] = STATUS_DONE
                    kb["stage_dates"][s] = "2026-07-10"
        data[name] = kb
    return data


# ═══════════════════════════════════════════════════════════
# build_overview_data
# ═══════════════════════════════════════════════════════════

class TestBuildOverviewData:
    def test_build_from_projects(self, sample_projects_list):
        """从 Project 列表应构建出正确的 projects_data dict"""
        from services.overview_export import build_overview_data

        # Mock get_kanban_fn 返回 new_project
        def mock_get(name):
            kb = new_project(name)
            return kb

        result = build_overview_data(sample_projects_list, get_kanban_fn=mock_get)
        assert set(result.keys()) == {"户用项目A", "工商业项目B", "户用项目C"}
        for name, p in result.items():
            assert "stages" in p
            assert "substeps" in p
            # kw 被注入
            expected_kw = {"户用项目A": 30.0, "工商业项目B": 200.0, "户用项目C": 50.0}
            assert p["kw"] == expected_kw[name]

    def test_empty_projects_list(self):
        """空列表返回空 dict"""
        from services.overview_export import build_overview_data
        result = build_overview_data([], get_kanban_fn=lambda n: new_project(n))
        assert result == {}


# ═══════════════════════════════════════════════════════════
# generate_overview_html
# ═══════════════════════════════════════════════════════════

class TestGenerateOverviewHTML:
    def test_generates_valid_html(self, sample_projects_data, tmp_path):
        """生成有效的 HTML 文件"""
        from services.overview_export import generate_overview_html
        out = str(tmp_path / "overview.html")
        result = generate_overview_html(sample_projects_data, out)
        assert result == out
        assert os.path.exists(out)
        with open(out, "r", encoding="utf-8") as f:
            html = f.read()
        assert "<!DOCTYPE html>" in html
        assert "光伏项目全景看板" in html
        assert "户用项目A" in html
        assert "工商业项目B" in html
        assert "户用项目C" in html

    def test_contains_stat_cards(self, sample_projects_data, tmp_path):
        """包含统计卡片（总项目/容量/进行中/已完成/未启动）"""
        from services.overview_export import generate_overview_html
        out = str(tmp_path / "overview.html")
        generate_overview_html(sample_projects_data, out)
        with open(out, "r", encoding="utf-8") as f:
            html = f.read()
        assert "总计项目" in html
        assert "总容量" in html
        assert "进行中" in html
        assert "已完成" in html
        assert "未启动" in html

    def test_contains_timeline_and_action(self, sample_projects_data, tmp_path):
        """每个项目卡片有时间线和今日行动"""
        from services.overview_export import generate_overview_html
        out = str(tmp_path / "overview.html")
        generate_overview_html(sample_projects_data, out)
        with open(out, "r", encoding="utf-8") as f:
            html = f.read()
        assert 'class="timeline"' in html
        assert 'class="tl-dot"' in html
        assert "今日行动" in html

    def test_empty_projects(self, tmp_path):
        """空项目列表生成有效 HTML"""
        from services.overview_export import generate_overview_html
        out = str(tmp_path / "empty.html")
        generate_overview_html({}, out)
        with open(out, "r", encoding="utf-8") as f:
            html = f.read()
        assert "<!DOCTYPE html>" in html
        assert "光伏项目全景看板" in html
        assert "0" in html  # 0 个项目

    def test_html_escapes_special_chars(self, tmp_path):
        """HTML 转义防止 XSS"""
        from services.overview_export import generate_overview_html
        data = {
            "项目<A&B>": new_project("项目<A&B>"),
        }
        data["项目<A&B>"]["kw"] = 10
        out = str(tmp_path / "escape.html")
        generate_overview_html(data, out)
        with open(out, "r", encoding="utf-8") as f:
            html = f.read()
        assert "&lt;A&amp;B&gt;" in html
        assert "<A&B>" not in html  # 未转义的不可出现


# ═══════════════════════════════════════════════════════════
# build_tencent_cells
# ═══════════════════════════════════════════════════════════

class TestBuildTencentCells:
    def test_contains_header_and_stats(self, sample_projects_data):
        """cells 包含标题/统计区和明细"""
        from services.overview_export import build_tencent_cells
        cells = build_tencent_cells(sample_projects_data)
        assert isinstance(cells, list)
        assert len(cells) > 20

        # 检查是否有标题行
        titles = [c for c in cells if c["row"] == 0 and c["col"] == 0]
        assert len(titles) > 0
        assert "光伏项目全局概览" in titles[0]["string_value"]

        # 检查统计值
        stats = {c["col"]: c for c in cells if c["row"] == 4}
        assert 0 in stats  # 项目总数
        assert stats[0]["number_value"] == 3

    def test_detail_rows(self, sample_projects_data):
        """明细包含 3 个项目的数据"""
        from services.overview_export import build_tencent_cells
        cells = build_tencent_cells(sample_projects_data)
        # 明细从第 7 行开始（过滤清空行）
        names = sorted(
            [c for c in cells if c["row"] >= 7 and c["col"] == 0 and c.get("string_value", "") != ""],
            key=lambda x: x["string_value"],
        )
        assert len(names) == 3
        assert names[0]["string_value"] == "工商业项目B"

    def test_clears_old_rows(self, sample_projects_data):
        """清理残留行"""
        from services.overview_export import build_tencent_cells
        cells = build_tencent_cells(sample_projects_data)
        # 应包含清空行（空字符串 values）
        empties = [c for c in cells if c["col"] == 0 and c.get("string_value") == ""]
        assert len(empties) > 0

    def test_empty_projects(self):
        """空项目列表返回结构正确的 cells"""
        from services.overview_export import build_tencent_cells
        cells = build_tencent_cells({})
        assert len(cells) > 0
        stats = {c["col"]: c for c in cells if c["row"] == 4}
        assert stats[0]["number_value"] == 0


# ═══════════════════════════════════════════════════════════
# PNG 可用性检查
# ═══════════════════════════════════════════════════════════

class TestGenerateOverviewPNG:
    def test_pil_not_available_raises(self, tmp_path):
        """PIL 未安装时应抛出 RuntimeError（环境已装则跳过此用例）"""
        import importlib.util
        if importlib.util.find_spec("PIL"):
            pytest.skip("PIL 已安装，无法测试缺失场景")
        from services.overview_export import generate_overview_png
        with pytest.raises(RuntimeError, match="Pillow 未安装"):
            generate_overview_png({}, str(tmp_path / "out.png"))

    def test_generates_valid_png_when_pil_available(self, sample_projects_data, tmp_path):
        """PIL 已安装时可生成有效 PNG（跳过 PIL 依赖检查）"""
        import importlib.util
        if not importlib.util.find_spec("PIL"):
            pytest.skip("PIL 未安装，跳过集成验证")
        from services.overview_export import generate_overview_png
        out = str(tmp_path / "overview.png")
        result = generate_overview_png(sample_projects_data, out)
        assert result == out
        assert os.path.exists(out)
        assert os.path.getsize(out) > 1000

    def test_empty_projects_png(self, tmp_path):
        """空项目列表生成有效 PNG"""
        import importlib.util
        if not importlib.util.find_spec("PIL"):
            pytest.skip("PIL 未安装")
        from services.overview_export import generate_overview_png
        out = str(tmp_path / "empty.png")
        generate_overview_png({}, out)
        assert os.path.exists(out)
        assert os.path.getsize(out) > 500


# ═══════════════════════════════════════════════════════════
# _status_label 内部函数
# ═══════════════════════════════════════════════════════════

class TestStatusLabel:
    def test_all_done(self):
        from services.overview_export import _status_label
        p = {"stages": {s: STATUS_DONE for s in STAGES}}
        assert _status_label(p) == "已完成"

    def test_in_progress(self):
        from services.overview_export import _status_label
        p = {"stages": {"踏勘": STATUS_DOING, "设计": STATUS_TODO}}
        for s in STAGES[2:]:
            p["stages"][s] = STATUS_TODO
        assert _status_label(p) == "进行中"

    def test_not_started(self):
        from services.overview_export import _status_label
        p = {"stages": {s: STATUS_TODO for s in STAGES}}
        assert _status_label(p) == "未启动"

    def test_empty_stages(self):
        from services.overview_export import _status_label
        assert _status_label({}) == "未启动"
