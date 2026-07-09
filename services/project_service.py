# -*- coding: utf-8 -*-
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
from datetime import datetime
from typing import Optional, List, Dict, Any

from models import Project
from config import ROOT_PATH, BACKUP_PATH, DATA_FILE

# 项目根目录（config 包的父目录）
_PROJECT_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from event_bus import EventBus
from logging_config import log_exception

logger = logging.getLogger(__name__)


class ProjectService:
    """项目数据服务 — 纯业务逻辑，不依赖 QWidget"""

    def __init__(self):
        self._project_index: Dict[str, Project] = {}
        self.projects: List[Project] = self.load_data()

    # ====================== 数据加载/保存 ======================

    @log_exception(suppress=True, default_return=[])
    def load_data(self) -> List[Project]:
        """从 SQLite 加载项目数据，首次启动时自动迁移旧 JSON"""
        from db import list_projects, load_project, save_project  # type: ignore[import-untyped]

        db_projects: List[Dict[str, Any]] = list_projects()
        if db_projects:
            projects = []
            for item in db_projects:
                data = load_project(item['id'])
                if data:
                    projects.append(Project.from_dict(data))
            self._project_index = {p.name.lower(): p for p in projects}
            return projects

        # SQLite 为空，尝试从旧 JSON 迁移
        json_path = os.path.join(_PROJECT_BASE_DIR, DATA_FILE)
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
            return projects

        return []

    @log_exception(suppress=False)
    def save_data(self) -> None:
        """保存所有项目到 SQLite，同步清理已删除项目"""
        from db import save_project, list_projects, delete_project as db_delete

        for p in self.projects:
            save_project(p.name, p.name, p.to_dict())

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

    @log_exception(suppress=False)
    def manual_backup(self) -> Optional[str]:
        """创建手动备份，返回备份目录路径"""
        backup_dir = os.path.join(
            BACKUP_PATH,
            f"手动备份_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )
        os.makedirs(backup_dir, exist_ok=True)

        db_path = os.path.join(_PROJECT_BASE_DIR, "pv_data.db")
        if os.path.exists(db_path):
            shutil.copy2(db_path, os.path.join(backup_dir, "pv_data.db"))

        inv_path = os.path.join(_PROJECT_BASE_DIR, "inventory.db")
        if os.path.exists(inv_path):
            shutil.copy2(inv_path, os.path.join(backup_dir, "inventory.db"))

        return backup_dir

    @log_exception(suppress=False)
    def restore_backup(self, backup_dir: str) -> bool:
        """从备份恢复数据，返回是否成功"""
        db_file = os.path.join(backup_dir, "pv_data.db")
        if not os.path.exists(db_file):
            logger.error(f"备份目录中未找到数据库文件: {db_file}")
            return False

        from db import close_pool
        close_pool()

        shutil.copy2(db_file, os.path.join(_PROJECT_BASE_DIR, "pv_data.db"))
        inv_file = os.path.join(backup_dir, "inventory.db")
        if os.path.exists(inv_file):
            shutil.copy2(inv_file, os.path.join(_PROJECT_BASE_DIR, "inventory.db"))

        # 重新加载数据
        self.projects = self.load_data()
        EventBus.instance().projects_list = self.projects
        return True

    # ====================== 数据库维护 ======================

    def backup_database(self) -> Optional[str]:
        """备份数据库文件，返回备份目录路径"""
        backup_dir = os.path.join(
            BACKUP_PATH,
            f"数据库备份_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )
        os.makedirs(backup_dir, exist_ok=True)
        # 备份主数据库
        db_path = os.path.join(_PROJECT_BASE_DIR, "pv_data.db")
        if os.path.exists(db_path):
            shutil.copy2(db_path, os.path.join(backup_dir, "pv_data.db"))
        # 兼容旧版 inventory.db（可能已迁移不存在）
        inv_path = os.path.join(_PROJECT_BASE_DIR, "inventory.db")
        if os.path.exists(inv_path):
            shutil.copy2(inv_path, os.path.join(backup_dir, "inventory.db"))
        return backup_dir

    @log_exception(suppress=True, default_return=False)
    def check_database_integrity(self) -> bool:
        """检查数据库完整性"""
        from db import get_pool
        pool = get_pool()
        with pool.connection() as conn:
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

    def get_project_path(self, project: Project) -> str:
        """获取项目文件目录路径（自动过滤文件名非法字符）"""
        from utils import remove_invalid_chars
        return os.path.join(ROOT_PATH, remove_invalid_chars(project.name)) if project else ""

    @staticmethod
    def get_materials_stats() -> Dict[str, Any]:
        """获取库存统计（总库存数 + 预警数），供仪表盘使用"""
        from db import get_materials_stats
        return get_materials_stats()

    @staticmethod
    def get_project_materials_summary(project_id: int) -> List[Dict[str, Any]]:
        """获取项目材料成本汇总"""
        from db import get_project_materials_summary
        return get_project_materials_summary(project_id)

    @staticmethod
    def get_project_materials_detail(project_id: int) -> List[Dict[str, Any]]:
        """获取项目材料明细"""
        from db import get_project_materials_detail
        return get_project_materials_detail(project_id)

    @staticmethod
    def get_project_material_total(project_id: int) -> float:
        """获取项目材料总金额"""
        from db import get_project_material_total
        return get_project_material_total(project_id)
