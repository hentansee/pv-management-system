# -*- coding: utf-8 -*-
"""
项目数据 CRUD
"""
import json
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any

from db.pool import get_connection

logger = logging.getLogger(__name__)


def save_project(project_id: str, name: str, data: Dict[str, Any]) -> bool:
    """保存项目"""
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            now = datetime.now().isoformat()
            cursor.execute('''
                INSERT OR REPLACE INTO projects (id, name, data, created_at, updated_at)
                VALUES (?, ?, ?, COALESCE((SELECT created_at FROM projects WHERE id=?), ?), ?)
            ''', (project_id, name, json.dumps(data, ensure_ascii=False), project_id, now, now))
            conn.commit()
        return True
    except Exception as e:
        logger.error(f"保存项目失败: {e}")
        return False


def load_project(project_id: str) -> Optional[Dict[str, Any]]:
    """加载项目"""
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT data FROM projects WHERE id = ?', (project_id,))
            row = cursor.fetchone()
            if row:
                return json.loads(row['data'])
            return None
    except Exception as e:
        logger.error(f"加载项目失败: {e}")
        return None


def delete_project(project_id: str) -> bool:
    """删除项目"""
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM inventory WHERE project_id = ?', (project_id,))
            cursor.execute('DELETE FROM projects WHERE id = ?', (project_id,))
            conn.commit()
        return True
    except Exception as e:
        logger.error(f"删除项目失败: {e}")
        return False


def list_projects() -> List[Dict[str, Any]]:
    """列出所有项目"""
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT id, name, created_at, updated_at FROM projects ORDER BY updated_at DESC')
            rows = cursor.fetchall()
            return [{
                'id': row['id'],
                'name': row['name'],
                'created_at': row['created_at'],
                'updated_at': row['updated_at']
            } for row in rows]
    except Exception as e:
        logger.error(f"列出项目失败: {e}")
        return []


def project_exists(project_id: str) -> bool:
    """检查项目是否存在"""
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT 1 FROM projects WHERE id = ?', (project_id,))
            return cursor.fetchone() is not None
    except Exception as e:
        logger.error(f"检查项目存在失败: {e}")
        return False
