"""
光伏项目看板 — 领域纯逻辑引擎（从光伏管理系统 pv_solar_manager 移植）

本模块是「单一事实来源」：所有看板派生数据（当前阶段、今日行动、进度、子步骤计数）
与状态转移逻辑都集中在此，不依赖任何 GUI（tkinter / PySide6）、不弹窗、不落盘。
渲染层（看板 Tab / 概览页 / PDF / HTML / PNG 导出）只负责展示，不再各自重写同一段逻辑。

移植说明：
- 剥离了源项目对 storage_adapter / constants(default_packages) / ui_theme 的耦合，
  仅保留与项目字典本身相关的纯函数，便于在光伏智云（PySide6 + SQLite）中复用与单测。
- normalize_project() 取代源 _apply_kanban_migrations 的存储侧 IO，仅做结构归一化。
"""

from datetime import datetime, date
from typing import Optional

# ── 看板常量 ──────────────────────────
STAGES = ["踏勘", "设计", "备案", "备货", "施工", "并网", "归档"]
STAGE_NOTES = {
    "踏勘": "谁去、资料拍回来了没",
    "设计": "设计图出了没、容量定了没",
    "备案": "网签合同、网上申报、获取备案证、国网APP申请、递交资料、走四可流程",
    "备货": "板子够188了没、发货了没",
    "施工": "施工队在干没、照片拍了没",
    "并网": "装表接入、验收调试、并网发电",
    "归档": "所有资料收齐归档",
}
STAGE_SUBSTEPS = {
    "踏勘": ["现场拍照", "量尺寸", "写踏勘表"],
    "设计": ["初排版", "确认容量", "最终图纸", "过系统"],
    "备案": ["网签合同", "网上申报", "获取备案证", "国网APP申请", "递交资料", "走四可流程"],
    "备货": ["确认数量", "下单采购", "物流跟踪"],
    "施工": ["框架施工", "组件施工", "逆变器施工", "电缆敷设"],
    "并网": ["装表接入", "验收调试", "并网发电"],
    "归档": ["收集资料", "整理装订", "提交归档"],
}
# 子步骤重命名映射（旧名 → 新名），数据迁移时保留状态
_SUBSTEP_RENAME_MAPS: dict[str, dict[str, str]] = {
    "备案": {"供电局申请": "国网APP申请"},
}
# 阶段状态（单一事实来源，杜绝裸 emoji 拼写/比较漂移）
STATUS_TODO = "⬜"      # 未启动
STATUS_DOING = "🔄"     # 进行中
STATUS_DONE = "✅"      # 已完成
STATUS_ORDER = [STATUS_TODO, STATUS_DOING, STATUS_DONE]


# ── 看板渲染派生数据（纯函数，单一事实来源） ──

def find_current_stage(stages: dict) -> Optional[str]:
    """当前阶段：优先进行中(🔄)，否则第一个未启动(⬜)，全完成返回 None"""
    for s in STAGES:
        if stages.get(s) == STATUS_DOING:
            return s
    for s in STAGES:
        if stages.get(s) == STATUS_TODO:
            return s
    return None


def panel_info(proj: dict) -> str:
    """从项目数据提取板子信息字符串（如 " 20×455W"），统一格式单一事实来源"""
    info = proj.get("info", {})
    pw = info.get("panel_power", "")
    pc = info.get("panel_count", "")
    if pw and pc:
        try:
            return f" {int(float(pc))}×{pw}"
        except (ValueError, TypeError):
            pass
    elif pw:
        return f" {pw}W"
    elif pc:
        return f" {pc}块"
    return ""


# ── 项目列表展示派生（纯函数，单一事实来源） ────────────
import re as _re

_PANEL_WATT_RE = _re.compile(r"(\d+)\s*W", _re.IGNORECASE)


def parse_panel_watt(pv_model: str) -> Optional[int]:
    """从组件型号字符串中解析单板瓦数 W（如 "TW700M4-700W" -> 700）。

    解析不到返回 None，由调用方决定回退策略（避免在纯函数里瞎算）。
    """
    if not pv_model:
        return None
    m = _PANEL_WATT_RE.search(str(pv_model))
    return int(m.group(1)) if m else None


def format_capacity_summary(panel_count, unit_watt, total_kw) -> str:
    """拼接"板数×单瓦=总kW"展示串；任一缺失返回空串。

    单一事实来源：左侧项目列表、概览页、导出等共用的展示格式。
    """
    try:
        pc = int(panel_count) if panel_count else 0
    except (TypeError, ValueError):
        pc = 0
    uw = int(unit_watt) if unit_watt else 0
    kw = float(total_kw) if total_kw else 0.0
    if pc <= 0 or uw <= 0:
        return ""
    return f"{pc}×{uw}W={kw:.2f}kW"


def current_stage_label(stages: dict) -> str:
    """项目当前阶段的中文标签（用于项目列表/导出展示）。

    优先级：全完成 → "已完成"；进行中阶段名；首个未启动阶段名；否则 "未启动"。
    与 find_current_stage 互补：find_current_stage 供数据层用，label 专给 UI。
    """
    if not stages:
        return "未启动"
    if all(v == STATUS_DONE for v in stages.values()):
        return "已完成"
    s = find_current_stage(stages)
    return s if s else "未启动"


def count_substeps(sub: dict) -> tuple:
    """返回 (已完成数, 总数)"""
    done = sum(1 for v in sub.values() if v == STATUS_DONE)
    return done, len(sub) if sub else 0


def project_card(p: dict) -> dict:
    """项目卡渲染所需的全部派生数据（单一事实来源）。

    返回结构化 dict，渲染器（tk / PySide6 / PDF / HTML / PNG）只负责展示，
    不再各自重写「今日行动」「进度」「子步骤计数」等逻辑。

    Returns:
        stage: 当前阶段或 None
        first_todo: 当前阶段第一个未完成子步骤或 None
        action: 今日行动文案（不含"今日行动："前缀，由渲染器自加）
        pct / done_count / total / all_done / started
        kw / panel_str / substep_parts / note
    """
    stages = p.get("stages", {})
    stage_dates = p.get("stage_dates", {})
    substeps = p.get("substeps", {})
    substep_dates = p.get("substep_dates", {})

    stage = find_current_stage(stages)
    done_count = sum(1 for s in STAGES if stages.get(s) == STATUS_DONE)
    total = len(STAGES)
    all_done = done_count == total
    started = any(stages.get(s) != STATUS_TODO for s in STAGES)

    # 今日行动（不含前缀，渲染器自加"今日行动："）
    if all_done:
        action = "收集资料 → 整理装订 → 提交归档"
    elif not started:
        # 注：源项目原写为 `elif not stage:`，但全 ⬜ 时 find_current_stage 仍返回首个
        # TODO 阶段（非 None），该分支实为死代码；改为 `not started` 使"未启动"建议真正可达。
        action = "确认踏勘时间，联系业主"
    else:
        if stage is None:
            stage = STAGES[0]
        msg = f"推进【{stage}】"

        # 优先显示当前阶段内最后一个已完成子步骤的日期；
        # 若当前阶段尚无完成子步骤，再回退显示上一阶段完成日期。
        sub = substeps.get(stage, {})
        done_subs = [
            step
            for step in STAGE_SUBSTEPS.get(stage, [])
            if sub.get(step) == STATUS_DONE
        ]
        if done_subs:
            last_step = done_subs[-1]
            step_date_str = substep_dates.get(stage, {}).get(last_step)
            if step_date_str:
                d = parse_date(step_date_str)
                if d:
                    msg += f"（{last_step}已完成 {d.strftime('%Y-%m-%d')}）"
                else:
                    msg += f"（{last_step}已完成）"
            else:
                msg += f"（{last_step}已完成）"
        else:
            if stage is not None:
                prev_idx = STAGES.index(stage) - 1
                if prev_idx >= 0:
                    prev = STAGES[prev_idx]
                    prev_date = stage_dates.get(prev)
                    if prev_date:
                        d = parse_date(prev_date)
                        if d:
                            msg += f"（{prev}已完成 {d.strftime('%Y-%m-%d')}）"

        undone = [k for k, v in sub.items() if v == STATUS_TODO]
        if undone:
            msg += f" → 先做：{undone[0]}"
        action = msg

    # 各阶段子步骤完成度
    substep_parts = []
    for s in STAGES:
        sub = substeps.get(s, {})
        if sub:
            sd, st = count_substeps(sub)
            substep_parts.append(f"{s}({sd}/{st})")

    return {
        "stage": stage,
        "first_todo": next((k for k, v in substeps.get(stage, {}).items()
                            if v == STATUS_TODO), None) if stage else None,
        "action": action,
        "pct": int(done_count / total * 100) if total else 0,
        "done_count": done_count,
        "total": total,
        "all_done": all_done,
        "started": started,
        "kw": p.get("kw", 0),
        "panel_str": panel_info(p),
        "substep_parts": substep_parts,
        "note": p.get("note", ""),
    }


def parse_date(date_str) -> Optional[datetime]:
    """解析日期字符串（支持 %Y-%m-%d 与 %m/%d）"""
    if not date_str:
        return None
    for fmt in ("%Y-%m-%d", "%m/%d"):
        try:
            dt = datetime.strptime(str(date_str), fmt)
            if fmt == "%m/%d":
                dt = dt.replace(year=datetime.now().year)
            return dt
        except (ValueError, TypeError):
            continue
    return None


def build_focus_tips(stages: dict, stage_dates: Optional[dict] = None,
                     substeps: Optional[dict] = None, proj_name: str = "",
                     today: Optional[date] = None) -> list:
    """生成聚焦建议文本（今日关注卡）。

    today 以入参传入（默认 date.today()），保持纯函数可测试。
    """
    if today is None:
        today = date.today()
    tips = []
    current_stage = None
    for s in STAGES:
        if stages.get(s) == STATUS_DOING:
            current_stage = s
            break
    if not current_stage:
        for s in STAGES:
            if stages.get(s) == STATUS_TODO:
                current_stage = s
                break
    started = any(stages.get(s) != STATUS_TODO for s in STAGES)
    if not started:
        tips.append(f"⚠️ {proj_name} 尚未启动，请确认踏勘时间")
        tips.append("   行动：联系业主约踏勘时间")
        return tips
    done_count = sum(1 for s in STAGES if stages.get(s) == STATUS_DONE)
    if done_count == len(STAGES):
        tips.append("✅ 所有阶段已完成，请尽快归档")
        tips.append("   行动：收集资料 → 整理装订 → 提交归档")
        return tips
    if current_stage:
        tips.append(f"🎯 当前阶段：【{current_stage}】")
        if stage_dates and current_stage:
            prev_idx = STAGES.index(current_stage) - 1
            if prev_idx >= 0:
                prev_stage = STAGES[prev_idx]
                prev_date_str = stage_dates.get(prev_stage)
                if prev_date_str:
                    prev_date = parse_date(prev_date_str)
                    if prev_date:
                        days = (today - prev_date.date()).days if isinstance(prev_date, datetime) else (today - prev_date).days
                        if days >= 7:
                            tips.append(f"⚠️ 已卡住 {days} 天（{prev_stage} 完成于 {prev_date_str}）")
                        else:
                            tips.append(f"   已过 {days} 天，{current_stage} 进行中")
        if stages.get(current_stage) == STATUS_DOING and substeps and current_stage in substeps:
            sub = substeps[current_stage]
            done_sub = sum(1 for v in sub.values() if v == STATUS_DONE)
            total_sub = len(sub)
            if done_sub < total_sub:
                undone = [k for k, v in sub.items() if v == STATUS_TODO]
                tips.append(f"   子步骤：{done_sub}/{total_sub} 完成，未完成：{', '.join(undone)}")
                tips.append(f"   ✅ 今天先完成：{undone[0]}")
        else:
            tips.append(f"   行动：点击「{current_stage}」按钮设为 🔄 开始推进")
        next_stage = None
        for s in STAGES:
            if stages.get(s) in (STATUS_TODO, STATUS_DOING):
                next_stage = s
                break
        if next_stage and next_stage != current_stage:
            tips.append(f"📋 后续：搞定「{current_stage}」→ 开始「{next_stage}」")
    return tips


# ── 统计计算 ──────────────────────────────

def calc_project_stats(projects_dict: dict) -> tuple:
    """计算项目统计信息。

    Args:
        projects_dict: dict，key=项目名, value=项目数据
    Returns:
        (total, kw_total, doing, done, waiting)
    """
    projects = list(projects_dict.values())
    total = len(projects)
    kw_total = sum(p.get("kw", 0) for p in projects)
    doing = sum(1 for p in projects if any(v == STATUS_DOING for v in p.get("stages", {}).values()))
    done = sum(1 for p in projects if all(v == STATUS_DONE for v in p.get("stages", {}).values()))
    waiting = total - doing - done
    return total, kw_total, doing, done, waiting


def new_project(name: str = "", today: Optional[str] = None) -> dict:
    """创建新项目数据结构（name 由调用方作为容器 key 管理）"""
    return {
        "kw": 0,
        "stages": {s: STATUS_TODO for s in STAGES},
        "stage_dates": {},
        "substeps": {s: {step: STATUS_TODO for step in STAGE_SUBSTEPS[s]} for s in STAGES},
        "substep_dates": {},
        "note": "",
        "created": today or datetime.now().strftime("%Y-%m-%d"),
    }


# ── 阶段状态转移（纯函数，不依赖 GUI / 存储） ──

def ensure_stage_structure(proj: dict) -> None:
    """懒初始化 proj 的阶段相关结构，保证后续读写安全（仅缺失时补全）。"""
    proj.setdefault("stages", {s: STATUS_TODO for s in STAGES})
    proj.setdefault("stage_dates", {})
    if not proj.get("substeps"):
        proj["substeps"] = {s: {step: STATUS_TODO for step in STAGE_SUBSTEPS[s]} for s in STAGES}
    if not proj.get("substep_dates"):
        proj["substep_dates"] = {}


def apply_stage_toggle(proj: dict, stage: str, today: str) -> None:
    """应用单个阶段的状态转移（调用方已处理交互确认）。

    规则：
    - ⬜ -> 🔄：同时把其它处于 🔄 的阶段重置为 ⬜（保证"仅一个进行中"）
    - 🔄 -> ✅：记录 stage_dates[stage] = today
    - ✅ -> ⬜：回退——清除 stage_dates、该阶段子步骤重置为 ⬜、清除 substep_dates
    """
    ensure_stage_structure(proj)
    current = proj["stages"].get(stage, STATUS_TODO)
    if current == STATUS_TODO:
        for s in STAGES:
            if s != stage and proj["stages"].get(s) == STATUS_DOING:
                proj["stages"][s] = STATUS_TODO
        proj["stages"][stage] = STATUS_DOING
    elif current == STATUS_DOING:
        proj["stages"][stage] = STATUS_DONE
        proj["stage_dates"][stage] = today
    else:  # ✅
        proj["stages"][stage] = STATUS_TODO
        proj["stage_dates"].pop(stage, None)
        for step in proj["substeps"].get(stage, {}):
            proj["substeps"][stage][step] = STATUS_TODO
        proj["substep_dates"].pop(stage, None)


def apply_substep_toggle(proj: dict, stage: str, step_name: str, today: str) -> None:
    """切换单个子步骤的完成状态并记录日期（不处理联动升级，由壳决定）。"""
    ensure_stage_structure(proj)
    if stage not in proj["substeps"]:
        proj["substeps"][stage] = {step: STATUS_TODO for step in STAGE_SUBSTEPS[stage]}
    if stage not in proj["substep_dates"]:
        proj["substep_dates"][stage] = {}
    current = proj["substeps"][stage].get(step_name, STATUS_TODO)
    proj["substeps"][stage][step_name] = STATUS_DONE if current == STATUS_TODO else STATUS_TODO
    if proj["substeps"][stage][step_name] == STATUS_DONE:
        proj["substep_dates"][stage][step_name] = today
    else:
        proj["substep_dates"][stage].pop(step_name, None)


def all_substeps_done(proj: dict, stage: str) -> bool:
    """该阶段是否处于 🔄 且所有子步骤均已 ✅（用于触发联动升级提示）。"""
    ensure_stage_structure(proj)
    sub = proj["substeps"].get(stage, {})
    return proj["stages"].get(stage) == STATUS_DOING and all(v == STATUS_DONE for v in sub.values())


# ── 结构归一化（取代源 _apply_kanban_migrations 的存储 IO） ──

def normalize_project(proj: dict) -> dict:
    """对单个项目字典做看板结构归一化（不触碰存储）。

    - 补全 stages / stage_dates / substeps / substep_dates 默认结构
    - 迁移旧「网签」阶段到「备案」子步骤
    - 保证"仅一个进行中"（多余 🔄 重置为 ⬜）
    - 子步骤名称同步（rename 映射 + done_budget 重分配）
    - 日期格式归一化（%m/%d → %Y-%m-%d）
    返回同一个 proj（原地修改）以便链式使用。
    """
    stages = proj.setdefault("stages", {})
    stage_dates = proj.setdefault("stage_dates", {})
    substeps = proj.setdefault("substeps", {})
    substep_dates = proj.setdefault("substep_dates", {})

    # 迁移旧「网签」阶段到「备案」子步骤
    if "网签" in stages:
        wq_status = stages.pop("网签")
        wq_date = stage_dates.pop("网签", "")
        substeps.pop("网签", None)
        if wq_status == STATUS_DONE:
            if stages.get("备案") != STATUS_DONE:
                stages["备案"] = STATUS_DOING
            substeps.setdefault("备案", {step: STATUS_TODO for step in STAGE_SUBSTEPS["备案"]})
            substeps["备案"]["网签合同"] = STATUS_DONE
            if wq_date:
                stage_dates["备案"] = wq_date
        elif wq_status == STATUS_DOING:
            stages["备案"] = STATUS_DOING
            substeps.setdefault("备案", {step: STATUS_TODO for step in STAGE_SUBSTEPS["备案"]})

    # 仅一个进行中
    first_in_progress = None
    for s in STAGES:
        if stages.get(s) == STATUS_DOING:
            if first_in_progress is None:
                first_in_progress = s
            else:
                stages[s] = STATUS_TODO
    for s in STAGES:
        stages.setdefault(s, STATUS_TODO)
        # 清洗：任何非三态合法值（含 None / 旧枚举 / 脏数据）一律重置为未启动，
        # 否则 None 会让 find_current_stage 返回 None，进而 project_card 在
        # STAGES.index(None) 处崩溃（见 2026-07-20 概览页崩溃）。
        if stages.get(s) not in (STATUS_TODO, STATUS_DOING, STATUS_DONE):
            stages[s] = STATUS_TODO

    # 日期归一化
    for s, d in list(stage_dates.items()):
        if d and "/" in d and len(d) <= 5:
            stage_dates[s] = f"{datetime.now().year}-{d.replace('/', '-')}"
    for s in STAGES:
        substeps.setdefault(s, {step: STATUS_TODO for step in STAGE_SUBSTEPS[s]})

    # 跨阶段搬运（含 rename 映射）
    global_key_to_stage: dict[str, str] = {}
    for s in STAGES:
        rename_map = _SUBSTEP_RENAME_MAPS.get(s, {})
        for step in STAGE_SUBSTEPS[s]:
            global_key_to_stage[step] = s
            for old_name, new_name in rename_map.items():
                if new_name == step:
                    global_key_to_stage[old_name] = s

    cross_moves = []
    for s in STAGES:
        old = substeps.get(s, {})
        rename_map = _SUBSTEP_RENAME_MAPS.get(s, {})
        for step, status in old.items():
            mapped = rename_map.get(step, step)
            target_stage = global_key_to_stage.get(mapped)
            if target_stage and target_stage != s:
                cross_moves.append((s, step, status, target_stage))
    for from_stage, key, status, to_stage in cross_moves:
        del substeps[from_stage][key]
        substeps.setdefault(to_stage, {})[key] = status

    # 各阶段内部同步（rename + done_budget 重分配）
    for s in STAGES:
        old = substeps.get(s, {})
        new_keys = set(STAGE_SUBSTEPS[s])
        if set(old.keys()) == new_keys:
            continue
        new_sub = {step: STATUS_TODO for step in STAGE_SUBSTEPS[s]}
        rename_map = _SUBSTEP_RENAME_MAPS.get(s, {})
        done_budget = 0
        for step, status in old.items():
            mapped = rename_map.get(step, step)
            if mapped in new_sub:
                new_sub[mapped] = status
            elif status == STATUS_DONE:
                done_budget += 1
        for step in STAGE_SUBSTEPS[s]:
            if done_budget <= 0:
                break
            if new_sub[step] == STATUS_TODO:
                new_sub[step] = STATUS_DONE
                done_budget -= 1
        substeps[s] = new_sub

    # 同步 substep_dates 顶层结构
    for s in STAGES:
        substep_dates.setdefault(s, {})
    for s in list(substep_dates.keys()):
        if s not in STAGES:
            del substep_dates[s]

    return proj
