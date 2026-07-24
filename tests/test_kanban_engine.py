"""kanban_engine 纯逻辑单元测试（从光伏管理系统移植，零 GUI 依赖）"""

from datetime import date, datetime
import pytest

from services.kanban_engine import (
    STAGES, STAGE_SUBSTEPS,
    STATUS_TODO, STATUS_DOING, STATUS_DONE,
    new_project, find_current_stage, project_card, build_focus_tips,
    calc_project_stats, apply_stage_toggle, apply_substep_toggle,
    all_substeps_done, ensure_stage_structure, normalize_project, parse_date,
    parse_panel_watt, format_capacity_summary, current_stage_label,
)


def _proj(**overrides):
    p = new_project()
    p.update(overrides)
    return p


# ── 基础结构 ──

def test_new_project_has_full_structure():
    p = new_project()
    assert set(p["stages"].keys()) == set(STAGES)
    assert all(v == STATUS_TODO for v in p["stages"].values())
    # 每个阶段都有完整子步骤且初始 ⬜
    for s in STAGES:
        assert p["substeps"][s] == {k: STATUS_TODO for k in STAGE_SUBSTEPS[s]}


def test_find_current_stage_prefers_doing():
    p = _proj(stages={**{s: STATUS_TODO for s in STAGES}, "设计": STATUS_DOING})
    assert find_current_stage(p["stages"]) == "设计"


def test_find_current_stage_falls_back_to_first_todo():
    p = _proj(stages={s: STATUS_TODO for s in STAGES})
    assert find_current_stage(p["stages"]) == "踏勘"


def test_find_current_stage_all_done_returns_none():
    p = _proj(stages={s: STATUS_DONE for s in STAGES})
    assert find_current_stage(p["stages"]) is None


# ── project_card 派生数据 ──

def test_project_card_not_started():
    p = _proj(stages={s: STATUS_TODO for s in STAGES})
    card = project_card(p)
    assert card["started"] is False
    assert card["pct"] == 0
    assert card["action"] == "确认踏勘时间，联系业主"


def test_project_card_all_done():
    p = _proj(stages={s: STATUS_DONE for s in STAGES})
    card = project_card(p)
    assert card["all_done"] is True
    assert card["pct"] == 100
    assert "提交归档" in card["action"]


def test_project_card_in_progress_action():
    p = _proj(
        stages={**{s: STATUS_TODO for s in STAGES}, "备案": STATUS_DOING},
        stage_dates={"设计": "2026-01-10"},
    )
    card = project_card(p)
    assert card["stage"] == "备案"
    assert "推进【备案】" in card["action"]
    assert "设计已完成 2026-01-10" in card["action"]


def test_project_card_panel_info():
    p = _proj(info={"panel_power": "455", "panel_count": "20"})
    card = project_card(p)
    assert card["panel_str"] == " 20×455"


def test_project_card_action_suggests_undone_substep():
    p = _proj(stages={**{s: STATUS_TODO for s in STAGES}, "设计": STATUS_DOING})
    card = project_card(p)
    assert "先做：" in card["action"]


# ── build_focus_tips ──

def test_build_focus_tips_not_started():
    p = _proj(stages={s: STATUS_TODO for s in STAGES})
    tips = build_focus_tips(p["stages"], p["stage_dates"], p["substeps"], "测试项目")
    assert any("尚未启动" in t for t in tips)


def test_build_focus_tips_stuck_detection():
    p = _proj(
        stages={**{s: STATUS_TODO for s in STAGES}, "设计": STATUS_DOING},
        stage_dates={"踏勘": "2026-01-01"},
    )
    today = date(2026, 1, 20)  # 距踏勘完成 19 天
    tips = build_focus_tips(p["stages"], p["stage_dates"], p["substeps"], "测试项目", today=today)
    assert any("已卡住" in t for t in tips)


def test_build_focus_tips_no_stuck_when_recent():
    p = _proj(
        stages={**{s: STATUS_TODO for s in STAGES}, "设计": STATUS_DOING},
        stage_dates={"踏勘": "2026-01-15"},
    )
    today = date(2026, 1, 18)  # 仅 3 天
    tips = build_focus_tips(p["stages"], p["stage_dates"], p["substeps"], "测试项目", today=today)
    assert not any("已卡住" in t for t in tips)
    assert any("进行中" in t for t in tips)


# ── 脏数据健壮性（2026-07-20 概览页 ValueError: None is not in list） ──

def test_project_card_survives_none_in_stages():
    """stages 混入 None 值时，project_card 不得崩溃（曾崩在 STAGES.index(None)）。"""
    p = _proj(stages={**{s: STATUS_DONE for s in STAGES}, "归档": None})
    card = project_card(p)  # 不应抛 ValueError
    # None 被当作未启动，故归档未完成 → pct = 6/7
    assert card["pct"] == 85
    assert card["stage"] is not None


def test_normalize_project_cleans_none_stage_values():
    """normalize_project 必须把 stages 里的 None / 非法值重置为 STATUS_TODO，
    否则脏数据会穿透到 find_current_stage 返回 None 进而 UI 崩溃。"""
    dirty = {"stages": {**{s: STATUS_DONE for s in STAGES}, "归档": None, "设计": "未知状态"}}
    normalize_project(dirty)
    assert dirty["stages"]["归档"] == STATUS_TODO
    assert dirty["stages"]["设计"] == STATUS_TODO
    # 其余合法值保留
    assert dirty["stages"]["踏勘"] == STATUS_DONE


def test_build_focus_tips_all_done():
    p = _proj(stages={s: STATUS_DONE for s in STAGES})
    tips = build_focus_tips(p["stages"], p["stage_dates"], p["substeps"], "测试项目")
    assert any("所有阶段已完成" in t for t in tips)


# ── calc_project_stats ──

def test_calc_project_stats():
    projects = {
        "a": _proj(kw=50, stages={s: STATUS_DONE for s in STAGES}),
        "b": _proj(kw=30, stages={**{s: STATUS_TODO for s in STAGES}, "施工": STATUS_DOING}),
        "c": _proj(kw=20, stages={s: STATUS_TODO for s in STAGES}),
    }
    total, kw_total, doing, done, waiting = calc_project_stats(projects)
    assert total == 3
    assert kw_total == 100
    assert doing == 1
    assert done == 1
    assert waiting == 1


# ── 状态转移 ──

def test_apply_stage_toggle_todo_to_doing():
    p = _proj()
    apply_stage_toggle(p, "踏勘", "2026-01-01")
    assert p["stages"]["踏勘"] == STATUS_DOING


def test_apply_stage_toggle_only_one_doing():
    p = _proj(stages={**{s: STATUS_TODO for s in STAGES}, "踏勘": STATUS_DOING})
    apply_stage_toggle(p, "设计", "2026-01-02")
    assert p["stages"]["踏勘"] == STATUS_TODO
    assert p["stages"]["设计"] == STATUS_DOING


def test_apply_stage_toggle_doing_to_done_records_date():
    p = _proj(stages={**{s: STATUS_TODO for s in STAGES}, "踏勘": STATUS_DOING})
    apply_stage_toggle(p, "踏勘", "2026-01-03")
    assert p["stages"]["踏勘"] == STATUS_DONE
    assert p["stage_dates"]["踏勘"] == "2026-01-03"


def test_apply_stage_toggle_done_to_todo_resets_substeps():
    p = _proj(stages={**{s: STATUS_TODO for s in STAGES}, "踏勘": STATUS_DONE})
    p["substeps"]["踏勘"]["现场拍照"] = STATUS_DONE
    apply_stage_toggle(p, "踏勘", "2026-01-04")
    assert p["stages"]["踏勘"] == STATUS_TODO
    assert all(v == STATUS_TODO for v in p["substeps"]["踏勘"].values())


def test_apply_substep_toggle():
    p = _proj(stages={**{s: STATUS_TODO for s in STAGES}, "踏勘": STATUS_DOING})
    apply_substep_toggle(p, "踏勘", "现场拍照", "2026-01-05")
    assert p["substeps"]["踏勘"]["现场拍照"] == STATUS_DONE
    assert p["substep_dates"]["踏勘"]["现场拍照"] == "2026-01-05"


def test_all_substeps_done():
    p = _proj(stages={**{s: STATUS_TODO for s in STAGES}, "踏勘": STATUS_DOING})
    for step in STAGE_SUBSTEPS["踏勘"]:
        p["substeps"]["踏勘"][step] = STATUS_DONE
    assert all_substeps_done(p, "踏勘") is True
    p["substeps"]["踏勘"]["量尺寸"] = STATUS_TODO
    assert all_substeps_done(p, "踏勘") is False


def test_ensure_stage_structure_fills_missing():
    p = {}
    ensure_stage_structure(p)
    assert set(p["stages"].keys()) == set(STAGES)
    assert p["substep_dates"] == {}


# ── normalize_project ──

def test_normalize_project_migrates_wangqian():
    p = {
        "stages": {"网签": STATUS_DONE, "设计": STATUS_TODO},
        "stage_dates": {"网签": "2026-02-01"},
        "substeps": {"设计": {k: STATUS_TODO for k in STAGE_SUBSTEPS["设计"]}},
        "substep_dates": {},
    }
    normalize_project(p)
    assert "网签" not in p["stages"]
    assert p["stages"]["备案"] == STATUS_DOING
    assert p["substeps"]["备案"]["网签合同"] == STATUS_DONE


def test_normalize_project_enforces_single_doing():
    p = {
        "stages": {"踏勘": STATUS_DOING, "设计": STATUS_DOING},
        "stage_dates": {},
        "substeps": {s: {k: STATUS_TODO for k in STAGE_SUBSTEPS[s]} for s in STAGES},
        "substep_dates": {},
    }
    normalize_project(p)
    doing = [s for s in STAGES if p["stages"][s] == STATUS_DOING]
    assert len(doing) == 1


def test_normalize_project_renames_substep():
    p = {
        "stages": {s: STATUS_TODO for s in STAGES},
        "stage_dates": {},
        "substeps": {"备案": {"供电局申请": STATUS_DONE, "网上申报": STATUS_TODO}},
        "substep_dates": {},
    }
    normalize_project(p)
    assert "供电局申请" not in p["substeps"]["备案"]
    assert p["substeps"]["备案"]["国网APP申请"] == STATUS_DONE


def test_parse_date_formats():
    assert parse_date("2026-01-15") is not None
    assert parse_date("01/15") is not None  # 补当年
    assert parse_date("") is None
    assert parse_date("garbage") is None


# ── 项目列表展示派生（R5 新增：左侧项目列表 / 概览 / 导出共用） ──

class TestParsePanelWatt:
    def test_extracts_watt_with_suffix(self):
        assert parse_panel_watt("TW700M4-700W") == 700
        assert parse_panel_watt("JKM455M-72HL4-B") is None  # 不带 W 时不强猜

    def test_extracts_watt_from_lowercase(self):
        assert parse_panel_watt("abc-455w") == 455

    def test_handles_invalid(self):
        assert parse_panel_watt("") is None
        assert parse_panel_watt(None) is None
        assert parse_panel_watt(123) is None  # 非字符串
        assert parse_panel_watt("no-number-here") is None


class TestFormatCapacitySummary:
    def test_basic(self):
        assert format_capacity_summary(80, 700, 56.0) == "80×700W=56.00kW"

    def test_kw_two_decimals(self):
        # 总容量始终保留 2 位小数（视觉对齐）
        assert format_capacity_summary(20, 455, 9.1) == "20×455W=9.10kW"

    def test_missing_count_returns_empty(self):
        # 板数缺失时不展示（避免误导）
        assert format_capacity_summary(0, 700, 56.0) == ""
        assert format_capacity_summary("", 700, 56.0) == ""

    def test_missing_unit_watt_returns_empty(self):
        # 单瓦缺失时不展示（避免拿 kw 瞎反推）
        assert format_capacity_summary(80, 0, 56.0) == ""
        assert format_capacity_summary(80, None, 56.0) == ""

    def test_string_inputs_tolerated(self):
        # 容忍 str 类型（来自 dict 反序列化）
        assert format_capacity_summary("80", "700", "56") == "80×700W=56.00kW"


class TestCurrentStageLabel:
    def test_all_todo_returns_first_stage(self):
        stages = {s: STATUS_TODO for s in STAGES}
        assert current_stage_label(stages) == STAGES[0]

    def test_all_done_returns_completed(self):
        stages = {s: STATUS_DONE for s in STAGES}
        assert current_stage_label(stages) == "已完成"

    def test_in_progress_returns_doing_stage(self):
        stages = {s: STATUS_TODO for s in STAGES}
        stages["设计"] = STATUS_DOING
        assert current_stage_label(stages) == "设计"

    def test_empty_returns_unstarted(self):
        assert current_stage_label({}) == "未启动"
