"""
项目看板 Tab — 光伏智云（PySide6 重构自光伏管理系统 pv_solar_manager.dashboard）

架构：
- 数据层：services.kanban_service（SQLite 持久化）/ services.kanban_engine（纯逻辑，单一事实来源）
- UI 层：本文件，仅负责展示与交互，不重写任何看板派生逻辑
- 绑定目标全局当前项目（BaseTab.set_project 契约），零脆弱耦合

布局（v6 - 按截图标注+阶段进度表）：顶部 header + 左右分栏
┌────────────────────────────────────────────────────────────────┐
│  [项目信息]  — 蓝色 header 大卡：项目名 / 状态 / 今日行动 / 进度条 │
├──────────────────────┬──────────────────────────────────────────┤
│  [完成信息]          │                                          │
│  整体% / 当前阶段    │  [阶段进度表]  — 全部7个阶段一览            │
│  已进行天数          │   每行：[☐阶段名 日期] | [☐子步骤 ...]     │
│ ─────────────────── │   参考 screenshot-1 的表格风格              │
│  [今日任务]          │                                          │
│  今天要做的几件事     │                                          │
│ ─────────────────── │                                          │
│  [进行中项目汇总]    │                                          │
│  所有🔄项目的待办     │                                          │
├──────────────────────┴──────────────────────────────────────────┤
│  [底部栏] — 📊 项目汇总 / 🔌 并网文档 / 🔄 刷新 / 全局统计条     │
└────────────────────────────────────────────────────────────────┘

交互：
- 阶段 checkbox 三态 ⬜ → 🔄 → ✅ → ⬜；✅ 回退到 ⬜ 弹确认
- 子步骤 CheckBox 勾选即 ✅；阶段处于 🔄 且子步骤全完成，提示升级为 ✅
"""
from __future__ import annotations

import datetime
from typing import Dict, Optional, List, Tuple

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QProgressBar, QScrollArea, QCheckBox, QMessageBox, QSizePolicy,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont

from tabs.base_tab import BaseTab, resolve_initial_projects
from services.kanban_engine import (
    STAGES, STAGE_SUBSTEPS, STAGE_NOTES,
    STATUS_TODO, STATUS_DOING, STATUS_DONE,
    project_card, build_focus_tips, calc_project_stats,
    apply_stage_toggle, apply_substep_toggle, all_substeps_done,
)
from services.kanban_service import get_kanban, save_kanban, list_all, new_project
from event_bus import EventBus


# ── 配色 ─────────────────
PRIMARY = "#0969da"
PRIMARY_HOVER = "#0550ae"
HERO_BG = "#0969da"
CARD_BG = "#ffffff"
CARD_BORDER = "#d0d7de"
CARD_HEADER_BG = "#f6f8fa"
ACCENT = "#0969da"
STATUS_COLORS = {
    STATUS_TODO: {"bg": "#f3f4f6", "text": "#9e9e9e", "left": "#d1d5db", "label": "未启动"},
    STATUS_DOING: {"bg": "#fff7ed", "text": "#d97706", "left": "#d97706", "label": "进行中"},
    STATUS_DONE: {"bg": "#f0fdf4", "text": "#1a7f37", "left": "#1a7f37", "label": "已完成"},
}

_FONT = "Microsoft YaHei"


def _today() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d")


# ════════════════════════════════════════════════════════════════════
# KanbanTab — 看板主类（v6 全阶段进度表）
# ════════════════════════════════════════════════════════════════════
class KanbanTab(BaseTab):
    """项目看板 Tab — v6 左右分栏：左列3卡 + 右列全阶段进度表"""

    def __init__(self, parent=None):
        self._kanban: Optional[dict] = None
        self._busy = False
        # 缓存项目列表
        self._cached_projects: list = resolve_initial_projects(parent)
        super().__init__(parent=parent)
        EventBus.instance().projects_updated.connect(self._on_projects_updated)

    def _on_projects_updated(self, projects: list):
        self._cached_projects = projects

    # ── 构建 UI ─────────────────────────────

    def init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # 1. 顶部：项目信息（蓝色 hero 大卡）
        root.addWidget(self._build_hero_card())

        # 2. 中间：左右分栏
        main_splitter = QWidget()
        main_lo = QHBoxLayout(main_splitter)
        main_lo.setContentsMargins(0, 0, 0, 0)
        main_lo.setSpacing(8)

        # 左列（窄）：完成信息 + 今日任务 + 进行中项目汇总
        left_panel = QWidget()
        left_panel.setFixedWidth(300)
        left_panel.setMinimumWidth(240)
        left_vbox = QVBoxLayout(left_panel)
        left_vbox.setContentsMargins(0, 0, 0, 0)
        left_vbox.setSpacing(8)
        left_vbox.addWidget(self._build_completion_card())
        left_vbox.addWidget(self._build_today_card())
        left_vbox.addWidget(self._build_active_projects_card(), 1)
        main_lo.addWidget(left_panel)

        # 右列（宽）：全阶段进度表
        self._stage_table_frame = self._build_stage_table_frame()
        main_lo.addWidget(self._stage_table_frame, 1)

        root.addWidget(main_splitter, 1)

        # 3. 底部栏：操作 + 全局统计
        root.addLayout(self._build_bottom_bar())

    # ── 顶部 Hero 卡 ─────────────────────

    def _build_hero_card(self) -> QFrame:
        """顶部：项目信息大卡（蓝色背景 + 进度条）。"""
        card = QFrame()
        card.setObjectName("heroCard")
        card.setStyleSheet(
            f"QFrame#heroCard{{background:{HERO_BG};border:none;border-radius:10px;}}"
        )
        card.setMinimumHeight(90)
        lo = QVBoxLayout(card)
        lo.setContentsMargins(20, 14, 20, 14)
        lo.setSpacing(8)

        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        self.hero_title = QLabel("未选择项目")
        self.hero_title.setFont(QFont(_FONT, 18, QFont.Bold))
        self.hero_title.setStyleSheet("color:white;background:transparent;border:none;")
        title_row.addWidget(self.hero_title)
        self.hero_kw = QLabel("")
        self.hero_kw.setFont(QFont(_FONT, 13, QFont.Bold))
        self.hero_kw.setStyleSheet(
            "color:rgba(255,255,255,0.9);background:rgba(255,255,255,0.15);"
            "padding:2px 10px;border-radius:10px;border:none;"
        )
        title_row.addWidget(self.hero_kw)
        # 红线区：光伏板容量 ✖️ 板子数量
        self.hero_panel = QLabel("")
        self.hero_panel.setFont(QFont(_FONT, 12))
        self.hero_panel.setStyleSheet(
            "color:rgba(255,255,255,0.85);background:transparent;border:none;"
        )
        title_row.addWidget(self.hero_panel)
        title_row.addStretch(1)
        self.hero_status_pill = QLabel("未启动")
        self.hero_status_pill.setStyleSheet(
            "QLabel{padding:4px 14px;border-radius:12px;font-size:12px;"
            "font-weight:bold;background:white;color:#57606a;border:none;}"
        )
        title_row.addWidget(self.hero_status_pill)
        lo.addLayout(title_row)

        action_row = QHBoxLayout()
        action_row.setSpacing(12)
        self.hero_action = QLabel("请在顶部选择项目以查看看板")
        self.hero_action.setFont(QFont(_FONT, 12))
        self.hero_action.setStyleSheet("color:rgba(255,255,255,0.9);background:transparent;border:none;")
        self.hero_action.setWordWrap(True)
        action_row.addWidget(self.hero_action, 1)

        self.hero_progress_bar = QProgressBar()
        self.hero_progress_bar.setFixedHeight(10)
        self.hero_progress_bar.setFixedWidth(180)
        self.hero_progress_bar.setTextVisible(False)
        self.hero_progress_bar.setStyleSheet(
            f"QProgressBar{{background:rgba(255,255,255,0.25);border:none;"
            f"border-radius:5px;}}"
            f"QProgressBar::chunk{{background:white;border-radius:5px;}}"
        )
        action_row.addWidget(self.hero_progress_bar)

        self.hero_pct = QLabel("0%")
        self.hero_pct.setFont(QFont(_FONT, 13, QFont.Bold))
        self.hero_pct.setStyleSheet("color:white;background:transparent;border:none;")
        self.hero_pct.setAlignment(Qt.AlignRight)
        self.hero_pct.setFixedWidth(50)
        action_row.addWidget(self.hero_pct)
        lo.addLayout(action_row)

        return card

    # ── 左列卡片 ──────────────────────────

    def _build_completion_card(self) -> QFrame:
        """左列上卡：完成信息。"""
        card = QFrame()
        card.setObjectName("completionCard")
        card.setStyleSheet(
            f"QFrame#completionCard{{background:{CARD_BG};border:1px solid {CARD_BORDER};"
            f"border-radius:8px;}}"
        )
        lo = QVBoxLayout(card)
        lo.setContentsMargins(14, 12, 14, 12)
        lo.setSpacing(6)

        lbl_title = QLabel("完成信息")
        lbl_title.setFont(QFont(_FONT, 13, QFont.Bold))
        lbl_title.setStyleSheet(f"color:{ACCENT};border:none;background:transparent;")
        lo.addWidget(lbl_title)

        self.completion_label = QLabel("—")
        self.completion_label.setFont(QFont(_FONT, 12))
        self.completion_label.setStyleSheet("color:#1f2937;border:none;background:transparent;")
        self.completion_label.setWordWrap(True)
        lo.addWidget(self.completion_label)
        return card

    def _build_today_card(self) -> QFrame:
        """左列中卡：今日任务。"""
        card = QFrame()
        card.setObjectName("todayCard")
        card.setStyleSheet(
            f"QFrame#todayCard{{background:{CARD_BG};border:1px solid {CARD_BORDER};"
            f"border-radius:8px;}}"
        )
        lo = QVBoxLayout(card)
        lo.setContentsMargins(14, 12, 14, 12)
        lo.setSpacing(6)

        lbl_title = QLabel("今日任务")
        lbl_title.setFont(QFont(_FONT, 13, QFont.Bold))
        lbl_title.setStyleSheet(f"color:{ACCENT};border:none;background:transparent;")
        lo.addWidget(lbl_title)

        self.today_label = QLabel("—")
        self.today_label.setFont(QFont(_FONT, 12))
        self.today_label.setStyleSheet("color:#1f2937;border:none;background:transparent;")
        self.today_label.setWordWrap(True)
        lo.addWidget(self.today_label)
        return card

    def _build_active_projects_card(self) -> QFrame:
        """左列下卡：所有进行中项目的待办事项汇总。"""
        card = QFrame()
        card.setObjectName("activeProjectsCard")
        card.setStyleSheet(
            f"QFrame#activeProjectsCard{{background:{CARD_BG};border:1px solid {CARD_BORDER};"
            f"border-radius:8px;}}"
        )
        lo = QVBoxLayout(card)
        lo.setContentsMargins(14, 12, 14, 12)
        lo.setSpacing(6)

        lbl_title = QLabel("进行中项目")
        lbl_title.setFont(QFont(_FONT, 13, QFont.Bold))
        lbl_title.setStyleSheet(f"color:{ACCENT};border:none;background:transparent;")
        lo.addWidget(lbl_title)

        # 可滚动区域
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea{background:transparent;border:none;}")

        self.active_projects_container = QWidget()
        self.active_projects_container.setStyleSheet("background:transparent;")
        self.active_projects_layout = QVBoxLayout(self.active_projects_container)
        self.active_projects_layout.setContentsMargins(0, 0, 0, 0)
        self.active_projects_layout.setSpacing(8)

        # 占位提示
        self.active_projects_placeholder = QLabel("暂无进行中的项目")
        self.active_projects_placeholder.setStyleSheet("color:#9e9e9e;font-size:12px;border:none;background:transparent;")
        self.active_projects_layout.insertWidget(0, self.active_projects_placeholder)

        scroll.setWidget(self.active_projects_container)
        lo.addWidget(scroll, 1)
        return card

    # ── 右列：全阶段进度表 ─────────────────

    def _build_stage_table_frame(self) -> QFrame:
        """右侧大区：全部7个阶段的进度一览表。
        
        布局参考截图2（阶段进度）：
        - 标题行：「阶段进度」标题
        - 每行一个阶段：
          - 左侧：[☐checkbox] 阶段名  日期标签
          - 右侧：该阶段的子步骤 checkbox 横排
        """
        frame = QFrame()
        frame.setObjectName("stageTableCard")
        frame.setStyleSheet(
            f"QFrame#stageTableCard{{background:{CARD_BG};border:1px solid {CARD_BORDER};"
            f"border-radius:8px;}}"
        )
        outer = QVBoxLayout(frame)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.setSpacing(0)

        # 标题行
        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        self.table_title = QLabel("阶段进度")
        self.table_title.setFont(QFont(_FONT, 14, QFont.Bold))
        self.table_title.setStyleSheet(f"color:{ACCENT};border:none;background:transparent;")
        title_row.addWidget(self.table_title)
        title_row.addStretch(1)
        outer.addLayout(title_row)
        outer.addSpacing(4)

        # 分隔线
        sep_top = QFrame()
        sep_top.setFrameShape(QFrame.HLine)
        sep_top.setStyleSheet(f"color:{CARD_BORDER};")
        outer.addWidget(sep_top)
        outer.addSpacing(6)

        # 滚动区域容纳所有阶段行
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea{background:transparent;border:none;}")

        self.stage_table_container = QWidget()
        self.stage_table_container.setObjectName("stageTableContainer")
        self.stage_table_container.setStyleSheet("QWidget#stageTableContainer{background:transparent;}")
        self.stage_table_layout = QVBoxLayout(self.stage_table_container)
        self.stage_table_layout.setContentsMargins(0, 0, 0, 0)
        self.stage_table_layout.setSpacing(6)

        scroll.setWidget(self.stage_table_container)
        outer.addWidget(scroll, 1)

        # ── 总进度条（红线区域）─
        self._build_total_progress_bar(outer)

        return frame

    def _build_total_progress_bar(self, outer_layout: QVBoxLayout):
        """阶段进度表底部：总进度条（参考图1样式：绿色条 + "总进度 2/7 (28%)"）。"""
        # 分隔线
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet(f"color:{CARD_BORDER};max-height:1px;")
        outer_layout.addWidget(sep)
        outer_layout.addSpacing(8)

        progress_row = QHBoxLayout()
        progress_row.setContentsMargins(4, 0, 4, 0)
        progress_row.setSpacing(12)

        # 绿色进度条
        self.total_progress_bar = QProgressBar()
        self.total_progress_bar.setFixedHeight(22)
        self.total_progress_bar.setTextVisible(False)
        self.total_progress_bar.setStyleSheet(
            f"QProgressBar{{background:#e5e7eb;border:none;border-radius:11px;}}"
            f"QProgressBar::chunk{{background:#16a34a;border-radius:11px;}}"
        )
        progress_row.addWidget(self.total_progress_bar, 1)

        # 文字标签："总进度 2/7 (28%)"
        self.total_progress_label = QLabel("—")
        self.total_progress_label.setFont(QFont(_FONT, 12, QFont.Bold))
        self.total_progress_label.setStyleSheet(
            "color:#374151;border:none;background:transparent;"
        )
        self.total_progress_label.setMinimumWidth(120)
        progress_row.addWidget(self.total_progress_label)

        outer_layout.addLayout(progress_row)
        outer_layout.addSpacing(4)

    # ── 底部栏 ─────────────────────────

    def _build_bottom_bar(self) -> QHBoxLayout:
        """底部：全局统计 + 操作按钮。"""
        bottom = QHBoxLayout()
        bottom.setSpacing(8)

        self.bottom_stat = QLabel("")
        self.bottom_stat.setStyleSheet("color:#6b7280;font-size:11px;")
        bottom.addWidget(self.bottom_stat)
        bottom.addStretch(1)

        bottom.addWidget(self._mk_btn("📊 项目汇总",
            lambda: EventBus.instance().export_requested.emit('projects_excel')))
        bottom.addWidget(self._mk_btn("🔌 并网文档",
            lambda: EventBus.instance().export_requested.emit('grid_docs')))

        btn_refresh = QPushButton("🔄 刷新")
        btn_refresh.setMinimumHeight(28)
        btn_refresh.setStyleSheet(
            f"QPushButton{{background:{PRIMARY};color:white;"
            f"border:none;border-radius:6px;padding:4px 14px;"
            f"font-size:12px;font-weight:600;}}"
            f"QPushButton:hover{{background:{PRIMARY_HOVER};}}"
        )
        btn_refresh.clicked.connect(self._on_refresh)
        bottom.addWidget(btn_refresh)
        return bottom

    def _mk_btn(self, text: str, slot) -> QPushButton:
        btn = QPushButton(text)
        btn.setMinimumHeight(28)
        btn.setStyleSheet(
            f"QPushButton{{background:#ffffff;color:{ACCENT};"
            f"border:1px solid {CARD_BORDER};border-radius:6px;padding:4px 12px;"
            f"font-size:11px;font-weight:600;}}"
            f"QPushButton:hover{{background:#f6f8fa;border-color:{PRIMARY};}}"
        )
        btn.clicked.connect(slot)
        return btn

    # ── 交互 ─────────────────────────────

    def _on_refresh(self):
        self.load_data()

    def _toggle_stage(self, stage: str):
        if self._kanban is None or self._busy:
            return
        current = self._kanban["stages"].get(stage, STATUS_TODO)
        if current == STATUS_DONE:
            if QMessageBox.question(
                self, "确认回退",
                f"将「{stage}」回退为未开始，该阶段子步骤也会重置为未完成？",
                QMessageBox.Yes | QMessageBox.No,
            ) != QMessageBox.Yes:
                return
        self._busy = True
        try:
            apply_stage_toggle(self._kanban, stage, _today())
        finally:
            self._busy = False
        self._after_change()

    def _toggle_substep(self, stage: str, step: str):
        if self._kanban is None or self._busy:
            return
        self._busy = True
        try:
            apply_substep_toggle(self._kanban, stage, step, _today())
            if stage != "归档" and all_substeps_done(self._kanban, stage):
                if QMessageBox.question(
                    self, "阶段完成",
                    f"〖{stage}〗所有子步骤已标记完成！\n是否将阶段状态标记为 ✅（完成）？",
                    QMessageBox.Yes | QMessageBox.No,
                ) == QMessageBox.Yes:
                    apply_stage_toggle(self._kanban, stage, _today())
        finally:
            self._busy = False
        self._after_change()

    def _after_change(self):
        if self.project is not None and self._kanban is not None:
            save_kanban(self.project.name, self._kanban)
        self._refresh_all()
        EventBus.instance().status_message.emit("看板已保存", 2000)

    # ── 数据接口 ─────────────────────────

    def load_data(self):
        proj = self.project
        if proj is not None:
            self._kanban = get_kanban(proj.name)
        else:
            self._kanban = None
        self._refresh_all()

    def save_data(self):
        if self.project is not None and self._kanban is not None:
            save_kanban(self.project.name, self._kanban)

    def clear(self):
        self._kanban = None
        self._refresh_all()

    # ── 刷新 ─────────────────────────────

    def _refresh_all(self):
        self._refresh_hero()
        self._refresh_completion()
        self._refresh_today()
        self._refresh_stage_table()
        self._refresh_active_projects()
        self._refresh_stats()

    def _refresh_hero(self):
        """刷新顶部 Hero 信息卡。"""
        proj = self.project
        if proj is None or self._kanban is None:
            self.hero_title.setText("未选择项目")
            self.hero_kw.setText("")
            self.hero_panel.setText("")
            self.hero_status_pill.setText("未启动")
            self.hero_status_pill.setStyleSheet(
                "QLabel{padding:4px 14px;border-radius:12px;font-size:12px;"
                "font-weight:bold;background:white;color:#57606a;border:none;}"
            )
            self.hero_action.setText("请在顶部选择项目以查看看板")
            self.hero_progress_bar.setValue(0)
            self.hero_pct.setText("0%")
            return
        card = project_card(self._kanban)
        self.hero_title.setText(proj.name)
        self.hero_kw.setText(f"{proj.kw:.0f} kW" if proj.kw else "")
        # 光伏板容量 ✖️ 板子数量
        pw = getattr(proj.tankan, 'panel_power', 0) or 0
        cnt = getattr(proj.tankan, 'panel_count', 0) or getattr(proj.tankan, 'calc_panel_count', 0) or 0
        if pw and cnt:
            self.hero_panel.setText(f"{pw}W ✖ {cnt}片")
        elif pw:
            self.hero_panel.setText(f"{pw}W")
        elif cnt:
            self.hero_panel.setText(f"{cnt}片")
        else:
            self.hero_panel.setText("")
        if card["all_done"]:
            pill_status = STATUS_DONE
        elif card["started"]:
            pill_status = STATUS_DOING
        else:
            pill_status = STATUS_TODO
        sc = STATUS_COLORS[pill_status]
        self.hero_status_pill.setText(sc["label"])
        self.hero_status_pill.setStyleSheet(
            "QLabel{padding:4px 14px;border-radius:12px;font-size:12px;"
            f"font-weight:bold;background:white;color:{sc['text']};border:none;}}"
        )
        self.hero_action.setText(card["action"])
        self.hero_progress_bar.setValue(card["pct"])
        self.hero_pct.setText(f"{card['pct']}%")

    def _refresh_completion(self):
        """刷新左列上卡：完成信息。"""
        proj = self.project
        if proj is None or self._kanban is None:
            self.completion_label.setText("—")
            return
        card = project_card(self._kanban)
        lines = []
        lines.append(f"整体进度：{card['pct']}%  ({card['done_count']}/{card['total']} 阶段)")
        if card["stage"]:
            lines.append(f"当前阶段：{card['stage']}")
        else:
            lines.append("当前阶段：—")
        try:
            from datetime import date as _date
            today = _date.today()
            for st in STAGES:
                date_str = self._kanban.get("stage_dates", {}).get(st, "")
                if date_str and self._kanban["stages"].get(st) == STATUS_DOING:
                    from datetime import datetime as _dt
                    dt = _dt.strptime(date_str, "%Y-%m-%d").date()
                    days = (today - dt).days
                    lines.append(f"已进行 {days} 天")
                    break
        except (ValueError, TypeError):
            pass
        self.completion_label.setText("\n".join(lines))

    def _refresh_today(self):
        """刷新左列中卡：今日任务。"""
        proj = self.project
        if proj is None or self._kanban is None:
            self.today_label.setText("—")
            return
        tips = build_focus_tips(
            self._kanban["stages"],
            self._kanban.get("stage_dates"),
            self._kanban.get("substeps"),
            proj_name=proj.name,
        )
        if tips:
            self.today_label.setText("\n".join(tips[:6]))
        else:
            self.today_label.setText("暂无今日任务")

    # ── 全阶段进度表渲染 ──────────────────

    def _refresh_stage_table(self):
        """渲染右侧全阶段进度表（截图2风格：每行=阶段+子步骤横排）。"""
        # 清空旧内容（保留末尾 stretch）
        self._clear_layout(self.stage_table_layout)

        kb = self._kanban

        for idx, stage in enumerate(STAGES):
            status = kb["stages"].get(stage, STATUS_TODO) if kb else STATUS_TODO
            subs = kb["substeps"].get(stage, {}) if kb else {}
            stage_date = kb.get("stage_dates", {}).get(stage, "") if kb else ""
            sc = STATUS_COLORS.get(status, STATUS_COLORS[STATUS_TODO])

            # 阶段行容器
            row_widget = QFrame()
            row_widget.setObjectName(f"stageRow_{idx}")

            # 行背景：已完成浅绿 / 进行中浅橙 / 未启动透明交替
            row_bg = sc["bg"] if status == STATUS_DONE else (
                "#fffbeb" if status == STATUS_DOING else
                ("#f8f9fa" if idx % 2 else CARD_BG)
            )
            row_border = f"1px solid {sc['left']}" if status == STATUS_DOING else f"1px solid {CARD_BORDER}"

            row_widget.setStyleSheet(
                f"QFrame#{row_widget.objectName()}{{"
                f"background:{row_bg};border:{row_border};"
                f"border-radius:6px;margin:2px 0;}}"
            )

            row_lo = QHBoxLayout(row_widget)
            row_lo.setContentsMargins(10, 6, 10, 6)
            row_lo.setSpacing(12)

            # === 左半：阶段 checkbox + 名称 + 日期 ===
            stage_cb = QCheckBox()
            stage_cb.setFixedSize(18, 18)
            is_done = (status == STATUS_DONE)
            is_doing = (status == STATUS_DOING)
            stage_cb.blockSignals(True)
            stage_cb.setChecked(is_done)
            stage_cb.blockSignals(False)
            # 未启动时禁用子步骤但允许点击阶段进入🔄
            if status == STATUS_DONE:
                stage_cb.setStyleSheet(
                    f"QCheckBox::indicator{{width:18px;height:18px;border-radius:4px;"
                    f"border:2px solid {sc['left']};background:{sc['bg']};}}"
                    f"QCheckBox::indicator:checked{{image:none;"
                    f"border:2px solid {sc['left']};background:{sc['left']};}}"
                )
            elif is_doing:
                stage_cb.setStyleSheet(
                    f"QCheckBox::indicator{{width:18px;height:18px;border-radius:4px;"
                    f"border:2px solid {sc['left']};background:{sc['bg']};}}"
                )
            else:
                stage_cb.setStyleSheet(
                    "QCheckBox::indicator{width:18px;height:18px;border-radius:4px;"
                    "border:2px solid #d1d5db;background:#f3f4f6;}"
                )
            stage_cb.clicked.connect(lambda checked, s=stage: self._toggle_stage(s))
            row_lo.addWidget(stage_cb)

            # 阶段名
            name_font_w = QFont.Bold if (is_doing or is_done) else QFont.Normal
            stage_name_lbl = QLabel(stage)
            stage_name_lbl.setFont(QFont(_FONT, 12, name_font_w))
            stage_name_lbl.setStyleSheet(f"color:{sc['text'] if status!=STATUS_TODO else '#1f2937'};"
                                       f"border:none;background:transparent;font-weight:600;" if is_doing else
                                       f"color:#1f2937;border:none;background:transparent;")
            stage_name_lbl.setFixedWidth(50)
            row_lo.addWidget(stage_name_lbl)

            # 日期标签
            if stage_date:
                date_lbl = QLabel(stage_date)
                date_lbl.setStyleSheet(f"color:{sc['text']};font-size:11px;border:none;background:transparent;")
                row_lo.addWidget(date_lbl)
            else:
                row_lo.addSpacing(40)

            # 分隔线（左|右）
            splitter_lbl = QFrame()
            splitter_lbl.setFrameShape(QFrame.VLine)
            splitter_lbl.setStyleSheet(f"color:{CARD_BORDER};")
            splitter_lbl.setFixedHeight(24)
            row_lo.addWidget(splitter_lbl)

            # === 右半：子步骤独立按钮（圆角标签式）===
            sub_steps_flow = QWidget()
            sub_steps_flow.setStyleSheet("background:transparent;")
            sub_flow_lo = QHBoxLayout(sub_steps_flow)
            sub_flow_lo.setContentsMargins(0, 0, 0, 0)
            sub_flow_lo.setSpacing(6)

            for sub_step in STAGE_SUBSTEPS[stage]:
                sub_st = subs.get(sub_step, STATUS_TODO)
                sub_done = (sub_st == STATUS_DONE)

                # 用独立按钮替代 checkbox，视觉分离清晰
                btn = QPushButton(sub_step)
                btn.setFont(QFont(_FONT, 10))
                btn.setCursor(Qt.PointingHandCursor)

                if sub_done:
                    btn.setStyleSheet(
                        f"QPushButton{{"
                        f"background:{sc['bg']};border:1px solid {sc['left']};"
                        f"border-radius:4px;padding:3px 10px;"
                        f"color:{sc['text']};font-weight:600;}}"
                        f"QPushButton:hover{{background:#dcfce7;border-color:#16a34a;}}"
                    )
                elif status == STATUS_TODO:
                    btn.setStyleSheet(
                        "QPushButton{"
                        "background:#f9fafb;border:1px solid #e5e7eb;"
                        "border-radius:4px;padding:3px 10px;"
                        "color:#9ca3af;font-weight:500;}"
                    )
                    btn.setEnabled(False)
                else:
                    btn.setStyleSheet(
                        "QPushButton{"
                        "background:white;border:1px solid #d1d5db;"
                        "border-radius:4px;padding:3px 10px;"
                        "color:#374151;font-weight:500;}"
                        "QPushButton:hover{"
                        "background:#f0fdf4;border-color:#16a34a;color:#166534;}"
                    )
                    btn.clicked.connect(
                        lambda _checked, s=stage, ss=sub_step: self._toggle_substep(s, ss)
                    )

                sub_flow_lo.addWidget(btn)

            row_lo.addWidget(sub_steps_flow, 1)

            # 让每行垂直可拉伸，填满可用空间
            row_widget.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)

            self.stage_table_layout.addWidget(row_widget)

        # 刷新总进度条（红线区域）
        self._refresh_total_progress_bar()

    def _clear_layout(self, layout: QVBoxLayout):
        """清空 layout 中所有 widget / item。调用方负责重新 addStretch。"""
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
            del item

    def _refresh_total_progress_bar(self):
        """刷新阶段进度表底部的总进度条（红线区域）。"""
        if hasattr(self, 'total_progress_bar'):
            kb = self._kanban
            if kb is None:
                self.total_progress_bar.setValue(0)
                self.total_progress_label.setText("—")
                return
            card = project_card(kb)
            done = card.get('done_count', 0)
            total = card.get('total', len(STAGES))
            pct = card.get('pct', 0)
            self.total_progress_bar.setValue(pct)
            self.total_progress_label.setText(f"总进度 {done}/{total} ({pct}%)")

    # ── 进行中项目汇总 ────────────────────

    def _refresh_active_projects(self):
        """刷新左列下卡：显示所有进行中（🔄）项目的待办 + 超时警告。"""
        # 清空旧内容
        self._clear_layout(self.active_projects_layout)

        projects = self._cached_projects or []
        all_kanbans = list_all()

        active_items: List[Tuple[str, str, str, Optional[int]]] = []  # (proj_name, warn_text, action_text, stuck_days|None)

        # 超时阈值：🔄 阶段超过此天数视为"卡住"
        STUCK_THRESHOLD_DAYS = 7
        today_str = _today()
        try:
            from datetime import date as _date
            from datetime import datetime as _dt
            today_date = _date.today()
        except Exception:
            today_date = None

        for p in projects:
            kb_dict = all_kanbans.get(p.name)
            if kb_dict is None:
                continue
            kb = dict(kb_dict)
            for st in STAGES:
                if kb.get("stages", {}).get(st) == STATUS_DOING:
                    action = build_focus_tips(
                        kb.get("stages", {}),
                        kb.get("stage_dates"),
                        kb.get("substeps"),
                        proj_name=p.name,
                    )
                    # 检测是否超时（卡在该阶段太久）
                    stuck_days = None
                    if today_date:
                        date_str = kb.get("stage_dates", {}).get(st, "")
                        if date_str:
                            try:
                                st_date = _dt.strptime(date_str, "%Y-%m-%d").date()
                                stuck_days = (today_date - st_date).days
                            except (ValueError, TypeError):
                                pass

                    warn_text: str
                    if stuck_days is not None and stuck_days > STUCK_THRESHOLD_DAYS:
                        warn_text = f"⚠️ {p.name} 卡在「{st}」已 {stuck_days} 天"
                    else:
                        warn_text = f"🔄 {p.name} · {st}"

                    active_items.append((
                        p.name,
                        warn_text,
                        action[0] if action else f"请确认 {st} 相关工作",
                        stuck_days,
                    ))
                    break  # 每个项目只取第一个进行中阶段

        if not active_items:
            self.active_projects_placeholder = QLabel("暂无进行中的项目")
            self.active_projects_placeholder.setStyleSheet("color:#9e9e9e;font-size:12px;border:none;background:transparent;")
            self.active_projects_layout.insertWidget(0, self.active_projects_placeholder)
        else:
            for proj_name, warn_text, action_text, stuck_days in active_items[:8]:
                item_card = QFrame()
                # 超时项目用红色边框警告，普通进行中保持橙色
                is_stuck = (stuck_days is not None and stuck_days > STUCK_THRESHOLD_DAYS)
                if is_stuck:
                    item_card.setStyleSheet(
                        "background:#fef2f2;border:1px solid #dc2626;border-radius:6px;"
                    )
                else:
                    item_card.setStyleSheet(
                        f"background:#fff7ed;border:1px solid #d97706;border-radius:6px;"
                    )
                item_lo = QVBoxLayout(item_card)
                item_lo.setContentsMargins(10, 8, 10, 8)
                item_lo.setSpacing(2)

                warn_lbl = QLabel(warn_text)
                warn_lbl.setFont(QFont(_FONT, 11, QFont.Bold))
                if is_stuck:
                    warn_lbl.setStyleSheet("color:#991b1b;border:none;background:transparent;")
                else:
                    warn_lbl.setStyleSheet("color:#92400e;border:none;background:transparent;")
                item_lo.addWidget(warn_lbl)

                action_lbl = QLabel(f"行动：{action_text}")
                action_lbl.setFont(QFont(_FONT, 11))
                if is_stuck:
                    action_lbl.setStyleSheet("color:#7f1d1d;border:none;background:transparent;")
                else:
                    action_lbl.setStyleSheet("color:#78350f;border:none;background:transparent;")
                action_lbl.setWordWrap(True)
                item_lo.addWidget(action_lbl)

                self.active_projects_layout.addWidget(item_card)

        self.active_projects_layout.addStretch(1)

    # ── 底部统计 ─────────────────────────

    def _refresh_stats(self):
        """刷新底部全局统计。"""
        projects = self._cached_projects or []
        all_kanbans = list_all()
        pdict = {}
        for p in projects:
            kb = dict(all_kanbans.get(p.name, new_project(name=p.name)))
            kb["kw"] = p.kw
            pdict[p.name] = kb
        total, kw_total, doing, done, waiting = calc_project_stats(pdict)
        self.bottom_stat.setText(
            f"共 {total} 项目 ｜ 进行中 {doing} ｜ 已完成 {done} ｜ 待启动 {waiting} ｜ 总容量 {kw_total:.0f} kW"
        )
