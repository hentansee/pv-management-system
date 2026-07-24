"""
项目数据服务 — ProjectService
从 main.py PVAllInOne 提取的数据持久化与项目操作逻辑

职责：
- 项目 CRUD（创建、读取、更新、删除）
- 数据持久化（SQLite 读写、旧 JSON 迁移）
- 备份/恢复
- 数据库完整性检查
- 批量导出
"""

import os
import json
import shutil
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any

from models import Project
from config import ROOT_PATH, BACKUP_PATH, DATA_FILE, DB_NAME, INVENTORY_DB_NAME, PROJECT_ROOT
from services.kanban_service import list_all as _kanban_list_all
from services.kanban_engine import STATUS_DONE, STATUS_DOING
from cache_manager import cache


@dataclass
class ProjectCostData:
    """项目成本数据的结构化聚合（深模块打包，避免 tabs 层裸调 4 次 db）"""
    project_name: str
    materials_summary: List[Dict[str, Any]] = field(default_factory=list)
    material_total: float = 0.0
    materials_detail: List[Dict[str, Any]] = field(default_factory=list)
    eng_payments: List[Dict[str, Any]] = field(default_factory=list)
    inter_payments: List[Dict[str, Any]] = field(default_factory=list)
    misc_payments: List[Dict[str, Any]] = field(default_factory=list)

# 项目根目录统一走 config.PROJECT_ROOT（避免重复计算根目录）
from event_bus import EventBus
from logging_config import log_exception

logger = logging.getLogger(__name__)


def get_projects_names() -> List[str]:
    """轻量获取全部项目名。

    UI（库存 tab 下拉框等）只需项目名时调用本函数，
    避免每次 new ProjectService() 全量反序列化全部 Project 对象。
    内部走 db.projects.list_projects()（仅 SELECT id/name，开销极小）。
    """
    from db import projects as _db_projects
    return [p["name"] for p in _db_projects.list_projects()]


class ProjectService:
    """项目数据服务 — 纯业务逻辑，不依赖 QWidget"""

    def __init__(self):
        self._project_index: Dict[str, Project] = {}
        self._load_error: Optional[str] = None  # DB 加载失败信息（None=成功/真无数据）
        self.projects: List[Project] = self.load_data()

    # ====================== 数据加载/保存 ======================

    @staticmethod
    def _sync_progress_info_from_kanban(projects: List[Project]) -> None:
        """从看板（7 阶段）派生每个 Project 的 progress_info 布尔字段。

        单一事实来源：项目信息 Tab 已删除进度卡片，原由 UI 触发的同步改为
        加载时统一派生。批量走 kanban_service.list_all() 避免 N+1。
        """
        if not projects:
            return
        try:
            all_kb = _kanban_list_all()
        except Exception as e:  # kanban 表未就绪时静默跳过
            logger.debug("kanban list_all 失败，跳过 progress_info 派生: %s", e)
            return
        for p in projects:
            kb = all_kb.get(p.name)
            if not kb:
                continue
            stages = kb.get("stages", {})
            if not stages:
                continue
            p.progress_info.is_completed = all(v == STATUS_DONE for v in stages.values())
            p.progress_info.is_progress = any(v == STATUS_DOING for v in stages.values())

    @log_exception(suppress=True, default_return=[])
    def load_data(self) -> List[Project]:
        """从 SQLite 加载项目数据，首次启动时自动迁移旧 JSON"""
        from db import (list_projects_full, save_project,
                        clear_last_db_error, get_last_db_error)  # type: ignore[import-untyped]

        # 清除上一次 DB 错误信号后加载；DB 层异常会被 _db_error_handler 吞成
        # 默认值并记录到 last_db_error，供上层区分「真无数据」vs「加载失败」（R2-A）
        clear_last_db_error()
        full = list_projects_full()
        if full:
            projects = []
            for item in full:
                data = item.get('data')
                if data:
                    projects.append(Project.from_dict(data))
            self._project_index = {p.name.lower(): p for p in projects}
            self._sync_progress_info_from_kanban(projects)
            self._load_error = get_last_db_error()
            return projects

        # SQLite 为空，尝试从旧 JSON 迁移
        json_path = os.path.join(PROJECT_ROOT, DATA_FILE)
        if os.path.exists(json_path):
            with open(json_path, 'r', encoding='utf-8') as f:
                json_data = json.load(f)

            projects = [Project.from_dict(item) for item in json_data]

            for p in projects:
                save_project(p.name, p.name, p.to_dict())

            # 保留 JSON 备份
            backup_path = json_path + '.bak'
            shutil.move(json_path, backup_path)

            self._project_index = {p.name.lower(): p for p in projects}
            self._sync_progress_info_from_kanban(projects)
            self._load_error = get_last_db_error()
            return projects

        self._load_error = get_last_db_error()
        return []

    @log_exception(suppress=False)
    def save_data(self) -> None:
        """保存所有项目到 SQLite，同步清理已删除项目。

        批量写入走 db.save_projects（单连接单事务，整体原子），
        避免旧实现逐条 commit 导致的"部分落库"风险（P1 止血）。
        """
        from db import save_projects, list_projects, delete_project as db_delete

        # 单事务批量 upsert
        save_projects([
            {'id': p.name, 'name': p.name, 'data': p.to_dict()}
            for p in self.projects
        ])

        # 清理 DB 中已不在内存列表的项目
        current_names = {p.name for p in self.projects}
        for db_p in list_projects():
            if db_p['name'] not in current_names:
                db_delete(db_p['id'])

    # ====================== 项目 CRUD ======================

    def add_project(self, name: str, proj_type: str = "户用光伏") -> Optional[Project]:
        """新建项目，返回 Project 实例或 None（已存在时）

        Args:
            name: 项目名称
            proj_type: "户用光伏" 或 "工商业光伏"
        """
        name = name.strip()
        if not name:
            return None
        if name.lower() in self._project_index:
            return None

        new_project = Project(name=name, type=proj_type)
        self.projects.append(new_project)
        self._project_index[name.lower()] = new_project
        self.save_data()
        return new_project

    def delete_project(self, project: Project) -> bool:
        """删除指定项目"""
        if project not in self.projects:
            return False
        self.projects.remove(project)
        self._project_index.pop(project.name.lower(), None)
        self.save_data()
        return True

    def get_project_by_name(self, name: str) -> Optional[Project]:
        """按名称查找项目"""
        return self._project_index.get(name.strip().lower())

    def find_projects(self, keyword: str = "") -> List[Project]:
        """按关键词搜索项目"""
        if not keyword:
            return self.projects
        kw = keyword.strip().lower()
        return [p for p in self.projects if kw in p.name.lower()]

    # ====================== 备份/恢复 ======================

    def _copy_databases(self, backup_dir: str) -> None:
        """将主数据库与库存数据库复制到指定备份目录"""
        os.makedirs(backup_dir, exist_ok=True)
        db_path = os.path.join(PROJECT_ROOT, DB_NAME)
        if os.path.exists(db_path):
            shutil.copy2(db_path, os.path.join(backup_dir, DB_NAME))
        inv_path = os.path.join(PROJECT_ROOT, INVENTORY_DB_NAME)
        if os.path.exists(inv_path):
            shutil.copy2(inv_path, os.path.join(backup_dir, INVENTORY_DB_NAME))

    @log_exception(suppress=False)
    def manual_backup(self) -> Optional[str]:
        """创建手动备份，返回备份目录路径"""
        backup_dir = os.path.join(
            BACKUP_PATH,
            f"手动备份_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )
        self._copy_databases(backup_dir)
        return backup_dir

    @log_exception(suppress=False)
    def restore_backup(self, backup_dir: str) -> bool:
        """从备份恢复数据，返回是否成功"""
        db_file = os.path.join(backup_dir, DB_NAME)
        if not os.path.exists(db_file):
            logger.error(f"备份目录中未找到数据库文件: {db_file}")
            return False

        from db import close_pool
        close_pool()

        shutil.copy2(db_file, os.path.join(PROJECT_ROOT, DB_NAME))
        inv_file = os.path.join(backup_dir, INVENTORY_DB_NAME)
        if os.path.exists(inv_file):
            shutil.copy2(inv_file, os.path.join(PROJECT_ROOT, INVENTORY_DB_NAME))

        # 重新加载数据
        self.projects = self.load_data()
        EventBus.instance().projects_updated.emit(self.projects)
        return True

    # ====================== 数据库维护 ======================

    def backup_database(self) -> Optional[str]:
        """备份数据库文件，返回备份目录路径"""
        backup_dir = os.path.join(
            BACKUP_PATH,
            f"数据库备份_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )
        self._copy_databases(backup_dir)
        return backup_dir

    @log_exception(suppress=True, default_return=False)
    def check_database_integrity(self) -> bool:
        """检查数据库完整性"""
        from db import get_connection
        with get_connection() as conn:
            conn.execute("SELECT COUNT(*) FROM projects")
        return True

    # ====================== 批量操作 ======================

    def batch_export_projects(self, selected: List[Project], folder: str) -> int:
        """批量导出项目到文件夹，返回导出的项目数"""
        count = 0
        for p in selected:
            project_dir = os.path.join(folder, p.name)
            os.makedirs(project_dir, exist_ok=True)
            with open(os.path.join(project_dir, "project.json"), 'w', encoding='utf-8') as f:
                json.dump(p.to_dict(), f, ensure_ascii=False, indent=2)
            count += 1
        return count

    # ====================== 项目级数据查询 ======================

    @staticmethod
    @cache(ttl=120)
    def get_project_cost_data(project_name: str) -> ProjectCostData:
        """获取项目成本全量数据的结构化聚合（深模块打包）。

        加 TTL 缓存：同一项目 120s 内复用，避免成本 Tab 每次
        渲染重复聚合（约 18 次查询）。缓存随主窗口保存数据
        （EventBus.cache_clear_requested）统一失效，不会展示陈旧值。
        """
        from db import (
            get_project_materials_summary,
            get_project_material_total,
            get_project_materials_detail,
            get_payments,
            PAY_TYPE_ENGINEERING,
            PAY_TYPE_INTERMEDIARY,
            PAY_TYPE_MISC,
        )
        return ProjectCostData(
            project_name=project_name,
            materials_summary=get_project_materials_summary(project_name),
            material_total=get_project_material_total(project_name),
            materials_detail=get_project_materials_detail(project_name),
            eng_payments=get_payments(project_name, PAY_TYPE_ENGINEERING),
            inter_payments=get_payments(project_name, PAY_TYPE_INTERMEDIARY),
            misc_payments=get_payments(project_name, PAY_TYPE_MISC),
        )

    def get_project_path(self, project: Project) -> str:
        """获取项目文件目录路径（自动过滤文件名非法字符）"""
        from utils import remove_invalid_chars
        return os.path.join(ROOT_PATH, remove_invalid_chars(project.name)) if project else ""

