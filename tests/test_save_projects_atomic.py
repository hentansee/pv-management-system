"""
save_projects 原子性回归测试（P1-③：避免部分落库）。

验证：
1. 正常批量保存：所有项目一次性提交，可被 list_projects 读到。
2. 中途失败：整体 rollback，已成功项目不落库（无"部分落库"）。
"""
import json
import pytest
from models import Project
from db import save_projects, list_projects


def _to_items(projects):
    return [{'id': p.name, 'name': p.name, 'data': p.to_dict()} for p in projects]


def test_save_projects_commits_all(temp_db):
    """批量保存全部成功，list_projects 能读到所有项目"""
    projects = [
        Project(name="原子A", type="户用光伏"),
        Project(name="原子B", type="工商业光伏"),
        Project(name="原子C", type="户用光伏"),
    ]
    assert save_projects(_to_items(projects)) is True
    names = {p['name'] for p in list_projects()}
    assert names == {"原子A", "原子B", "原子C"}


def test_save_projects_rollback_on_failure(temp_db, monkeypatch):
    """中途序列化失败时整体 rollback，已写入项目不落库（P1 止血核心）"""
    projects = [
        Project(name="应先回滚_1", type="户用光伏"),
        Project(name="应先回滚_2", type="户用光伏"),
    ]
    items = _to_items(projects)

    # 让第二条的 json.dumps 抛异常，模拟写入失败
    real_dumps = json.dumps

    def _boom(obj, *args, **kwargs):
        if isinstance(obj, dict) and obj.get("name") == "应先回滚_2":
            raise ValueError("模拟写入失败")
        return real_dumps(obj, *args, **kwargs)

    monkeypatch.setattr(json, "dumps", _boom)

    result = save_projects(items)
    assert result is False  # _db_error_handler 吞异常返回 False

    # 关键断言：整体 rollback → DB 中不应残留任何一条（包括第一条）
    remaining = {p['name'] for p in list_projects()}
    assert remaining == set(), f"部分落库！残留: {remaining}"
