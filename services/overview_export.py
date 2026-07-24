"""
光伏项目全局概览导出 — 移植自 pv_solar_manager.dashboard.overview_report_*

功能：
- generate_overview_html()：现代 dashboard 风格 HTML 概览
- generate_overview_png()：PIL 长图概览（微信可直接看图）
- build_tencent_cells()：腾讯文档 set_range_value 所需 cells JSON
- build_overview_data()：将 Project 列表 + 看板数据构建成通用 projects_data dict

架构：
- 本模块是纯逻辑层，不依赖任何 GUI / QWidget
- projects_data 是统一中间格式，复用 Phase 1 kanban_engine 纯函数
- 所有生成器的输出路径可配置，返回 (bool, str) 元组
"""
import logging
import os
from datetime import datetime
from typing import List, Optional, Dict, Any

from services.kanban_engine import (
    STAGES, STATUS_TODO, STATUS_DOING, STATUS_DONE,
    calc_project_stats, project_card,
)

logger = logging.getLogger(__name__)

# ── Tencent Docs 常量 ──────────────────────────────────────
DETAIL_HEADER_ROW = 6
DETAIL_FIRST_ROW = 7
CLEAR_ROWS = 40


def avg_progress_pct(projects_data: Dict[str, dict]) -> int:
    """项目平均完成度（百分比，0-100），projects_data 为空时返回 0。"""
    if not projects_data:
        return 0
    return int(sum(
        sum(1 for s in STAGES if p.get("stages", {}).get(s) == STATUS_DONE) / len(STAGES)
        for p in projects_data.values()
    ) / len(projects_data) * 100)


# ═══════════════════════════════════════════════════════════
# 数据构建
# ═══════════════════════════════════════════════════════════

def build_overview_data(projects: List, get_kanban_fn=None) -> Dict[str, dict]:
    """将目标 Project 列表 + 看板数据构建成通用 projects_data dict。

    projects_data 格式（与源项目 kanban_model 兼容）：
        {项目名: {
            "stages": {阶段: 状态emoji},
            "stage_dates": {阶段: 日期字符串},
            "substeps": {阶段: {子步骤: 状态emoji}},
            "kw": float,
            "note": str,
        }}

    Args:
        projects: Project 对象列表（带 name/kw/note 属性）
        get_kanban_fn: 可调用 (name) → dict，用于获取看板数据。
                       默认用 kanban_service.get_kanban（延迟导入避免循环引用）

    Returns:
        {项目名: 项目dict}
    """
    if get_kanban_fn is None:
        from services.kanban_service import get_kanban as _gk
        from services.kanban_service import list_all as _list_all
        get_kanban_fn = _gk
        # 批量预取全部看板，消除 N+1（原每项目一次连接+查询，R3）
        all_kb = _list_all()
    else:
        all_kb = None

    result = {}
    for p in projects:
        name = p.name
        # 批量命中直接用；缺失项回退单查（get_kanban 返回默认新结构）
        if all_kb is not None:
            kb = all_kb.get(name) or get_kanban_fn(name)
        else:
            kb = get_kanban_fn(name)
        kb = dict(kb)  # 复制，避免改写污染批量缓存
        kb["kw"] = getattr(p, "kw", 0) or 0
        kb["note"] = getattr(p, "note", "") or ""
        result[name] = kb
    return result


# ═══════════════════════════════════════════════════════════
# HTML 概览生成
# ═══════════════════════════════════════════════════════════

def generate_overview_html(projects_data: dict, output_path: str) -> str:
    """生成全局项目概览 HTML（现代 dashboard 风格）

    Args:
        projects_data: build_overview_data() 的输出
        output_path: 输出 HTML 路径

    Returns:
        输出路径

    Raises:
        IOError: 写入失败时
    """
    total, kw_total, doing, done, waiting = calc_project_stats(projects_data)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    # 整体平均进度
    avg_pct = avg_progress_pct(projects_data)
    ring_offset = 100 - avg_pct

    # 统计卡片
    cards = [
        ("📊", "总计项目", str(total), "linear-gradient(135deg,#4facfe,#378ADD)"),
        ("⚡", "总容量", f"{kw_total:.1f} kW", "linear-gradient(135deg,#7b6cf6,#534AB7)"),
        (STATUS_DOING, "进行中", str(doing), "linear-gradient(135deg,#ffb347,#EF9F27)"),
        (STATUS_DONE, "已完成", str(done), "linear-gradient(135deg,#7ed957,#639922)"),
        ("⏳", "未启动", str(waiting), "linear-gradient(135deg,#b6bcc4,#888780)"),
    ]
    cards_html = "\n".join(
        f'<div class="card" style="background:{grad}">'
        f'  <div class="card-icon">{icon}</div>'
        f'  <div class="card-val">{val}</div>'
        f'  <div class="card-label">{label}</div>'
        f'</div>'
        for icon, label, val, grad in cards
    )

    items_html = [_build_project_item_html(name, p)
                  for name, p in sorted(projects_data.items())]

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>光伏项目全景看板</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{
    font-family: "PingFang SC","Microsoft YaHei","Hiragino Sans GB",sans-serif;
    background: #eef1f5; color: #2c3e50; padding: 24px;
    max-width: 1040px; margin: 0 auto;
  }}
  .banner {{ background: linear-gradient(135deg,#5b6ef5,#378ADD); border-radius: 16px;
    padding: 22px 28px; color: #fff; display: flex; justify-content: space-between;
    align-items: center; box-shadow: 0 8px 24px rgba(55,138,221,0.25); }}
  .banner h1 {{ font-size: 22px; font-weight: 700; margin-bottom: 4px; }}
  .banner .sub {{ font-size: 13px; opacity: 0.85; }}
  .cards {{ display: grid; grid-template-columns: repeat(5,1fr); gap: 12px; margin: 20px 0; }}
  .card {{ border-radius: 14px; padding: 16px 10px; color: #fff; text-align: center;
    box-shadow: 0 4px 12px rgba(0,0,0,0.08); transition: transform 0.15s; }}
  .card:hover {{ transform: translateY(-3px); }}
  .card-icon {{ font-size: 20px; opacity: 0.9; }}
  .card-val {{ font-size: 26px; font-weight: 700; line-height: 1.2; margin-top: 2px; }}
  .card-label {{ font-size: 12px; opacity: 0.92; margin-top: 2px; }}
  .proj {{ background: #fff; border-radius: 14px; padding: 18px 20px; margin-bottom: 14px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.06); }}
  .proj-head {{ display: flex; align-items: center; gap: 12px; justify-content: space-between; }}
  .proj-title {{ flex: 1; min-width: 0; }}
  .proj-name {{ font-size: 17px; font-weight: 700; color: #1f2d3d; }}
  .proj-meta {{ font-size: 12px; color: #8a94a6; margin-top: 3px; }}
  .badge {{ font-size: 12px; padding: 4px 11px; border-radius: 20px; white-space: nowrap; }}
  .badge.done {{ background: #e6f7ec; color: #2b8a3e; }}
  .badge.doing {{ background: #fff4e5; color: #d97706; }}
  .badge.todo {{ background: #f0f0f0; color: #888; }}
  .proj-pct {{ color: #378ADD; white-space: nowrap; }}
  .pct-num {{ font-size: 28px; font-weight: 700; }}
  .pct-sign {{ font-size: 13px; }}
  .timeline {{ display: flex; align-items: flex-start; margin: 14px 0 4px; overflow-x: auto; }}
  .tl-node {{ display: flex; flex-direction: column; align-items: center; width: 62px; flex-shrink: 0; }}
  .tl-dot {{ width: 24px; height: 24px; border-radius: 50%; display: flex; align-items: center;
    justify-content: center; font-size: 12px; font-weight: 700; }}
  .tl-node.done .tl-dot {{ background: #34c759; color: #fff; }}
  .tl-node.doing .tl-dot {{ background: #ff9f0a; color: #fff; animation: pulse 1.4s infinite; }}
  .tl-node.todo .tl-dot {{ background: #fff; border: 2px solid #d9d9d9; color: #bbb; }}
  .tl-label {{ font-size: 11px; color: #7a8597; margin-top: 5px; text-align: center; }}
  .tl-line {{ flex: 1; height: 3px; background: #e3e3e3; border-radius: 2px; margin-top: 11px; min-width: 10px; }}
  .tl-line.done {{ background: #34c759; }}
  @keyframes pulse {{ 0%{{box-shadow:0 0 0 0 rgba(255,159,10,0.5)}}
    70%{{box-shadow:0 0 0 8px rgba(255,159,10,0)}} 100%{{box-shadow:0 0 0 0 rgba(255,159,10,0)}} }}
  .progress {{ height: 8px; background: #eef1f5; border-radius: 4px; overflow: hidden; margin: 6px 0 10px; }}
  .progress-fill {{ height: 100%; background: linear-gradient(90deg,#4facfe,#378ADD); border-radius: 4px; }}
  .action {{ background: #fff8ef; border-left: 3px solid #ff9f0a; padding: 8px 12px;
    border-radius: 0 8px 8px 0; font-size: 13px; color: #8a5a00; margin: 8px 0; }}
  .chips {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }}
  .chip {{ font-size: 11px; padding: 3px 9px; border-radius: 12px; background: #f0f2f5; color: #8a94a6; }}
  .chip.done {{ background: #e6f7ec; color: #2b8a3e; }}
  .note {{ font-size: 12px; color: #8a94a6; margin-top: 8px; }}
  .footer {{ text-align: center; color: #aab; font-size: 12px; margin: 22px 0 4px; }}
  @media print {{ body{{background:#fff;padding:0}} .proj{{break-inside:avoid;box-shadow:none;border:1px solid #eee}}
    .card{{box-shadow:none}} }}
  @media (max-width:640px) {{ .cards{{grid-template-columns:repeat(2,1fr)}} }}
</style>
</head>
<body>
<div class="banner">
  <div>
    <h1>☀️ 光伏项目全景看板</h1>
    <div class="sub">生成时间：{now} · 共 {total} 个项目</div>
  </div>
  <svg class="ring" width="72" height="72" viewBox="0 0 36 36">
    <circle cx="18" cy="18" r="15.9" fill="none" stroke="rgba(255,255,255,0.3)" stroke-width="3"/>
    <circle cx="18" cy="18" r="15.9" fill="none" stroke="#fff" stroke-width="3"
            stroke-linecap="round" stroke-dasharray="100" stroke-dashoffset="{ring_offset}"
            transform="rotate(-90 18 18)"/>
    <text x="18" y="21" text-anchor="middle" fill="#fff" font-size="9" font-weight="700">{avg_pct}%</text>
  </svg>
</div>
<div class="cards">
{cards_html}
</div>
<div class="list">
{''.join(items_html)}
</div>
<div class="footer">光伏项目管理 · 数据导出</div>
</body>
</html>"""

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    return output_path


def _build_project_item_html(name: str, p: dict) -> str:
    """构建单个项目的 HTML 卡片"""
    c = project_card(p)
    stages = p.get("stages", {})
    stage_dates = p.get("stage_dates", {})
    substeps = p.get("substeps", {})

    cur = c["stage"]
    pct = c["pct"]
    all_done = c["all_done"]

    kw = p.get("kw", 0)
    kw_str = f"{kw:.0f} kW" if kw else ""
    meta_parts = [x for x in [kw_str] if x]
    meta_html = " · ".join(meta_parts)

    # 阶段时间线
    tl = []
    for i, s in enumerate(STAGES):
        st = stages.get(s, STATUS_TODO)
        cls = "done" if st == STATUS_DONE else ("doing" if st == STATUS_DOING else "todo")
        mark = "✓" if st == STATUS_DONE else ("●" if st == STATUS_DOING else "")
        tl.append(f'<div class="tl-node {cls}"><div class="tl-dot">{mark}</div><div class="tl-label">{_esc(s)}</div></div>')
        if i < len(STAGES) - 1:
            line_cls = "done" if st == STATUS_DONE else ""
            tl.append(f'<div class="tl-line {line_cls}"></div>')
    timeline_html = "".join(tl)

    # 状态徽章
    if all_done:
        badge = '<span class="badge done">✅ 全部完成</span>'
    elif cur:
        badge = f'<span class="badge doing">🔄 {_esc(cur)}</span>'
    else:
        badge = '<span class="badge todo">⏳ 未启动</span>'

    action = c["action"]

    # 子步骤 chips
    chips = []
    for s in STAGES:
        sub = substeps.get(s, {})
        if sub:
            sd = sum(1 for v in sub.values() if v == STATUS_DONE)
            st = len(sub)
            ccls = "done" if sd == st else ""
            chips.append(f'<span class="chip {ccls}">{_esc(s)} {sd}/{st}</span>')
    chips_html = "".join(chips)

    note = p.get("note", "")

    parts = [
        '<div class="proj">',
        '  <div class="proj-head">',
        '    <div class="proj-title">',
        f'      <div class="proj-name">{_esc(name)}</div>',
        f'      <div class="proj-meta">{_esc(meta_html)}</div>',
        '    </div>',
        f'    {badge}',
        f'    <div class="proj-pct"><span class="pct-num">{pct}</span><span class="pct-sign">%</span></div>',
        '  </div>',
        f'  <div class="timeline">{timeline_html}</div>',
        f'  <div class="progress"><div class="progress-fill" style="width:{pct}%"></div></div>',
        f'  <div class="action">💡 今日行动：{_esc(action)}</div>',
    ]
    if chips_html:
        parts.append(f'  <div class="chips">{chips_html}</div>')
    if note:
        parts.append(f'  <div class="note">📝 备注：{_esc(note)}</div>')
    parts.append('</div>')
    return "\n".join(parts)


def _esc(text: str) -> str:
    """HTML 转义"""
    if not isinstance(text, str):
        text = str(text)
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


# ═══════════════════════════════════════════════════════════
# PNG 概览长图生成
# ═══════════════════════════════════════════════════════════

_PNG_COLORS = {
    "blue": (55, 138, 221),
    "purple": (83, 74, 183),
    "orange": (239, 159, 39),
    "green": (52, 199, 89),
    "gray": (136, 135, 128),
    "dark": (31, 45, 61),
    "meta": (138, 148, 166),
    "bg": (238, 241, 245),
    "card": (255, 255, 255),
    "line": (227, 231, 238),
    "shadow": (205, 210, 218),
    "action_bg": (255, 244, 229),
    "action_fg": (138, 90, 0),
    "chip_done_bg": (230, 247, 236),
    "chip_done_fg": (43, 138, 62),
    "chip_bg": (240, 242, 245),
    "chip_fg": (138, 148, 166),
    "white": (255, 255, 255),
}


def _png_font(size, bold=False):
    """加载中文字体（Pillow）"""
    key = (size, bold)
    cache = getattr(_png_font, "_cache", {})
    if key in cache:
        return cache[key]
    from PIL import ImageFont
    candidates = [
        ("C:/Windows/Fonts/msyhbd.ttc", True),
        ("C:/Windows/Fonts/msyh.ttc", False),
        ("C:/Windows/Fonts/simhei.ttf", False),
        ("C:/Windows/Fonts/simsun.ttc", False),
    ]
    chosen = None
    for path, is_b in candidates:
        if os.path.exists(path) and (bold == is_b or chosen is None):
            chosen = path
            if bold == is_b:
                break
    try:
        f = ImageFont.truetype(chosen, size)
    except Exception:
        from PIL import ImageDraw
        f = ImageFont.load_default()
    cache[key] = f
    _png_font._cache = cache
    return f


def generate_overview_png(projects_data: dict, output_path: str, width: int = 1200) -> str:
    """生成全局项目概览 PNG 长图（现代 dashboard 风格）

    单文件、无分页，微信可直接点开看图。

    Args:
        projects_data: build_overview_data() 的输出
        output_path: 输出 PNG 路径
        width: 画布宽度

    Returns:
        输出路径

    Raises:
        RuntimeError: Pillow 未安装时
        IOError: 写入失败时
    """
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        raise RuntimeError("Pillow 未安装，无法生成 PNG 长图（pip install Pillow）")

    C = _PNG_COLORS
    S = width / 1200.0
    total, kw_total, doing, done, waiting = calc_project_stats(projects_data)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    avg_pct = avg_progress_pct(projects_data)

    F = {
        "banner": _png_font(int(30 * S), True),
        "sub": _png_font(int(16 * S)),
        "ring_small": _png_font(int(13 * S)),
        "ring_big": _png_font(int(24 * S), True),
        "card_val": _png_font(int(34 * S), True),
        "card_label": _png_font(int(15 * S)),
        "name": _png_font(int(24 * S), True),
        "meta": _png_font(int(14 * S)),
        "pct": _png_font(int(32 * S), True),
        "badge": _png_font(int(14 * S)),
        "stage": _png_font(int(12 * S)),
        "action": _png_font(int(15 * S)),
        "chip": _png_font(int(13 * S)),
        "note": _png_font(int(13 * S)),
        "footer": _png_font(int(14 * S)),
    }

    PAD = int(24 * S)
    W = width - 2 * PAD
    BANNER_H = int(124 * S)
    CARD_H = int(100 * S)
    GAP_CARD = int(16 * S)

    # 估计画布高度
    est = int(BANNER_H + 30 * S + CARD_H + 30 * S + len(projects_data) * 320 * S + 80 * S)
    est = max(est, 4000)
    est = min(est, 200000)
    img = Image.new("RGB", (width, est), C["bg"])
    draw = ImageDraw.Draw(img)

    # 顶部渐变横幅
    for i in range(BANNER_H):
        t = i / BANNER_H
        r = int(C["purple"][0] + (C["blue"][0] - C["purple"][0]) * t)
        g = int(C["purple"][1] + (C["blue"][1] - C["purple"][1]) * t)
        b = int(C["purple"][2] + (C["blue"][2] - C["purple"][2]) * t)
        draw.line([(0, i), (width, i)], fill=(r, g, b))

    _png_text(draw, PAD + int(8 * S), int(30 * S), "☀️ 光伏项目全景看板", F["banner"], C["white"])
    _png_text(draw, PAD + int(8 * S), int(70 * S), f"生成时间：{now} · 共 {total} 个项目",
              F["sub"], (207, 224, 245))
    rcx = width - int(92 * S)
    rcy = BANNER_H / 2
    rr = int(42 * S)
    _png_ring(draw, rcx, rcy, rr, avg_pct, (220, 232, 245), C["white"], max(2, int(9 * S)))
    _png_text_center(draw, rcx, rcy - int(22 * S), f"{avg_pct}%", F["ring_big"], C["white"])
    _png_text_center(draw, rcx, rcy + int(16 * S), "整体进度", F["ring_small"], (207, 224, 245))

    # 统计卡
    y = BANNER_H + int(26 * S)
    cards = [
        ("总计项目", str(total), C["blue"]),
        ("总容量", f"{kw_total:.1f} kW", C["purple"]),
        ("进行中", str(doing), C["orange"]),
        ("已完成", str(done), C["green"]),
        ("未启动", str(waiting), C["gray"]),
    ]
    gap = int(12 * S)
    cw = (W - gap * 4) / 5
    for i, (label, val, color) in enumerate(cards):
        cx0 = PAD + i * (cw + gap)
        cx1 = cx0 + cw
        draw.rounded_rectangle([cx0, y, cx1, y + CARD_H], radius=int(14 * S), fill=color)
        _png_text_center(draw, (cx0 + cx1) / 2, y + int(20 * S), val, F["card_val"], C["white"])
        _png_text_center(draw, (cx0 + cx1) / 2, y + int(64 * S), label, F["card_label"], C["white"])

    # 项目卡片
    y = y + CARD_H + int(26 * S)
    for name, p in sorted(projects_data.items()):
        y = _draw_png_card(draw, y, PAD, W, name, p, F, C, S)
        y += GAP_CARD

    # 页脚
    y += int(6 * S)
    _png_text_center(draw, width / 2, y, "光伏项目管理 · 数据导出", F["footer"], C["gray"])

    img = img.crop((0, 0, width, int(y) + int(40 * S)))
    img.save(output_path, "PNG")
    return output_path


def _draw_png_card(draw, top, pad, w, name, p, F, C, S):
    """绘制单个项目 PNG 卡片"""
    inner_x = pad
    inner_w = w
    content_x = inner_x + int(22 * S)
    content_w = inner_w - int(44 * S)
    c = project_card(p)
    stages = p.get("stages", {})
    substeps = p.get("substeps", {})
    pct = c["pct"]

    # 子步骤 chips 排版
    chips = []
    for s in STAGES:
        sub = substeps.get(s, {})
        if sub:
            sd = sum(1 for v in sub.values() if v == STATUS_DONE)
            st = len(sub)
            finished = sd == st
            chips.append((f"{s} {sd}/{st}",
                          C["chip_done_bg"] if finished else C["chip_bg"],
                          C["chip_done_fg"] if finished else C["chip_fg"]))
    chip_layout = []
    cx = content_x
    cy_rel = 0
    if chips:
        for txt, bg, fg in chips:
            from PIL import ImageDraw
            tw = draw.textbbox((0, 0), txt, font=F["chip"])[2] + int(18 * S)
            if cx + tw > content_x + content_w and cx > content_x:
                cx = content_x
                cy_rel += int(36 * S)
            chip_layout.append((cx, cy_rel, txt, bg, fg))
            cx += tw + int(8 * S)
        chips_rows = cy_rel // int(36 * S) + 1
    else:
        chips_rows = 0

    note = p.get("note", "")

    # 估算卡片高度
    iy = top + int(22 * S) + int(72 * S) + int(56 * S) + int(24 * S) + int(56 * S)
    if chips_rows:
        iy += chips_rows * int(36 * S)
    else:
        iy += int(6 * S)
    if note:
        iy += int(22 * S)
    card_bottom = iy + int(22 * S)

    rad = int(16 * S)
    draw.rounded_rectangle([inner_x + int(2 * S), top + int(5 * S),
                            inner_x + inner_w + int(2 * S), card_bottom + int(5 * S)],
                           radius=rad, fill=C["shadow"])
    draw.rounded_rectangle([inner_x, top, inner_x + inner_w, card_bottom],
                           radius=rad, fill=C["card"], outline=C["line"], width=max(1, int(S)))

    iy = top + int(22 * S)
    _png_text(draw, content_x, iy, name, F["name"], C["dark"])
    meta = _pil_meta(p)
    if meta:
        _png_text(draw, content_x, iy + int(32 * S), meta, F["meta"], C["meta"])
    _png_text_right(draw, inner_x + inner_w - int(22 * S), iy, f"{pct}%", F["pct"], C["blue"])

    badge_text, badge_bg, badge_fg = _png_badge(p)
    bw = draw.textbbox((0, 0), badge_text, font=F["badge"])[2] + int(22 * S)
    bh = int(28 * S)
    bx = inner_x + inner_w - int(22 * S) - bw
    by = iy + int(40 * S)
    draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=int(14 * S), fill=badge_bg)
    _png_text_center(draw, bx + bw / 2, by + int(5 * S), badge_text, F["badge"], badge_fg)

    iy += int(72 * S)
    node_w = content_w / len(STAGES)
    cy_dot = iy + int(12 * S)
    dot_r = int(12 * S)
    lw = max(2, int(3 * S))
    for i, s in enumerate(STAGES):
        cxn = content_x + (i + 0.5) * node_w
        st = stages.get(s, STATUS_TODO)
        if st == STATUS_DONE:
            draw.ellipse([cxn - dot_r, cy_dot - dot_r, cxn + dot_r, cy_dot + dot_r], fill=C["green"])
            _png_check(draw, cxn, cy_dot, dot_r, C["white"], width=lw)
        elif st == STATUS_DOING:
            draw.ellipse([cxn - dot_r, cy_dot - dot_r, cxn + dot_r, cy_dot + dot_r], fill=C["orange"])
        else:
            draw.ellipse([cxn - dot_r, cy_dot - dot_r, cxn + dot_r, cy_dot + dot_r], outline=C["line"], width=lw)
        _png_text_center(draw, cxn, cy_dot + int(16 * S), s, F["stage"], C["meta"])
        if i < len(STAGES) - 1:
            x0 = cxn + dot_r
            x1 = cxn + node_w - dot_r
            line_color = C["green"] if stages.get(s) == STATUS_DONE else C["line"]
            draw.line([(x0, cy_dot), (x1, cy_dot)], fill=line_color, width=lw)

    iy += int(56 * S)
    bar_h = int(8 * S)
    draw.rounded_rectangle([content_x, iy, content_x + content_w, iy + bar_h],
                           radius=bar_h // 2, fill=C["line"])
    if pct > 0:
        fw = max(content_w * pct / 100, bar_h)
        draw.rounded_rectangle([content_x, iy, content_x + fw, iy + bar_h],
                               radius=bar_h // 2, fill=C["blue"])

    iy += int(24 * S)
    action = project_card(p)["action"]
    act_h = int(42 * S)
    draw.rounded_rectangle([content_x, iy, content_x + content_w, iy + act_h],
                           radius=int(8 * S), fill=C["action_bg"])
    draw.rectangle([content_x, iy, content_x + int(4 * S), iy + act_h], fill=C["orange"])
    _png_text(draw, content_x + int(16 * S), iy + int(11 * S), f"今日行动：{action}", F["action"], C["action_fg"])

    iy += int(56 * S)
    if chip_layout:
        for (cx0, cy0, txt, bg, fg) in chip_layout:
            cw2 = draw.textbbox((0, 0), txt, font=F["chip"])[2] + int(18 * S)
            draw.rounded_rectangle([cx0, iy + cy0, cx0 + cw2, iy + cy0 + int(28 * S)],
                                   radius=int(14 * S), fill=bg)
            _png_text_center(draw, cx0 + cw2 / 2, iy + cy0 + int(6 * S), txt, F["chip"], fg)

    if note:
        note_y = iy + chips_rows * int(36 * S) if chips_rows else iy + int(6 * S)
        _png_text(draw, content_x, note_y, f"备注：{note}", F["note"], C["meta"])

    return card_bottom


def _pil_meta(p: dict) -> str:
    kw = p.get("kw", 0)
    kw_str = f"{kw:.0f} kW" if kw else ""
    return kw_str


def _png_badge(p: dict):
    c = project_card(p)
    C = _PNG_COLORS
    if c["all_done"]:
        return "全部完成", C["chip_done_bg"], C["chip_done_fg"]
    if c["stage"]:
        return f"进行中：{c['stage']}", C["action_bg"], C["action_fg"]
    return "未启动", C["chip_bg"], C["chip_fg"]


def _png_text(draw, x, y, text, font, fill):
    draw.text((x, y), text, font=font, fill=fill)


def _png_text_center(draw, cx, y, text, font, fill):
    bbox = draw.textbbox((0, 0), text, font=font)
    w = bbox[2] - bbox[0]
    draw.text((cx - w / 2, y), text, font=font, fill=fill)


def _png_text_right(draw, right, y, text, font, fill):
    bbox = draw.textbbox((0, 0), text, font=font)
    w = bbox[2] - bbox[0]
    draw.text((right - w, y), text, font=font, fill=fill)


def _png_ring(draw, cx, cy, r, pct, bg, fg, width):
    bbox = [cx - r, cy - r, cx + r, cy + r]
    draw.ellipse(bbox, outline=bg, width=width)
    if pct > 0:
        draw.arc(bbox, -90, -90 + 360 * pct / 100, fill=fg, width=width)


def _png_check(draw, cx, cy, s, color, width=3):
    draw.line([(cx - s * 0.45, cy - s * 0.02),
               (cx - s * 0.1, cy + s * 0.38),
               (cx + s * 0.5, cy - s * 0.45)],
              fill=color, width=width, joint="curve")


# ═══════════════════════════════════════════════════════════
# 腾讯文档在线表格数据
# ═══════════════════════════════════════════════════════════

def build_tencent_cells(projects_data: dict) -> list:
    """构建腾讯文档 set_range_value 所需的单元格列表。

    输出结构（与源 overview_to_tencent_doc.py 兼容）：
        [{"row": r, "col": c, "value_type": "STRING"/"NUMBER",
          "string_value"/"number_value": val}, ...]

    包含：顶部统计 + 项目明细 + 残留清空。

    Args:
        projects_data: build_overview_data() 的输出

    Returns:
        cells 列表
    """
    total, kw_total, doing, done, waiting = calc_project_stats(projects_data)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    cells = []

    def add(r, c, v, t="STRING"):
        cells.append({
            "row": r, "col": c, "value_type": t,
            "string_value" if t == "STRING" else "number_value": v,
        })

    # 标题 + 更新时间
    add(0, 0, f"光伏项目全局概览（{now}）")
    add(1, 0, f"更新时间：{now}")

    # 统计表头 + 值
    add(3, 0, "项目总数"); add(3, 1, "总容量(kW)")
    add(3, 2, "进行中"); add(3, 3, "已完成"); add(3, 4, "未启动")
    add(4, 0, total, "NUMBER")
    add(4, 1, round(kw_total, 1), "NUMBER")
    add(4, 2, doing, "NUMBER")
    add(4, 3, done, "NUMBER")
    add(4, 4, waiting, "NUMBER")

    # 明细表头
    headers = ["项目名", "当前阶段", "进度%", "装机容量(kW)", "状态"]
    for c, h in enumerate(headers):
        add(DETAIL_HEADER_ROW, c, h)

    # 明细数据
    r = DETAIL_FIRST_ROW
    for name in sorted(projects_data.keys()):
        p = projects_data[name]
        card = project_card(p)
        stage = card.get("stage") or "—"
        pct = card.get("pct") or 0
        kw = p.get("kw", 0) or 0
        status = _status_label(p)
        add(r, 0, name)
        add(r, 1, str(stage))
        add(r, 2, int(round(pct)), "NUMBER")
        add(r, 3, round(kw, 1), "NUMBER")
        add(r, 4, status)
        r += 1

    # 清空历史残留行
    for rr in range(DETAIL_FIRST_ROW + len(projects_data), DETAIL_FIRST_ROW + CLEAR_ROWS):
        for c in range(5):
            add(rr, c, "")
    return cells


def _status_label(p: dict) -> str:
    stages = p.get("stages", {})
    if stages and all(v == STATUS_DONE for v in stages.values()):
        return "已完成"
    if any(v == STATUS_DOING for v in stages.values()):
        return "进行中"
    if stages and any(v != STATUS_TODO for v in stages.values()):
        return "进行中"
    return "未启动"
