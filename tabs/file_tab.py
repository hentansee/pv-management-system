import os
import logging
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QLabel, QPushButton,
    QProgressBar, QFileDialog, QListWidgetItem, QFileIconProvider
)
from PySide6.QtGui import QPixmap, QIcon
from PySide6.QtCore import Qt, QFileInfo, QSize, QTimer
from tabs.base_tab import BaseTab
from utils import show_warning_message, show_error_message, show_success_message, confirm_action
import delete_safety
from event_bus import EventBus
from config import ROOT_PATH
from ui.widgets import DragDropListWidget
from ui.threads import FileImportThread
from storage.file_storage import allowed_file, MAX_UPLOAD_SIZE

TANKAN_PHOTO_TIPS = "📷 踏勘照片规范：\n• 东/南/西/北四个方向各拍摄1张远景照\n• 屋顶正面全景照1张\n• 遮挡物近照（如有）\n• 电表箱/配电室照片\n• 建议分辨率：1920×1080"
IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tif', '.tiff'}
THUMBNAIL_SIZE = 128
THUMBNAIL_CACHE_MAX = 500

logger = logging.getLogger(__name__)

class FileTab(BaseTab):
    def __init__(self, parent=None):
        # 在 super().__init__ 之前初始化，因为 BaseTab.__init__ 会调用 set_project
        self._icon_provider = QFileIconProvider()
        self._thumbnail_cache = {}
        self._current_folder = ""
        self._refresh_timer = QTimer()
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.timeout.connect(self._do_refresh)
        super().__init__(parent=parent)
    
    def init_ui(self):
        w = QWidget()
        l = QVBoxLayout(self)
        l.setContentsMargins(8, 8, 8, 8)
        l.setSpacing(6)
        
        self.file_cate = QComboBox()
        self.file_cate.addItems(["踏勘","备案","电网","设计","施工","并网","合同","照片","图纸","验收","身份证","房产证","发票","证书"])
        
        self.file_photo_tips = QLabel(TANKAN_PHOTO_TIPS)
        self.file_photo_tips.setWordWrap(True)
        self.file_photo_tips.setStyleSheet("""
            background: linear-gradient(135deg, #eff6ff, #dbeafe);
            border: 1px solid #93c5fd;
            border-radius: 6px;
            padding: 10px 14px;
            font-size: 12px;
            color: #1e40af;
            line-height: 1.6;
        """)
        self.file_photo_tips.setVisible(False)
        
        self.file_list = DragDropListWidget()
        self.file_list.file_dropped.connect(self.on_files_dropped)
        self.file_list.doubleClicked.connect(self.open_file)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        
        btn_row = QHBoxLayout()
        self.btn_select_all = QPushButton("✅ 全选文件")
        self.btn_select_all.setShortcut("Ctrl+A")
        btn_upload = QPushButton("📎 上传文件")
        btn_upload_folder = QPushButton("📁 上传文件夹")
        btn_open = QPushButton("📄 打开选中")
        btn_del_file = QPushButton("🗑️ 删除选中", objectName="danger")
        
        btn_row.addWidget(self.btn_select_all)
        btn_row.addWidget(btn_upload)
        btn_row.addWidget(btn_upload_folder)
        btn_row.addWidget(btn_open)
        btn_row.addWidget(btn_del_file)
        
        l.addWidget(QLabel("💡 支持拖拽文件/文件夹导入 | 双击打开文件"))
        l.addWidget(self.file_cate)
        l.addWidget(self.file_photo_tips)
        l.addWidget(self.file_list, stretch=1)
        l.addWidget(self.progress_bar)
        l.addLayout(btn_row)
        
        self.btn_select_all.clicked.connect(lambda: self.file_list.selectAll())
        btn_upload.clicked.connect(self.upload_file)
        btn_upload_folder.clicked.connect(self.upload_folder)
        btn_open.clicked.connect(self.open_file)
        btn_del_file.clicked.connect(self.batch_delete_files)
        self.file_cate.currentTextChanged.connect(self._on_file_category_changed)
    
    def _on_file_category_changed(self, category):
        if hasattr(self, 'file_photo_tips'):
            self.file_photo_tips.setVisible(category == "踏勘")
        # 切换分类时清空缩略图缓存，避免跨分类累积
        self._thumbnail_cache.clear()
        # 防抖：连续切换分类时只刷新最后一次
        self._refresh_timer.start(50)
    
    def refresh_file_list(self):
        """外部调用时直接刷新"""
        self._do_refresh()
    
    def _do_refresh(self):
        """实际刷新逻辑"""
        self.file_list.clear()
        if not self.project:
            return
        
        folder = os.path.join(self.get_project_path(), self.file_cate.currentText())
        if not os.path.isdir(folder):
            self._current_folder = ""
            return
        
        self._current_folder = folder
        
        # 第一步：快速填充列表（纯文件名 + 文件图标，无缩略图加载）
        items_to_thumbnail = []  # 记录需要异步生成缩略图的文件
        for f in os.listdir(folder):
            file_path = os.path.join(folder, f)
            if not os.path.isfile(file_path):
                continue
            
            _, ext = os.path.splitext(f)
            ext = ext.lower()
            
            if ext in IMAGE_EXTENSIONS:
                # 优先从缓存取缩略图
                cached = self._thumbnail_cache.get(file_path)
                if cached is not None:
                    icon = cached
                else:
                    file_info = QFileInfo(file_path)
                    icon = self._icon_provider.icon(file_info)
                    items_to_thumbnail.append((file_path, f))
            else:
                file_info = QFileInfo(file_path)
                icon = self._icon_provider.icon(file_info)
            
            item = QListWidgetItem(icon, f)
            item.setSizeHint(QSize(THUMBNAIL_SIZE + 22, THUMBNAIL_SIZE + 22))
            self.file_list.addItem(item)
        
        # 第二步：异步加载图片缩略图（不阻塞界面）
        if items_to_thumbnail:
            QTimer.singleShot(10, lambda: self._load_thumbnails_batch(items_to_thumbnail))
    
    def _load_thumbnails_batch(self, items):
        """批量后台加载缩略图，每次加载一张后更新界面"""
        if not items:
            return
        
        file_path, file_name = items[0]
        try:
            pixmap = QPixmap(file_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(
                    THUMBNAIL_SIZE, THUMBNAIL_SIZE,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                icon = QIcon(scaled)
                self._thumbnail_cache[file_path] = icon
                # 更新已存在的列表项图标
                for i in range(self.file_list.count()):
                    if self.file_list.item(i).text() == file_name:
                        self.file_list.item(i).setIcon(icon)
                        break
        except Exception:
            logger.warning(f"缩略图加载失败: {file_path}", exc_info=True)
        
        # 继续加载下一张
        QTimer.singleShot(1, lambda: self._load_thumbnails_batch(items[1:]))
    
    def on_files_dropped(self, paths):
        if not self.project:
            show_warning_message(self, "选择项目", "请先选择项目！")
            return
        
        invalid = []
        for p in paths:
            if os.path.isfile(p) and not allowed_file(os.path.basename(p)):
                invalid.append(os.path.basename(p))
        if invalid:
            show_error_message(self, "文件类型不允许",
                               f"以下文件类型不在白名单中:\n" + "\n".join(invalid))
            return
        
        dst = os.path.join(self.get_project_path(), self.file_cate.currentText())
        self.start_import(paths, dst)
    
    def upload_file(self):
        if not self.project: 
            show_warning_message(self, "选择项目", "请先选择项目！")
            return
        
        files, _ = QFileDialog.getOpenFileNames()
        if not files: return
        
        invalid = [os.path.basename(f) for f in files if not allowed_file(os.path.basename(f))]
        if invalid:
            show_error_message(self, "文件类型不允许",
                               f"以下文件类型不在白名单中:\n" + "\n".join(invalid))
            return
        
        # 检查文件大小
        oversized = []
        for f in files:
            size = os.path.getsize(f)
            if size > MAX_UPLOAD_SIZE:
                oversized.append(f"{os.path.basename(f)} ({size/1024/1024:.1f}MB)")
        if oversized:
            show_error_message(self, "文件过大",
                               f"以下文件超过 {MAX_UPLOAD_SIZE/1024/1024:.0f}MB:\n" + "\n".join(oversized))
            return
        
        dst = os.path.join(self.get_project_path(), self.file_cate.currentText())
        self.start_import(files, dst)
    
    def upload_folder(self):
        if not self.project: 
            show_warning_message(self, "选择项目", "请先选择项目！")
            return
        
        folder = QFileDialog.getExistingDirectory()
        if not folder: return
        
        dst = os.path.join(self.get_project_path(), self.file_cate.currentText())
        # 文件夹导入时不逐个校验文件，由线程内处理
        self.start_import([folder], dst)
    
    def start_import(self, paths, dst):
        EventBus.instance().status_message.emit("正在导入文件...", 0)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        
        self.import_thread = FileImportThread(paths, dst)
        self.import_thread.finished.connect(self.on_import_finished)
        self.import_thread.progress.connect(self.progress_bar.setValue)
        self.import_thread.start()
    
    def on_import_finished(self):
        self.refresh_file_list()
        self.progress_bar.setVisible(False)
        EventBus.instance().status_message.emit("文件导入完成！", 2000)
        show_success_message(self, "导入成功", "文件导入完成！")
    
    def open_file(self):
        item = self.file_list.currentItem()
        if not item: 
            show_warning_message(self, "选择文件", "请选择要打开的文件！")
            return
        
        path = os.path.join(self.get_project_path(), self.file_cate.currentText(), item.text())
        if os.path.exists(path):
            os.startfile(path)
        else:
            show_error_message(self, "文件不存在", "所选文件已被删除或移动！")
    
    def batch_delete_files(self):
        if not self.project or not self.file_list.selectedItems():
            show_warning_message(self, "选择文件", "请选择要删除的文件！")
            return
        
        if confirm_action(self, "确认删除", "确定删除选中的文件？"):
            for item in self.file_list.selectedItems():
                path = os.path.join(self.get_project_path(), self.file_cate.currentText(), item.text())
                if os.path.exists(path):
                    try:
                        delete_safety.safe_delete(path)
                    except Exception as e:
                        show_error_message(self, "删除失败", f"文件「{item.text()}」删除失败：{str(e)}")
            self.refresh_file_list()
            show_success_message(self, "删除成功", "选中文件已删除！")
    
    def get_project_path(self):
        """返回项目文件存储目录: ./光伏项目库/{项目名称}（自动过滤非法字符）"""
        if self.project:
            from utils import remove_invalid_chars
            return os.path.join(ROOT_PATH, remove_invalid_chars(self.project.name))
        return ""
    
    def set_project(self, project):
        self.project = project
        self._thumbnail_cache.clear()
        self._trim_thumbnail_cache()
        self.refresh_file_list()

    def _trim_thumbnail_cache(self):
        """限制缩略图缓存大小，防止内存泄漏"""
        if len(self._thumbnail_cache) > THUMBNAIL_CACHE_MAX:
            keys = list(self._thumbnail_cache.keys())
            for k in keys[:-THUMBNAIL_CACHE_MAX // 2]:
                del self._thumbnail_cache[k]

    def load_data(self):
        self.refresh_file_list()
    
    def save_data(self):
        pass
    
    def clear(self):
        self.file_list.clear()