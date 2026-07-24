"""
项目数据 CRUD
"""
import json
from datetime import datetime
from typing import Optional, List, Dict, Any

from db.pool import get_connection
from db._error import _db_error_handler


@_db_error_handler(default_return=False)
def save_project(project_id: str, name: str, data: Dict[str, Any]) -> bool:
    """保存项目"""
    with get_connection() as conn:
        cursor = conn.cursor()
        now = datetime.now().isoformat()
        cursor.execute('''
            INSERT OR REPLACE INTO projects (id, name, data, created_at, updated_at)
            VALUES (?, ?, ?, COALESCE((SELECT created_at FROM projects WHERE id=?), ?), ?)
        ''', (project_id, name, json.dumps(data, ensure_ascii=False), project_id, now, now))
        conn.commit()
    return True


@_db_error_handler(default_return=False)
def save_projects(projects: List[Dict[str, Any]]) -> bool:
    """批量保存项目（单连接单事务，整体原子）。

    与逐条 save_project 不同：本函数在同一个 with 块内完成全部写入，
    with 退出时统一 commit；任一插入失败则整体 rollback，避免"部分落库"。
    projects 元素为 {'id', 'name', 'data'(dict)}。
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        now = datetime.now().isoformat()
        for item in projects:
            project_id = item['id']
            name = item['name']
            data = item['data']
            cursor.execute('''
                INSERT OR REPLACE INTO projects (id, name, data, created_at, updated_at)
                VALUES (?, ?, ?, COALESCE((SELECT created_at FROM projects WHERE id=?), ?), ?)
            ''', (project_id, name, json.dumps(data, ensure_ascii=False), project_id, now, now))
    return True


@_db_error_handler(default_return=False)
def rename_project(old_name: str, new_name: str) -> bool:
    """事务化重命名项目，并级联更新所有以 project.name 为外键的表，避免孤儿行。

    项目改名时，``projects`` 表主键（id=name）与所有依赖表
    （inventory / stock_transactions / project_materials / project_payments 的
    project_id 列，project_kanban 的 project_name 主键）必须同步更新，否则
    旧数据查不到形成孤儿行。单连接单事务，整体原子。
    """
    if not old_name or not new_name or old_name == new_name:
        return True
    with get_connection() as conn:
        cur = conn.cursor()
        # 改名同步更新父表主键(id=name)与子表外键(project_id/project_name)。
        # 先改父后改子时，SQLite 的 immediate FK 检查会误报约束失败，
        # 故临时关闭 FK 检查；本函数保证所有表最终一致。
        cur.execute("PRAGMA foreign_keys=OFF")
        # 自身主键
        cur.execute(
            "UPDATE projects SET id=?, name=? WHERE id=?",
            (new_name, new_name, old_name),
        )
        # 依赖表 project_id 外键（S3：表名白名单化，切断拼接注入）
        _SAFE_RENAME_TABLES = {
            "inventory", "stock_transactions", "project_materials", "project_payments",
        }
        for tbl in ("inventory", "stock_transactions", "project_materials", "project_payments"):
            if tbl not in _SAFE_RENAME_TABLES:
                raise ValueError(f"不允许更新的表: {tbl}")
            cur.execute(
                f"UPDATE {tbl} SET project_id=? WHERE project_id=?",
                (new_name, old_name),
            )
        # 看板以 project_name 为主键
        cur.execute(
            "UPDATE project_kanban SET project_name=? WHERE project_name=?",
            (new_name, old_name),
        )
        cur.execute("PRAGMA foreign_keys=ON")
    return True


@_db_error_handler(default_return=None)
def load_project(project_id: str) -> Optional[Dict[str, Any]]:
    """加载项目"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT data FROM projects WHERE id = ?', (project_id,))
        row = cursor.fetchone()
        if row:
            return json.loads(row['data'])
        return None


@_db_error_handler(default_return=False)
def delete_project(project_id: str) -> bool:
    """删除项目"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM projects WHERE id = ?', (project_id,))
        conn.commit()
    return True


@_db_error_handler(default_return=[])
def list_projects() -> List[Dict[str, Any]]:
    """列出所有项目"""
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


@_db_error_handler(default_return=[])
def list_projects_full() -> List[Dict[str, Any]]:
    """列出所有项目（含 data 反序列化），单次查询避免 N+1。

    返回 [{id, name, data(dict)}]，data 已 json.loads。
    替代 ``list_projects()`` + 逐条 ``load_project(id)`` 的 N+1 模式，
    供 load_data 等需全量反序列化的场景使用。
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT id, name, data FROM projects ORDER BY updated_at DESC')
        rows = cursor.fetchall()
        return [{
            'id': row['id'],
            'name': row['name'],
            'data': json.loads(row['data']) if row['data'] else None,
        } for row in rows]


@_db_error_handler(default_return=False)
def project_exists(project_id: str) -> bool:
    """检查项目是否存在"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT 1 FROM projects WHERE id = ?', (project_id,))
        return cursor.fetchone() is not None
