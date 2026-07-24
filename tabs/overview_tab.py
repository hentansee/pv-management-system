"""
全局概览 Tab — 与原版 光伏资料助手/光伏管理系统 一致的全局项目概览页面

布局：
┌────────────────────────────────────────────────────────────────┐
│ 🏠 全局项目概览                  [导出 HTML] [导出 PDF] [导出长图]│
├────────────────────────────────────────────────────────────────┤
│  9 项目   │  280.6 kW   │  9 进行中   │  0 已完成   │  0 未启动  │
├────────────────────────────────────────────────────────────────┤
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ 凡连鹏  进度 57%  34kW  46×740W            当前: 施工      │  │
│  │ ████████████░░░░░░░░░░░░ 57%                              │  │
│  │ 今日行动：推进【施工】（组件施工已完成） → 先做：逆变器施工 │  │
│  │ 踏勘(1/3) 设计(2/3) 备案(0/3) 备货(0/3) 施工(0/3) 归档(0/3)│  │
│  └──────────────────────────────────────────────────────────┘  │
│  ...更多项目卡...                                              │
└────────────────────────────────────────────────────────────────┘
"""
import logging
import os
from datetime import datetime
from typing import Dict, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QProgressBar, QScrollArea, QSizePolicy,
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from tabs.base_tab import BaseTab, resolve_initial_projects
from event_bus import EventBus
from services.kanban_engine import (
    STAGES, STAGE_SUBSTEPS, STATUS_TODO, STATUS_DOING, STATUS_DONE,
    project_card,
)
from services.kanban_service import list_all

logger = logging.getLogger(__name__)

_FONT = "Microsoft YaHei"

# ── 配色 ───────────────────────────────
COLOR_BG = "#f5f7fa"
COLOR_CARD_BG = "#ffffff"
COLOR_CARD_BORDER = "#e2e6ea"
COLOR_NAME = "#1f2d3d"
COLOR_PROGRESS = "#378ADD"
COLOR_META = "#8a94a6"
COLOR_KW = "#7b6cf6"
COLOR_NOW_ORANGE = "#ea7e22"
COLOR_ACTION_BG = "#fff8ef"
COLOR_ACTION_FG = "#8a5a00"
COLOR_DONE = "#34a853"

# 5 个统计卡配色
STATS_COLORS = {
    "total":  ("#4facfe", "#378ADD"),  # 蓝
    "kw":     ("#7b6cf6", "#534AB7"),  # 紫
    "doing":  ("#ffb347", "#EF9F27"),  # 橙
    "done":   ("#7ed957", "#639922"),  # 绿
    "todo":   ("#b6bcc4", "#888780"),  # 灰
}


class OverviewTab(BaseTab):
    """全局概览 Tab — 与原版风格一致"""

    def __init__(self, parent=None):
        # 必须在 super().__init__() 之前初始化：BaseTab.__init__ 内部会调用
        # init_ui() → set_project() → load_data()，init_ui 里也会从 parent 补取
        # 项目列表，二者都早于 signals 连接，避免首次显示项目数为 0。
        self._cached_projects: list = resolve_initial_projects(parent)
        super().__init__(parent=parent)
        EventBus.instance().projects_updated.connect(self._on_projects_updated)

    def _on_projects_updated(self, projects: list):
        """项目列表更新时缓存并刷新"""
        self._cached_projects = projects
        self._refresh_all()

    # ── UI 构建 ─────────────────────────

    def init_ui(self):
        # 外层容器（控制背景色）
        outer = QWidget()
        outer.setStyleSheet(f"background:{COLOR_BG};")
        outer_layout = QVBoxLayout(outer)
        outer_layout.setContentsMargins(10, 10, 10, 10)
        outer_layout.setSpacing(10)

        # 标题栏
        outer_layout.addWidget(self._build_header())
        # 5 个统计卡
        outer_layout.addWidget(self._build_stats_row())
        # 项目卡片滚动区
        outer_layout.addWidget(self._build_project_scroll(), 1)
        # 底部状态栏
        outer_layout.addWidget(self._build_footer())

        # 只设一次 layout 在 self 上（避免 QLayout "already has a layout" 警告）
        wrapper = QVBoxLayout(self)
        wrapper.setContentsMargins(0, 0, 0, 0)
        wrapper.addWidget(outer)
        self._outer_layout = outer_layout

        # 初始数据：EventBus 的 projects_updated 信号可能在 Tab 创建前已发射，
        # 从父级（MainWindow）补取当前项目列表，避免首次显示为 0/暂无项目。
        self._cached_projects = resolve_initial_projects(self.parent())

        # 自动刷新
        _timer = QTimer(self)
        _timer.timeout.connect(self._refresh_all)
        _timer.start(30000)
        QTimer.singleShot(100, self._refresh_all)

    def _build_header(self) -> QWidget:
        bar = QWidget()
        bar.setStyleSheet("background:transparent;")
        lo = QHBoxLayout(bar)
        lo.setContentsMargins(0, 0, 0, 0)
        title = QLabel("🏠 全局项目概览")
        title.setStyleSheet(f"font-size:20px;font-weight:bold;color:{COLOR_NAME};")
        lo.addWidget(title)
        lo.addStretch(1)

        # 导出按钮
        for text, color, slot in [
            ("📤 导出 HTML",  "#17a2b8", self._on_export_html),
            ("📑 导出 PDF",   "#28a745", self._on_export_pdf),
            ("🖼️ 导出长图",  "#6f42c1", self._on_export_png),
        ]:
            btn = QPushButton(text)
            btn.setMinimumHeight(34)
            btn.setStyleSheet(
                f"QPushButton{{background:{color};color:white;border:none;"
                f"border-radius:4px;padding:6px 14px;font-weight:bold;}}"
                f"QPushButton:hover{{opacity:0.85;}}"
            )
            btn.clicked.connect(slot)
            lo.addWidget(btn)

        # 导入 HTML 按钮（让用户能选择之前导出的 HTML 文件）
        btn_import = QPushButton("📥 导入 HTML")
        btn_import.setMinimumHeight(34)
        btn_import.setStyleSheet(
            "QPushButton{background:#6c757d;color:white;border:none;"
            "border-radius:4px;padding:6px 14px;font-weight:bold;}"
            "QPushButton:hover{background:#5a6268;}"
        )
        btn_import.clicked.connect(self._on_import_html)
        lo.addWidget(btn_import)
        return bar

    def _build_stats_row(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background:transparent;")
        lo = QHBoxLayout(w)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(8)
        self._stat_labels: Dict[str, QLabel] = {}
        stats = [
            ("total", "总计项目", "0"),
            ("kw",    "总容量",   "0 kW"),
            ("doing", "进行中",   "0"),
            ("done",  "已完成",   "0"),
            ("todo",  "未启动",   "0"),
        ]
        for key, label, default in stats:
            card = self._make_stat_card(label, default, STATS_COLORS[key])
            lo.addWidget(card, 1)
            self._stat_labels[key] = card.findChild(QLabel, "value")
        return w

    def _make_stat_card(self, label: str, value: str, colors) -> QFrame:
        c1, c2 = colors
        card = QFrame()
        card.setStyleSheet(
            f"QFrame{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            f"stop:0 {c1},stop:1 {c2});border-radius:8px;color:white;}}"
        )
        card.setMinimumHeight(70)
        lo = QVBoxLayout(card)
        lo.setContentsMargins(14, 8, 14, 8)
        lo.setSpacing(2)
        val = QLabel(value)
        val.setObjectName("value")
        val.setStyleSheet("font-size:24px;font-weight:bold;color:white;")
        val.setAlignment(Qt.AlignCenter)
        lbl = QLabel(label)
        lbl.setStyleSheet("font-size:12px;color:rgba(255,255,255,0.92);")
        lbl.setAlignment(Qt.AlignCenter)
        lo.addWidget(val)
        lo.addWidget(lbl)
        return card

    def _build_project_scroll(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background:transparent;")
        lo = QVBoxLayout(w)
        lo.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet(
            "QScrollArea{border:none;background:transparent;}"
            "QScrollBar:vertical{width:8px;background:transparent;}"
            "QScrollBar::handle:vertical{background:#ccc;border-radius:4px;min-height:20px;}"
        )
        self.cards_container = QWidget()
        self.cards_container.setStyleSheet("background:transparent;")
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.cards_layout.setSpacing(8)
        self.cards_layout.addStretch(1)
        self.scroll.setWidget(self.cards_container)
        lo.addWidget(self.scroll, 1)
        return w

    def _build_footer(self) -> QWidget:
        bar = QWidget()
        bar.setStyleSheet("background:transparent;")
        lo = QHBoxLayout(bar)
        lo.setContentsMargins(0, 0, 0, 0)
        self.status_label = QLabel("数据自动保存")
        self.status_label.setStyleSheet("font-size:11px;color:#666;")
        lo.addWidget(self.status_label)
        lo.addStretch(1)
        btn_refresh = QPushButton("🔄 刷新数据")
        btn_refresh.setMinimumHeight(28)
        btn_refresh.setStyleSheet(
            "QPushButton{background:#17a2b8;color:white;border:none;"
            "border-radius:4px;padding:4px 12px;font-weight:bold;}"
            "QPushButton:hover{background:#138496;}"
        )
        btn_refresh.clicked.connect(self._refresh_all)
        lo.addWidget(btn_refresh)
        self.timestamp_label = QLabel("")
        self.timestamp_label.setStyleSheet("font-size:11px;color:#666;")
        lo.addWidget(self.timestamp_label)
        return bar

    # ── 项目卡片构建 ─────────────────────

    def _build_project_card(self, project, kanban: dict) -> QFrame:
        card = QFrame()
        card.setStyleSheet(
            f"QFrame{{background:{COLOR_CARD_BG};border:1px solid {COLOR_CARD_BORDER};"
            f"border-radius:10px;}}"
        )
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        lo = QVBoxLayout(card)
        lo.setContentsMargins(14, 12, 14, 12)
        lo.setSpacing(6)

        # ── 第 1 行：项目名 + 进度% + kW + 板型 + 当前阶段 ──
        row1 = QHBoxLayout()
        row1.setSpacing(10)

        # 项目名
        name_lbl = QLabel(project.name)
        name_lbl.setStyleSheet(f"font-size:17px;font-weight:bold;color:{COLOR_NAME};")
        row1.addWidget(name_lbl)

        # 进度 %
        pct = project_card(kanban)["pct"]
        pct_lbl = QLabel(f"进度 {pct}%")
        pct_lbl.setStyleSheet("font-size:13px;color:#555;")
        row1.addWidget(pct_lbl)

        # 容量
        kw = getattr(project, "kw", 0) or 0
        kw_lbl = QLabel(f"{kw:.0f}kW")
        kw_lbl.setStyleSheet(f"font-size:13px;color:{COLOR_KW};font-weight:600;")
        row1.addWidget(kw_lbl)

        # 板型
        dev = getattr(project, "device", None)
        panel_model = ""
        if dev:
            panel_model = getattr(dev, "pv_model", "") or ""
        if not panel_model and dev:
            panel_model = getattr(dev, "panel_model", "") or ""
        if panel_model:
            panel_lbl = QLabel(panel_model)
            panel_lbl.setStyleSheet(f"font-size:12px;color:{COLOR_META};")
            row1.addWidget(panel_lbl)

        row1.addStretch(1)

        # 当前阶段（右对齐）
        card_data = project_card(kanban)
        cur = card_data["stage"] or "未启动"
        now_lbl = QLabel(f"当前：{cur}")
        now_lbl.setStyleSheet(f"font-size:13px;color:{COLOR_NOW_ORANGE};font-weight:bold;")
        row1.addWidget(now_lbl)

        lo.addLayout(row1)

        # ── 第 2 行：进度条 ──
        bar = QProgressBar()
        bar.setValue(pct)
        bar.setTextVisible(False)
        bar.setFixedHeight(8)
        bar.setStyleSheet(
            f"QProgressBar{{background:#e2e6ea;border:none;border-radius:4px;}}"
            f"QProgressBar::chunk{{background:{COLOR_PROGRESS};border-radius:4px;}}"
        )
        lo.addWidget(bar)

        # ── 第 3 行：今日行动 ──
        action_text = card_data.get("action", "—")
        if action_text and action_text != "—":
            action_lbl = QLabel(f"今日行动：{action_text}")
            action_lbl.setStyleSheet(
                f"font-size:12px;color:{COLOR_ACTION_FG};"
                f"background:{COLOR_ACTION_BG};padding:4px 8px;border-radius:4px;"
            )
            action_lbl.setWordWrap(True)
            lo.addWidget(action_lbl)

        # ── 第 4 行：子步骤 chips ──
        chips_row = QHBoxLayout()
        chips_row.setSpacing(6)
        for stage in STAGES:
            sub_dict = kanban.get("substeps", {}).get(stage, {})
            total = len(STAGE_SUBSTEPS.get(stage, []))
            done = sum(1 for v in sub_dict.values() if v == STATUS_DONE)
            is_now = (stage == cur)
            chip = QLabel(f"{stage}({done}/{total})")
            if done == total and total > 0:
                chip.setStyleSheet(
                    f"font-size:11px;padding:2px 8px;border-radius:10px;"
                    f"background:#e6f7ec;color:{COLOR_DONE};font-weight:bold;"
                )
            elif is_now:
                chip.setStyleSheet(
                    f"font-size:11px;padding:2px 8px;border-radius:10px;"
                    f"background:#fff4e5;color:{COLOR_NOW_ORANGE};font-weight:bold;"
                )
            else:
                chip.setStyleSheet(
                    f"font-size:11px;padding:2px 8px;border-radius:10px;"
                    f"background:#f0f2f5;color:{COLOR_META};"
                )
            chips_row.addWidget(chip)
        chips_row.addStretch(1)
        lo.addLayout(chips_row)

        return card

    # ── 数据加载 ─────────────────────────

    def _refresh_all(self):
        # 清空旧卡片（保留末尾的 stretch）
        while self.cards_layout.count() > 1:
            item = self.cards_layout.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

        bus = EventBus.instance()
        projects = list(self._cached_projects or [])

        total = len(projects)
        doing = 0
        done = 0
        kw_total = 0.0
        for p in projects:
            kw_total += getattr(p, "kw", 0) or 0
            if p.progress_info.is_completed:
                done += 1
            elif p.progress_info.is_progress:
                doing += 1
        todo = total - done - doing

        # 更新统计卡
        self._stat_labels["total"].setText(str(total))
        self._stat_labels["kw"].setText(f"{kw_total:.1f} kW")
        self._stat_labels["doing"].setText(str(doing))
        self._stat_labels["done"].setText(str(done))
        self._stat_labels["todo"].setText(str(todo))

        # 插入项目卡片（按状态排序：进行中 → 未启动 → 已完成）
        def sort_key(p):
            if p.progress_info.is_progress: return (0, getattr(p, "name", ""))
            if not p.progress_info.is_completed: return (1, getattr(p, "name", ""))
            return (2, getattr(p, "name", ""))

        # 一次批量取全部看板记录，避免循环内 N+1 查询
        all_kanban = list_all()
        for p in sorted(projects, key=sort_key):
            kanban = all_kanban.get(p.name, {})
            card = self._build_project_card(p, kanban)
            # 插入到 stretch 之前
            self.cards_layout.insertWidget(self.cards_layout.count() - 1, card)

        if not projects:
            empty = QLabel("暂无项目")
            empty.setStyleSheet("font-size:14px;color:#888;padding:40px;")
            empty.setAlignment(Qt.AlignCenter)
            self.cards_layout.insertWidget(0, empty)

        self.timestamp_label.setText(
            f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )

    def load_data(self):
        self._refresh_all()

    def set_project(self, project):
        pass

    def save_data(self):
        pass

    def clear(self):
        self._refresh_all()

    # ── 导出 ─────────────────────────────

    def _on_export_html(self):
        EventBus.instance().export_requested.emit('overview_html')

    def _on_export_png(self):
        EventBus.instance().export_requested.emit('overview_png')

    def _on_export_pdf(self):
        """导出 PDF 报表（复用 statistics_report 但基于概览数据）"""
        EventBus.instance().export_requested.emit('statistics_report')

    def _on_import_html(self):
        """让用户选择已导出的 HTML 文件，提取统计并刷新显示（简易版：直接重新生成）"""
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(
            self, "选择已导出的概览 HTML", "", "HTML (*.html)"
        )
        if path:
            # 直接重新生成即可（用户可在系统浏览器中打开历史文件）
            self._refresh_all()
            EventBus.instance().status_message.emit(
                f"已选择：{os.path.basename(path)}（如需查看内容请用浏览器打开）", 3000
            )
