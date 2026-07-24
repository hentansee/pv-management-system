import sys
import os
import logging
import delete_safety
from cache_manager import CacheManager

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QScrollArea, QFrame, QTabWidget, QPushButton, QTreeWidget,
    QTreeWidgetItem, QLineEdit, QLabel, QProgressBar,
    QAbstractItemView, QFileDialog, QInputDialog, QDialog,
    QComboBox, QFormLayout, QDialogButtonBox,
    QApplication, QMessageBox,
)
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from models import Project
from config import STYLE_SHEET, WindowConfig, PanelConfig, CacheConfig, ROOT_PATH, BACKUP_PATH
from utils import show_error_message, show_warning_message, show_success_message, confirm_action
from event_bus import EventBus
from services import ProjectService
from services import kanban_service
from services.kanban_engine import (
    format_capacity_summary, current_stage_label, parse_panel_watt,
)
from db import get_low_stock_materials
from handlers.export_handler import ExportHandler
from tabs.tab_manager import TabManager

logger = logging.getLogger(__name__)


def _global_except_hook(exc_type, exc_value, exc_tb):
    """顶层未捕获异常的兜底：记录日志并弹窗提示。"""
    logger.error("未捕获的顶层异常", exc_info=(exc_type, exc_value, exc_tb))
    app = QApplication.instance()
    if app is not None:
        try:
            QMessageBox.critical(
                None, "未预期的错误",
                f"程序遇到未预期错误：{exc_value}\n已记录到日志，请重启软件。",
            )
        except Exception:
            pass


class PVAllInOne(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("☀️ 光伏智云管理系统 · Professional")
        self.setGeometry(WindowConfig.X, WindowConfig.Y, WindowConfig.WIDTH, WindowConfig.HEIGHT)
        self.setStyleSheet(STYLE_SHEET)
        self.setWindowIcon(QIcon("豆包.ico"))

        # 业务服务层
        self._svc = ProjectService()
        self._sync_project_data()
        self.current_project: Project = None
        self._cache = CacheManager()

        # Tab 懒加载管理器
        self._tab_mgr = TabManager(self)

        # 初始化导出处理器
        self._export_handler = ExportHandler(self)

        # 初始化 EventBus
        self._connect_event_bus()

        # 初始化UI
        self.init_ui()
        QTimer.singleShot(CacheConfig.ALERT_CHECK_DELAY, self._check_alerts)
        QTimer.singleShot(0, self._report_load_error)  # 启动后报告 DB 加载失败（R2-A）

    def load_data(self) -> list[Project]:
        """委托 ProjectService 加载数据"""
        return self._svc.load_data()

    def save_data(self) -> None:
        """委托 ProjectService 保存数据"""
        try:
            self._svc.save_data()
        except Exception as e:
            logger.error(f"数据保存失败: {e}", exc_info=True)
            show_error_message(self, "保存失败", f"项目数据保存失败，请检查日志: {e}")
        else:
            # 数据已变更：失效成本/用料聚合缓存，避免展示陈旧值
            from event_bus import EventBus
            EventBus.instance().cache_clear_requested.emit()

    def get_project_path(self) -> str:
        """委托 ProjectService 获取项目路径"""
        return self._svc.get_project_path(self.current_project) if self.current_project else ""

    def _sync_project_data(self):
        """从 ProjectService 同步项目列表"""
        self.projects = self._svc.projects
    
    def init_ui(self):
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QHBoxLayout(main_widget)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(0)
        
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(6)
        splitter.setStyleSheet("QSplitter::handle { background: #e2e8f0; border-radius: 3px; }")
        
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setFrameShape(QFrame.NoFrame)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        left_panel = self._create_left_panel()
        left_panel.setMinimumWidth(PanelConfig.LEFT_PANEL_MIN_WIDTH)
        left_scroll.setWidget(left_panel)
        
        self.tab_widget = self._tab_mgr.setup()
        self.tab_widget.setMinimumWidth(PanelConfig.TAB_WIDGET_MIN_WIDTH)
        
        splitter.addWidget(left_scroll)
        splitter.addWidget(self.tab_widget)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 4)
        splitter.setSizes(PanelConfig.SPLITTER_SIZES)
        
        main_layout.addWidget(splitter)
        
        self.btn_add.clicked.connect(self.add_project)
        self.btn_delete.clicked.connect(self.delete_project)
        self.project_list.currentItemChanged.connect(self.load_project_data)
        self.project_list.itemClicked.connect(lambda item: self.load_project_data(item))
        
        shortcut_export = QShortcut(QKeySequence("Ctrl+E"), self)
        shortcut_export.activated.connect(self._focus_export_tab)
        
        shortcut_refresh = QShortcut(QKeySequence("F5"), self)
        shortcut_refresh.activated.connect(self.refresh_project_list)
        
        shortcut_search = QShortcut(QKeySequence("Ctrl+F"), self)
        shortcut_search.activated.connect(self._focus_search_box)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setMaximumWidth(PanelConfig.PROGRESS_BAR_MAX_WIDTH)
        self.progress_bar.setMaximumHeight(PanelConfig.PROGRESS_BAR_MAX_HEIGHT)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.hide()
        self.statusBar().addPermanentWidget(self.progress_bar)
    
    def _show_progress(self, value=0, text="处理中..."):
        self.progress_bar.setValue(value)
        self.progress_bar.show()
        self.statusBar().showMessage(text)
    
    def _hide_progress(self):
        self.progress_bar.setValue(100)
        self.progress_bar.hide()
        self.statusBar().clearMessage()
    
    def _cache_clear(self):
        self._cache.clear()
        self.statusBar().showMessage("缓存已刷新", CacheConfig.STATUS_MESSAGE_DURATION)
    
    def _focus_export_tab(self):
        for i in range(self.tab_widget.count()):
            if "导出" in self.tab_widget.tabText(i):
                self.tab_widget.setCurrentIndex(i)
                return
    
    def _focus_search_box(self):
        self.search_input.setFocus()
        self.search_input.selectAll()

    def _create_left_panel(self) -> QFrame:
        left_panel = QFrame()
        left_panel.setObjectName("left_panel")
        left_layout = QVBoxLayout(left_panel)
        
        left_layout.addWidget(QLabel("🌞 光伏全场景管理", objectName="title"))
        left_layout.addWidget(QLabel("终极版 · 户用全额上网/工商业双模式", objectName="subtitle"))
        
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍 搜索项目")
        self.search_input.textChanged.connect(self.refresh_project_list)
        left_layout.addWidget(self.search_input)
        
        self.alert_label = QLabel()
        self.alert_label.setAlignment(Qt.AlignCenter)
        self.alert_label.hide()
        self.alert_label.mousePressEvent = lambda _: self._show_alert_detail()
        left_layout.addWidget(self.alert_label)
        
        left_layout.addWidget(QLabel("📋 项目列表"))
        self.project_list = QTreeWidget()
        self.project_list.setHeaderHidden(True)
        self.project_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.project_list.setAnimated(True)
        self.project_list.setIndentation(18)
        self.project_list.setStyleSheet("QTreeWidget { font-size: 12px; } QTreeWidget::item { padding: 4px 2px; }")
        self.refresh_project_list()
        
        if self.project_list.topLevelItemCount() > 0:
            first_group = self.project_list.topLevelItem(0)
            if first_group.childCount() > 0:
                self.project_list.setCurrentItem(first_group.child(0))
        
        left_layout.addWidget(self.project_list)
        
        btn_row = QHBoxLayout()
        self.btn_add = QPushButton("➕ 新增")
        self.btn_add.setShortcut("Ctrl+N")
        self.btn_delete = QPushButton("🗑️ 删除", objectName="danger")
        self.btn_delete.setShortcut("Ctrl+D")
        btn_row.addWidget(self.btn_add)
        btn_row.addWidget(self.btn_delete)
        left_layout.addLayout(btn_row)
        
        batch_row = QHBoxLayout()
        self.btn_select_all = QPushButton("☐ 全选")
        self.btn_select_all.setCheckable(True)
        self.btn_select_all.clicked.connect(self._toggle_select_all)
        self.btn_batch_export = QPushButton("📤 批量导出")
        self.btn_batch_export.clicked.connect(self._batch_export_projects)
        batch_row.addWidget(self.btn_select_all)
        batch_row.addWidget(self.btn_batch_export)
        left_layout.addLayout(batch_row)
        
        backup_row = QHBoxLayout()
        self.btn_backup = QPushButton("📦 手动备份")
        self.btn_restore = QPushButton("🔄 恢复备份")
        backup_row.addWidget(self.btn_backup)
        backup_row.addWidget(self.btn_restore)
        left_layout.addLayout(backup_row)
        
        db_row = QHBoxLayout()
        btn_db_backup = QPushButton("🗄️ 备份数据库")
        btn_db_backup.setMinimumHeight(26)
        btn_db_backup.clicked.connect(self._backup_database)
        btn_db_check = QPushButton("🔍 数据库检查")
        btn_db_check.setMinimumHeight(26)
        btn_db_check.clicked.connect(self._check_database_integrity)
        db_row.addWidget(btn_db_backup)
        db_row.addWidget(btn_db_check)
        left_layout.addLayout(db_row)
        
        self.btn_backup.clicked.connect(self.manual_backup)
        self.btn_restore.clicked.connect(self.restore_backup)
        
        return left_panel
    
    def _check_alerts(self):
        """检查库存告警"""
        try:
            low = get_low_stock_materials()
            if low:
                self.alert_label.setText(f"⚠️ {len(low)} 种物料库存不足，点击查看")
                self.alert_label.show()
            else:
                self.alert_label.hide()
        except Exception:
            self.alert_label.hide()

    def _show_alert_detail(self):
        """显示库存告警详情"""
        try:
            low = get_low_stock_materials()
            if low:
                msg = "\n".join(
                    f"  • {r['name']}: 库存 {r['stock']}, 预警线 {r['warning']}"
                    for r in low
                )
                show_warning_message(self, "库存告警详情", f"以下物料库存不足:\n\n{msg}")
            else:
                show_success_message(self, "库存正常", "所有物料库存充足")
        except Exception as e:
            show_warning_message(self, "查询失败", f"无法获取告警详情: {e}")
    
    def refresh_project_list(self):
        self.project_list.clear()

        keyword = self.search_input.text().strip().lower()
        filtered = [p for p in self.projects if not keyword or keyword in p.name.lower()]

        huyong_group = QTreeWidgetItem(self.project_list)
        huyong_group.setText(0, "🏠 户用光伏")
        gongshang_group = QTreeWidgetItem(self.project_list)
        gongshang_group.setText(0, "🏭 工商业光伏")

        # 批量取看板数据，避免每项目单独查 DB（N+1 防护）
        try:
            all_kb = kanban_service.list_all()
        except Exception:
            all_kb = {}

        for p in filtered:
            item = QTreeWidgetItem()
            kb = all_kb.get(p.name) or {}
            stages = kb.get("stages", {})
            # 阶段标签（与看板/概览单一来源）
            stage = current_stage_label(stages)
            # 板子容量摘要（如 "80×700W=56.00kW"）
            unit_w = parse_panel_watt(getattr(p.device, "pv_model", "") or "")
            capacity = format_capacity_summary(
                getattr(p.device, "pv_num", 0),
                unit_w,
                getattr(p, "kw", 0),
            )
            status_icon = "✅" if p.progress_info.is_completed else "🔄" if p.progress_info.is_progress else "⏳"
            tail = f"  {capacity}  ·  {stage}" if capacity else f"  ·  {stage}"
            item.setText(0, f"{status_icon} {p.name}{tail}")
            item.setData(0, Qt.UserRole, p)

            if p.type == "户用光伏":
                huyong_group.addChild(item)
            else:
                gongshang_group.addChild(item)

        self.project_list.expandAll()
    
    def _toggle_select_all(self, checked):
        """全选/取消全选"""
        for i in range(self.project_list.topLevelItemCount()):
            group = self.project_list.topLevelItem(i)
            for j in range(group.childCount()):
                group.child(j).setSelected(checked)
    
    def _batch_export_projects(self):
        """批量导出项目"""
        selected = []
        for i in range(self.project_list.topLevelItemCount()):
            group = self.project_list.topLevelItem(i)
            for j in range(group.childCount()):
                item = group.child(j)
                if item.isSelected():
                    selected.append(item.data(0, Qt.UserRole))

        if not selected:
            show_warning_message(self, "未选择项目", "请先选择要导出的项目")
            return

        folder = QFileDialog.getExistingDirectory(self, "选择导出目录", ROOT_PATH)
        if folder:
            count = self._svc.batch_export_projects(selected, folder)
            show_success_message(self, "导出成功", f"已成功导出 {count} 个项目")
    
    def manual_backup(self):
        try:
            backup_dir = self._svc.manual_backup()
            if backup_dir:
                show_success_message(self, "备份成功", f"备份文件已保存到:\n{backup_dir}")
            else:
                show_error_message(self, "备份失败", "备份过程中出现错误")
        except Exception as e:
            logger.error(f"备份失败: {e}", exc_info=True)
            show_error_message(self, "备份失败", f"备份异常: {e}")

    def restore_backup(self):
        backup_dir = QFileDialog.getExistingDirectory(self, "选择备份目录", BACKUP_PATH)
        if not backup_dir:
            return

        if confirm_action(self, "确认恢复", "恢复备份将覆盖当前所有数据，确定继续？"):
            try:
                if self._svc.restore_backup(backup_dir):
                    self._sync_project_data()
                    EventBus.instance().projects_updated.emit(self.projects)
                    self.refresh_project_list()
                    show_success_message(self, "恢复成功", "数据已从备份恢复")
                else:
                    show_error_message(self, "恢复失败", "恢复过程中出现错误")
            except Exception as e:
                logger.error(f"恢复备份失败: {e}", exc_info=True)
                show_error_message(self, "恢复失败", f"恢复异常: {e}")
    
    def add_project(self):
        """新增项目：弹出对话框选择名称和类型"""
        dialog = QDialog(self)
        dialog.setWindowTitle("新增项目")
        layout = QFormLayout(dialog)

        name_edit = QLineEdit()
        name_edit.setPlaceholderText("请输入项目名称")
        type_combo = QComboBox()
        type_combo.addItems(["户用光伏", "工商业光伏"])

        layout.addRow("项目名称", name_edit)
        layout.addRow("项目类型", type_combo)

        btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btn_box.accepted.connect(dialog.accept)
        btn_box.rejected.connect(dialog.reject)
        layout.addRow(btn_box)

        if dialog.exec() != QDialog.Accepted:
            return

        name = name_edit.text().strip()
        proj_type = type_combo.currentText()
        if not name:
            show_warning_message(self, "名称无效", "项目名称不能为空")
            return

        new_project = self._svc.add_project(name, proj_type)
        if new_project is None:
            show_warning_message(self, "项目已存在", "该项目名称已存在，请使用其他名称")
            return

        self._sync_project_data()
        self.refresh_project_list()

        for item in self._find_project_item(new_project):
            self.project_list.setCurrentItem(item)

    def _find_project_item(self, project):
        for i in range(self.project_list.topLevelItemCount()):
            group = self.project_list.topLevelItem(i)
            for j in range(group.childCount()):
                item = group.child(j)
                if item.data(0, Qt.UserRole) == project:
                    return [item]
        return []

    def delete_project(self):
        current = self.project_list.currentItem()
        if not current:
            show_warning_message(self, "未选择项目", "请先选择要删除的项目")
            return

        project = current.data(0, Qt.UserRole)
        if not project:
            return

        if confirm_action(self, "确认删除", f"确定删除项目「{project.name}」？此操作不可恢复！"):
            try:
                # 先删物理文件
                project_path = self.get_project_path()
                if os.path.exists(project_path):
                    delete_safety.safe_delete(project_path)

                # 再删数据库记录
                if self._svc.delete_project(project):
                    self._sync_project_data()
                    self.refresh_project_list()
                    self._tab_mgr.on_project_cleared()
                    self.current_project = None
                    show_success_message(self, "删除成功", "项目已删除")
            except Exception as e:
                show_error_message(self, "删除失败", str(e))
    
    def load_project_data(self, item):
        # N-F2：切换项目前先持久化当前项目，避免编辑后未保存即切换导致边缘丢失
        if self.current_project is not None:
            EventBus.instance().save_data_requested.emit()
        if not item:
            self.current_project = None
            self._tab_mgr.on_project_cleared()
            return
        
        project = item.data(0, Qt.UserRole)
        if not project:
            return
        
        self.current_project = project
        self._tab_mgr.on_project_changed(project)
    
    def _backup_database(self):
        """备份数据库"""
        backup_dir = self._svc.backup_database()
        if backup_dir:
            show_success_message(self, "备份成功", f"数据库已备份到:\n{backup_dir}")
        else:
            show_error_message(self, "备份失败", "备份过程中出现错误")

    def _check_database_integrity(self):
        """检查数据库完整性"""
        if self._svc.check_database_integrity():
            show_success_message(self, "检查完成", "数据库完整性检查通过")
        else:
            show_error_message(self, "检查失败", "数据库完整性检查未通过")

    # ====================== EventBus 连接 ======================

    def _connect_event_bus(self):
        """初始化事件总线：同步共享数据 + 连接信号。"""
        bus = EventBus.instance()

        # 同步项目列表（通过 signal，不直接存储到 EventBus）
        bus.projects_updated.emit(self.projects)

        # 数据持久化
        bus.save_data_requested.connect(self.save_data)
        bus.project_list_refresh_needed.connect(self.refresh_project_list)

        # 跨 Tab 协调
        bus.sync_device_from_tankan.connect(self._sync_device_from_tankan)
        bus.update_tankan_mode_needed.connect(self._update_tankan_mode)

        # 导出
        bus.export_statistics_report_requested.connect(self._export_handler.export_statistics_report)
        bus.export_requested.connect(self._export_handler.handle_export_request)

        # 缓存
        bus.cache_clear_requested.connect(self._cache_clear)

        # 状态栏
        bus.status_message.connect(self._on_status_message)
        bus.status_clear.connect(lambda: self.statusBar().clearMessage())

    def _on_status_message(self, message, timeout_ms=0):
        """状态栏消息处理。"""
        if timeout_ms > 0:
            self.statusBar().showMessage(message, timeout_ms)
        else:
            self.statusBar().showMessage(message)

    def _report_load_error(self):
        """启动后若 DB 加载失败，在状态栏持久提示，区分「真无数据」vs「加载失败」（R2-A）。

        ProjectService 在 __init__ 早期构造，彼时状态栏尚未订阅 EventBus，
        故不直接走信号，而在 UI 就绪后由本方法读取 _svc._load_error 并展示。
        """
        err = getattr(self._svc, "_load_error", None)
        if err:
            self.statusBar().showMessage(
                f"⚠️ 项目数据加载失败，已显示为空白（详情见日志）：{err}", 0
            )

    def _sync_device_from_tankan(self, silent=False):
        """从踏勘数据同步设备配置"""
        device_tab = self._tab_mgr.get_instance('device')
        tankan_tab = self._tab_mgr.get_instance('tankan')
        if device_tab and tankan_tab:
            device_tab._sync_device_from_tankan(silent)

    def _update_tankan_mode(self):
        """更新踏勘模式"""
        tankan_tab = self._tab_mgr.get_instance('tankan')
        if tankan_tab:
            tankan_tab.update_mode()


def main():
    """启动经典管理工具（通过 launcher 统一入口）"""
    sys.excepthook = _global_except_hook
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    
    window = PVAllInOne()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    # 直接运行 main.py 时，提示推荐使用 launcher.py
    print("=" * 60)
    print("  ☀️ 光伏智云管理系统")
    print("  推荐通过 launcher.py 启动以选择工具模式")
    print("=" * 60)
    print()
    main()
