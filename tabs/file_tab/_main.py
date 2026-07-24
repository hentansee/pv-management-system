"""
资料管理 Tab — 移植自 光伏资料助手（独立软件）

布局（精简后，仅核心单列结构）：
┌────────────────────────────────────────────────────────────┐
│  ☀️ {项目名}             [链接文件][扫描文件夹][清空文件] │
│  ─────────────────────────────────────────────────────────  │
│  📁 已收集文件（双击打开 / Ctrl+双击直接打开）             │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ 📁 身份证 (2)                                        │  │
│  │   🖼️ id_card_front.jpg     身份证                    │  │
│  │   🖼️ id_card_back.jpg      身份证                    │  │
│  │ 📁 设计图纸 (3)                                      │  │
│  │   📐 design_layout.pdf    设计图纸                   │  │
│  │   ...                                                │  │
│  └──────────────────────────────────────────────────────┘  │
│  已收集: X / Y                                            │
└────────────────────────────────────────────────────────────┘
"""
import os
import logging
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QGroupBox,
    QLabel, QPushButton, QProgressBar, QFileIconProvider,
    QCheckBox, QTreeWidget, QTreeWidgetItem, QTabWidget,
)
from PySide6.QtGui import QPixmap, QIcon, QFont, QColor
from PySide6.QtCore import Qt, QFileInfo, QTimer
from tabs.base_tab import BaseTab
from utils import show_warning_message
from event_bus import EventBus
from config import ROOT_PATH
from services.package_checker import PACKAGES, PACKAGE_NAMES, COMPANY_FILES, analyze_package
from tabs.file_tab.file_operations_mixin import FileOperationsMixin
from tabs.file_tab.file_preview_mixin import FilePreviewMixin
from tabs.file_tab.file_company_mixin import FileCompanyMixin

logger = logging.getLogger(__name__)

IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tif', '.tiff'}
THUMBNAIL_SIZE = 48
THUMBNAIL_CACHE_MAX = 500


def _fmt_size(size: int) -> str:
    """人类可读的文件大小。"""
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    if size < 1024 * 1024 * 1024:
        return f"{size / 1024 / 1024:.1f} MB"
    return f"{size / 1024 / 1024 / 1024:.2f} GB"

# ── 配色（与全局主题 style.qss 对齐）─────────────────
PRIMARY = "#0969da"
CARD_BG = "#ffffff"
CARD_BORDER = "#d0d7de"
CARD_HEADER_BG = "#f6f8fa"
ACCENT = "#0969da"
FONT = "Microsoft YaHei"


class FileTab(FileOperationsMixin, FilePreviewMixin, FileCompanyMixin, BaseTab):
    """资料管理 Tab — 移植自 光伏资料助手（左右分栏布局）"""

    def __init__(self, parent=None):
        self._icon_provider = QFileIconProvider()
        self._thumbnail_cache = {}
        self._cached_files: dict | None = None
        self._cached_analyses: dict | None = None
        self._pending_thumbnails: list = []  # 异步缩略图加载队列
        super().__init__(parent=parent)

    # ── UI 构建 ─────────────────────────────

    def init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        root.addLayout(self._build_toolbar())
        root.addLayout(self._build_action_bar())
        root.addWidget(self._build_splitter(), 1)
        root.addLayout(self._build_bottom_bar())

    def _build_toolbar(self) -> QHBoxLayout:
        """顶部：项目标题 + 主操作（链接/扫描/清空）"""
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.title_label = QLabel("☀️ 选择项目")
        self.title_label.setStyleSheet(
            f"font-size:14px;font-weight:bold;color:{ACCENT};"
            f"background:{CARD_HEADER_BG};padding:8px 14px;"
            f"border:1px solid {CARD_BORDER};border-radius:6px;"
        )
        toolbar.addWidget(self.title_label)
        toolbar.addStretch(1)
        toolbar.addWidget(self._mk_btn("🔗 链接文件", self.upload_file))
        toolbar.addWidget(self._mk_btn("🔍 扫描文件夹", self.upload_folder))
        toolbar.addWidget(self._mk_btn("🗑️ 清空文件", self.clear_project_files, danger=True))
        return toolbar

    def _build_action_bar(self) -> QHBoxLayout:
        """次要操作：合并 PDF / HTML 报告 / A4 归一化 / 公司常备文件"""
        action_bar = QHBoxLayout()
        action_bar.setSpacing(8)
        action_bar.addWidget(self._mk_btn("📑 合并选中PDF", self.on_merge_pdf, secondary=True))
        action_bar.addWidget(self._mk_btn("📊 生成HTML报告", self.on_generate_report, secondary=True))
        self.chk_a4 = QCheckBox("A4纵向归一化")
        self.chk_a4.setStyleSheet("font-size:12px;color:#57606a;spacing:6px;")
        action_bar.addSpacing(8)
        action_bar.addWidget(self.chk_a4)
        action_bar.addStretch(1)
        action_bar.addWidget(self._mk_btn("🏢 公司常备文件", self._on_company_files, secondary=True))
        return action_bar

    def _build_splitter(self) -> QSplitter:
        """中间：文件树（左） | 资料包预览（右）"""
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(4)

        # 左：已收集文件树
        file_frame = self._build_file_tree_frame()
        splitter.addWidget(file_frame)

        # 右：资料包预览（标签页 + 树形列表）
        pkg_frame = self._build_package_preview_frame()
        splitter.addWidget(pkg_frame)

        splitter.setSizes([400, 300])
        return splitter

    def _build_file_tree_frame(self) -> QGroupBox:
        """构建文件树左侧面板"""
        file_frame = QGroupBox("📁 已收集文件（双击修改分类，Ctrl+双击直接打开）")
        file_frame.setStyleSheet(
            f"QGroupBox{{font-size:12px;font-weight:bold;color:{ACCENT};"
            f"border:1px solid {CARD_BORDER};border-radius:8px;margin-top:8px;"
            f"padding:24px 12px 12px 12px;background:{CARD_BG};}}"
            f"QGroupBox::title{{subcontrol-origin:margin;left:10px;top:4px;"
            f"padding:0 6px;background:{CARD_BG};}}"
        )
        fvbox = QVBoxLayout(file_frame)
        fvbox.setContentsMargins(4, 8, 4, 4)
        fvbox.setSpacing(6)
        self.file_tree = QTreeWidget()
        self.file_tree.setHeaderLabels(["文件名", "识别为", "大小"])
        self.file_tree.setColumnWidth(0, 280)
        self.file_tree.setColumnWidth(1, 140)
        self.file_tree.setColumnWidth(2, 80)
        self.file_tree.setAlternatingRowColors(True)
        self.file_tree.setSelectionMode(QTreeWidget.ExtendedSelection)
        self.file_tree.setStyleSheet(
            "QTreeWidget{background:#ffffff;border:1px solid #d0d7de;"
            "border-radius:6px;padding:4px;font-size:12px;color:#24292f;}"
            "QTreeWidget::item{padding:4px 6px;border-radius:3px;}"
            "QTreeWidget::item:hover{background:#eaeef2;}"
            "QTreeWidget::item:selected{background:#b6e3ff;color:#0969da;}"
            "QHeaderView::section{background:#f6f8fa;padding:6px;font-weight:600;"
            "color:#24292f;border:none;border-bottom:1px solid #d0d7de;}"
        )
        self.file_tree.itemDoubleClicked.connect(self._on_file_double_click)
        fvbox.addWidget(self.file_tree)
        return file_frame

    def _build_package_preview_frame(self) -> QGroupBox:
        """构建右侧资料包预览面板"""
        pkg_frame = QGroupBox("📦 资料包预览")
        style = (
            f"QGroupBox{{font-size:12px;font-weight:bold;color:{ACCENT};"
            f"border:1px solid {CARD_BORDER};border-radius:8px;margin-top:8px;"
            f"padding:24px 12px 12px 12px;background:{CARD_BG};}}"
            f"QGroupBox::title{{subcontrol-origin:margin;left:10px;top:4px;"
            f"padding:0 6px;background:{CARD_BG};}}"
        )
        pkg_frame.setStyleSheet(style)
        pvbox = QVBoxLayout(pkg_frame)
        pvbox.setContentsMargins(4, 8, 4, 4)
        self.pkg_notebook = QTabWidget()
        self.pkg_notebook.setStyleSheet(
            "QTabWidget::pane{border:1px solid #d0d7de;border-radius:6px;}"
            "QTabBar::tab{background:#f6f8fa;border:1px solid #d0d7de;border-bottom:none;"
            "border-radius:4px 4px 0 0;padding:6px 12px;font-size:11px;color:#57606a;}"
            "QTabBar::tab:selected{background:#0969da;color:white;border-color:#0969da;}"
        )
        self._pkg_trees: dict[str, QTreeWidget] = {}
        for name in PACKAGE_NAMES:
            tree = QTreeWidget()
            tree.setHeaderLabels(["状态", "对应文件"])
            tree.setColumnWidth(0, 56)
            tree.setColumnWidth(1, 240)
            tree.setAlternatingRowColors(True)
            tree.setRootIsDecorated(False)
            tree.setUniformRowHeights(True)
            tree.setIndentation(0)
            tree.headerItem().setTextAlignment(0, Qt.AlignCenter)
            tree.setStyleSheet(
                "QTreeWidget{background:#ffffff;border:1px solid #d0d7de;"
                "border-radius:6px;font-size:12px;color:#24292f;outline:none;}"
                "QTreeWidget::item{min-height:26px;padding:5px 8px;border-radius:3px;}"
                "QTreeWidget::item:alternate{background:#f6f8fa;}"
                "QTreeWidget::item:hover{background:#eaeef2;}"
                "QTreeWidget::item:selected{background:#b6e3ff;color:#0969da;}"
                "QTreeWidget::item:selected:alternate{background:#b6e3ff;color:#0969da;}"
                "QHeaderView::section{background:#f6f8fa;padding:6px 10px;"
                "font-weight:600;color:#24292f;border:none;"
                "border-bottom:1px solid #d0d7de;}"
            )
            self._pkg_trees[name] = tree
            self.pkg_notebook.addTab(tree, f"  {name}  ")
        pvbox.addWidget(self.pkg_notebook)
        return pkg_frame

    def _build_bottom_bar(self) -> QHBoxLayout:
        """底部：进度条 + 汇总"""
        bottom = QHBoxLayout()
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setFixedHeight(18)
        self.progress_bar.setMaximumWidth(300)
        bottom.addWidget(self.progress_bar)
        self.summary_label = QLabel("已收集: —")
        self.summary_label.setStyleSheet("color:#57606a;font-size:12px;")
        bottom.addWidget(self.summary_label)
        bottom.addStretch(1)
        return bottom

    def _mk_btn(self, text: str, slot, *, secondary: bool = False, danger: bool = False) -> QPushButton:
        """构造统一主题的按钮（继承 style.qss 主蓝，danger 用红色）。"""
        btn = QPushButton(text)
        btn.setMinimumHeight(32)
        if danger:
            btn.setObjectName("danger")
        elif secondary:
            # 次要按钮：白底蓝字蓝边（覆盖默认主蓝填充）
            btn.setStyleSheet(
                f"QPushButton{{background:#ffffff;color:{PRIMARY};"
                f"border:1px solid {CARD_BORDER};border-radius:6px;"
                f"padding:6px 14px;font-weight:600;}}"
                f"QPushButton:hover{{background:#f6f8fa;border-color:{PRIMARY};}}"
                f"QPushButton:pressed{{background:#eaeef2;}}"
            )
        btn.clicked.connect(slot)
        return btn

    # ── 数据加载 ─────────────────────────

    def load_data(self):
        self._refresh_all()

    def _refresh_all(self):
        """刷新所有 UI。扫描文件系统 + 计算 3 个包的分析结果各一次，缓存后分发。"""
        self._cached_files = self._scan_project_files()
        company_data = self._load_company_data()
        # 一次性算所有包的分析（消除 6 次重复 analyze_package 调用）
        analyses = {pkg_name: analyze_package(pkg_name, self._cached_files, company_data)
                    for pkg_name in PACKAGE_NAMES}
        self._cached_analyses = analyses
        self._refresh_file_tree()
        self._refresh_packages()
        self._refresh_summary()
        self._update_title()

    def _get_project_path(self) -> str:
        """返回项目文件存储目录"""
        if self.project:
            from utils import remove_invalid_chars
            return os.path.join(ROOT_PATH, remove_invalid_chars(self.project.name))
        return ""

    def _scan_project_files(self) -> dict:
        """遍历项目文件夹，返回 {文件名: {"path": ..., "category": ...}}"""
        pkg_path = self._get_project_path()
        if not pkg_path or not os.path.isdir(pkg_path):
            return {}
        from services.file_classifier import category_for_file
        result = {}
        for root, dirs, files in os.walk(pkg_path):
            # 直接父目录名即分类（支持手动改分类后移动目录）
            cat_dir = os.path.basename(root)
            for f in files:
                ext = os.path.splitext(f)[1].lower()
                if ext in {".db", ".pyc", ".tmp", ".log"}:
                    continue
                fpath = os.path.join(root, f)
                cat = category_for_file(f, cat_dir)
                result[f] = {"path": fpath, "category": cat}
        return result

    def _refresh_file_tree(self):
        """按文件分类分组显示（已收集文件）"""
        self.file_tree.clear()
        files = self._cached_files if self._cached_files is not None else self._scan_project_files()
        # 按分类分组
        groups: dict[str, list[tuple[str, str, int]]] = {}
        for fname, info in sorted(files.items()):
            cat = info.get("category", "未分类")
            if cat not in groups:
                groups[cat] = []
            try:
                size = os.path.getsize(info["path"])
                size_str = _fmt_size(size)
            except OSError:
                size_str = "—"
            groups[cat].append((fname, info["path"], size_str))

        for cat in sorted(groups.keys()):
            cat_item = QTreeWidgetItem([f"📁 {cat} ({len(groups[cat])})", "", ""])
            cat_font = QFont(FONT, 10, QFont.Bold)
            cat_item.setFont(0, cat_font)
            cat_item.setForeground(0, QColor(ACCENT))
            cat_item.setData(0, Qt.UserRole, "__category__")
            self.file_tree.addTopLevelItem(cat_item)

            for fname, fpath, size_str in groups[cat]:
                f_ext = os.path.splitext(fname)[1].lower()
                item = QTreeWidgetItem([fname, cat, size_str])
                item.setData(0, Qt.UserRole, fpath)
                if f_ext in IMAGE_EXTENSIONS:
                    cached = self._thumbnail_cache.get(fpath)
                    if cached:
                        item.setIcon(0, cached)
                    else:
                        # 先放占位图标（不阻塞 UI），真实缩略图延后异步加载
                        item.setData(0, Qt.UserRole + 1, fpath)  # 标记待加载
                        self._pending_thumbnails.append((item, fpath))
                else:
                    item.setIcon(0, self._icon_provider.icon(QFileInfo(fname)))
                cat_item.addChild(item)

        self.file_tree.expandAll()
        # 延后加载缩略图：先把 UI 树渲染出来，避免 200+ 张图片同步加载阻塞切换项目
        if self._pending_thumbnails:
            QTimer.singleShot(0, self._load_pending_thumbnails)

    def _load_pending_thumbnails(self):
        """异步加载所有待加载的缩略图（每帧一批，避免长任务）"""
        if not self._pending_thumbnails:
            return
        # 每帧最多处理 BATCH_SIZE 张，剩余下帧继续（保持 UI 响应）
        BATCH_SIZE = 20
        batch, self._pending_thumbnails = (
            self._pending_thumbnails[:BATCH_SIZE],
            self._pending_thumbnails[BATCH_SIZE:],
        )
        for item, fpath in batch:
            pix = QPixmap(fpath)
            if pix.isNull():
                continue
            scaled = pix.scaled(THUMBNAIL_SIZE, THUMBNAIL_SIZE,
                                Qt.KeepAspectRatio, Qt.SmoothTransformation)
            icon = QIcon(scaled)
            item.setIcon(0, icon)
            self._thumbnail_cache[fpath] = icon
        # 还有剩余就排到下一帧
        if self._pending_thumbnails:
            QTimer.singleShot(0, self._load_pending_thumbnails)

    def _refresh_packages(self):
        """刷新右侧资料包预览的每个标签页树（统一状态符号：✓已收 / ○缺失 / ✗无效）

        优先使用 _refresh_all 缓存的 analyses 与 company_data，避免重复计算。
        """
        files = self._cached_files if self._cached_files is not None else self._scan_project_files()
        analyses = self._cached_analyses
        company_data = self._load_company_data() if analyses is None else (
            # 从缓存中推导：3 个 analysis 用的是同一个 company_data
            self._company_data_cache if self._company_data_cache is not None else self._load_company_data()
        )
        # 状态符号 + 颜色（统一编码，与 file_tree 主风格一致）
        STATUS_OK = "✓"
        STATUS_MISS = "○"
        STATUS_BAD = "✗"
        COLOR_OK = QColor("#1a7f37")     # 全局 success
        COLOR_MISS = QColor("#9e9e9e")   # 灰
        COLOR_BAD = QColor("#cf222e")    # 红
        COLOR_SEP = QColor("#57606a")    # 分隔符灰
        COLOR_WARN = QColor("#d97706")   # 橙色 - 未分类提示
        sep_font = QFont(FONT, 11, QFont.Bold)
        body_font = QFont(FONT, 11)

        # 预构建分类→文件名映射（仅用于展示匹配文件名，状态判断由 analyze_package 负责）
        label_files: dict[str, list[str]] = {}
        for fname, info in files.items():
            cat = info.get("category")
            if cat:
                label_files.setdefault(cat, []).append(fname)

        # 找出未分类文件（classify_file 返回 None 或 "未分类"）
        unclassified = [(fname, info["path"])
                        for fname, info in files.items()
                        if not info.get("category") or info.get("category") == "未分类"]

        for pkg_name in PACKAGE_NAMES:
            tree = self._pkg_trees[pkg_name]
            tree.clear()
            pkg = PACKAGES.get(pkg_name)
            if not pkg:
                continue

            # 优先复用 _refresh_all 缓存的 analysis（避免 3 次重复 analyze_package）
            analysis = analyses.get(pkg_name) if analyses else analyze_package(pkg_name, files, company_data)
            found_labels = set(analysis.get("found_labels", []))

            # 资料包子项
            for item_name, belongs in pkg["items"]:
                if pkg_name not in belongs:
                    continue
                matched_files = label_files.get(item_name, [])
                file_str = matched_files[0] if matched_files else "—"
                if item_name in found_labels:
                    status, color = STATUS_OK, COLOR_OK
                else:
                    status, color = STATUS_MISS, COLOR_MISS
                ti = QTreeWidgetItem([status, f"{item_name}  ({file_str})"])
                ti.setTextAlignment(0, Qt.AlignCenter)
                ti.setForeground(0, color)
                ti.setFont(1, body_font)
                tree.addTopLevelItem(ti)

            # 公司常备文件（以分组标题样式呈现，不占状态列）
            if pkg.get("company_needed"):
                sep = QTreeWidgetItem(["", "🏢 公司常备文件"])
                sep.setForeground(1, COLOR_SEP)
                sep.setFont(1, sep_font)
                sep.setBackground(1, QColor("#f6f8fa"))
                sep.setBackground(0, QColor("#f6f8fa"))
                tree.addTopLevelItem(sep)
                for cf in COMPANY_FILES:
                    cf_path = company_data.get(cf, "")
                    if cf_path and os.path.exists(cf_path):
                        status, color = STATUS_OK, COLOR_OK
                        short = os.path.basename(cf_path)
                        label = f"{cf}  ({short})"
                    elif cf_path:
                        status, color = STATUS_BAD, COLOR_BAD
                        short = os.path.basename(cf_path)
                        label = f"{cf}  ({short}) 路径无效"
                    else:
                        status, color = STATUS_MISS, COLOR_MISS
                        label = f"{cf}  （未设置）"
                    ti = QTreeWidgetItem([status, label])
                    ti.setTextAlignment(0, Qt.AlignCenter)
                    ti.setForeground(0, color)
                    ti.setFont(1, body_font)
                    tree.addTopLevelItem(ti)

            # 未分类文件提示：只在第一个 tab 显示，避免重复
            if pkg_name == PACKAGE_NAMES[0] and unclassified:
                sep2 = QTreeWidgetItem(["", "⚠️ 未分类文件（需手动归类）"])
                sep2.setForeground(1, COLOR_WARN)
                sep2.setFont(1, sep_font)
                sep2.setBackground(1, QColor("#fff8e1"))
                sep2.setBackground(0, QColor("#fff8e1"))
                tree.addTopLevelItem(sep2)
                for fname, fpath in unclassified:
                    ti = QTreeWidgetItem(["?", fname])
                    ti.setTextAlignment(0, Qt.AlignCenter)
                    ti.setForeground(0, COLOR_WARN)
                    ti.setFont(1, body_font)
                    ti.setData(0, Qt.UserRole, fpath)
                    ti.setToolTip(1, fpath)
                    tree.addTopLevelItem(ti)

    def _refresh_summary(self):
        """底部汇总：已收集文件数 + 资料完整度

        优先使用 _refresh_all 缓存的 analyses；分子分母都用 analysis["total"]
        保持一致（之前用 len(pkg["items"]) 当分母、analysis.missing 当被减数，
        公司常备文件被错配导致出现负数如 -17/23）。
        """
        files = self._cached_files if self._cached_files is not None else self._scan_project_files()
        analyses = self._cached_analyses
        total_items = 0
        collected = 0
        for pkg_name in PACKAGE_NAMES:
            if analyses and pkg_name in analyses:
                analysis = analyses[pkg_name]
            else:
                analysis = analyze_package(pkg_name, files)
            pkg_total = analysis.get("total", 0)  # 项目+公司常备+extra 的真实所需总数
            total_items += pkg_total
            collected += pkg_total - len(analysis.get("missing", []))
        files_n = len(files)
        self.summary_label.setText(
            f"已收集文件: {files_n} ｜ 资料完整度: {collected}/{total_items}"
        )

    def _update_title(self):
        if self.project:
            self.title_label.setText(f"☀️ {self.project.name}")
        else:
            self.title_label.setText("☀️ 选择项目")

    # ── 数据接口 ─────────────────────────

    def set_project(self, project):
        self.project = project
        self._thumbnail_cache.clear()
        self._cached_files = None
        self._cached_analyses = None
        self._pending_thumbnails.clear()
        self.load_data()

    def save_data(self):
        pass

    def clear(self):
        self._cached_files = None
        self._cached_analyses = None
        self._pending_thumbnails.clear()
        self.file_tree.clear()
        for tree in self._pkg_trees.values():
            tree.clear()
        self.title_label.setText("☀️ 选择项目")
        self.summary_label.setText("已收集: —")

    def get_project_path(self):
        return self._get_project_path()
