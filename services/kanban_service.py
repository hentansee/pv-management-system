"""
看板数据持久化服务 — 光伏智云集成自光伏管理系统 pv_solar_manager。

设计要点：
- 看板状态（7 阶段 / 子步骤）作为项目独立维度存储，不污染 Project 核心模型。
- 直接复用 services.kanban_engine 的纯逻辑（new_project / normalize_project）。
- 数据落在 pv_data.db 的 project_kanban 表（project_name 主键），
  与项目主数据同一库，保证一致性与备份单一来源。

移植说明：
- 源项目看板数据存于独立 JSON（materials 存储适配层），本服务改为 SQLite 表，
  以便与目标整体存储策略一致、支持事务、可被其它 Tab / 导出复用。
"""
import json
from typing import Dict

from db import get_connection
from services.kanban_engine import new_project, normalize_project


def _ensure_table(conn) -> None:
    conn.execute(
        """CREATE TABLE IF NOT EXISTS project_kanban (
            project_name TEXT PRIMARY KEY,
            data TEXT NOT NULL
        )"""
    )


def get_kanban(project_name: str) -> dict:
    """取得某项目的看板数据；不存在返回默认新结构（已归一化）。"""
    with get_connection() as conn:
        _ensure_table(conn)
        row = conn.execute(
            "SELECT data FROM project_kanban WHERE project_name = ?",
            (project_name,),
        ).fetchone()
    if row is None:
        return new_project(name=project_name)
    try:
        data = json.loads(row[0])
    except (json.JSONDecodeError, TypeError):
        return new_project(name=project_name)
    return normalize_project(data)


def save_kanban(project_name: str, data: dict) -> None:
    """保存（upsert）某项目的看板数据。"""
    with get_connection() as conn:
        _ensure_table(conn)
        conn.execute(
            "INSERT INTO project_kanban(project_name, data) VALUES (?, ?) "
            "ON CONFLICT(project_name) DO UPDATE SET data = excluded.data",
            (project_name, json.dumps(normalize_project(data), ensure_ascii=False)),
        )


def delete_kanban(project_name: str) -> None:
    """删除某项目的看板数据（项目删除时清理）。"""
    with get_connection() as conn:
        _ensure_table(conn)
        conn.execute(
            "DELETE FROM project_kanban WHERE project_name = ?",
            (project_name,),
        )


def list_all() -> Dict[str, dict]:
    """返回全部看板记录（project_name -> 归一化数据）。"""
    with get_connection() as conn:
        _ensure_table(conn)
        rows = conn.execute(
            "SELECT project_name, data FROM project_kanban"
        ).fetchall()
    result: Dict[str, dict] = {}
    for name, raw in rows:
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            continue
        result[name] = normalize_project(data)
    return result
