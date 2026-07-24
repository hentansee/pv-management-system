"""KanbanService 持久化层测试"""

import json
import pytest

from services.kanban_engine import STAGES, STATUS_TODO


class TestKanbanPersistence:
    """测试看板数据 SQLite 持久化层"""

    def test_get_kanban_returns_new_for_nonexistent(self, temp_db):
        """不存在的项目应返回带新项目结构的默认看板"""
        from services.kanban_service import get_kanban
        kb = get_kanban("不存在的项目")
        assert isinstance(kb, dict)
        assert "stages" in kb
        assert "substeps" in kb
        # 所有阶段默认都是未启动
        for s in STAGES:
            assert kb["stages"][s] == STATUS_TODO

    def test_save_and_get_roundtrip(self, temp_db):
        """保存后应能完整读取回同一数据"""
        from services.kanban_service import get_kanban, save_kanban
        kb = get_kanban("项目A")
        kb["stages"]["踏勘"] = "✅"
        kb["stage_dates"]["踏勘"] = "2026-07-01"
        save_kanban("项目A", kb)

        loaded = get_kanban("项目A")
        assert loaded["stages"]["踏勘"] == "✅"
        assert loaded["stage_dates"]["踏勘"] == "2026-07-01"

    def test_save_overwrites_existing(self, temp_db):
        """Upsert 语义：再次保存应覆盖整条记录（不是 merge）"""
        from services.kanban_service import get_kanban, save_kanban
        # 第一次保存：施工=🔄
        kb = get_kanban("项目A")
        kb["stages"]["施工"] = "🔄"
        save_kanban("项目A", kb)

        # 第二次直接保存全新 dict（仅保留 stage 默认值 + 备案=✅）
        from services.kanban_engine import new_project
        fresh = new_project("项目A")
        fresh["stages"]["备案"] = "✅"
        save_kanban("项目A", fresh)

        loaded = get_kanban("项目A")
        assert loaded["stages"]["施工"] == STATUS_TODO   # 旧数据已被覆盖
        assert loaded["stages"]["备案"] == "✅"

    def test_delete_kanban(self, temp_db):
        """删除后应回到 new_project 状态"""
        from services.kanban_service import get_kanban, save_kanban, delete_kanban
        kb = get_kanban("项目A")
        kb["stages"]["备案"] = "✅"
        save_kanban("项目A", kb)

        delete_kanban("项目A")
        deleted = get_kanban("项目A")
        for s in STAGES:
            assert deleted["stages"][s] == STATUS_TODO

    def test_list_all_empty(self, temp_db):
        """空表返回空 dict"""
        from services.kanban_service import list_all
        result = list_all()
        assert isinstance(result, dict)
        assert len(result) == 0

    def test_list_all_multiple(self, temp_db):
        """多个项目应全部列出"""
        from services.kanban_service import get_kanban, save_kanban, list_all
        for name in ["A", "B", "C"]:
            kb = get_kanban(name)
            save_kanban(name, kb)
        result = list_all()
        assert set(result.keys()) == {"A", "B", "C"}

    def test_corrupted_json_returns_new(self, temp_db):
        """损坏的 JSON 应优雅降级，返回新结构"""
        import sqlite3
        from db.pool import DB_PATH
        from services.kanban_service import get_kanban

        # 直接写进去一条损坏数据
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            "CREATE TABLE IF NOT EXISTS project_kanban "
            "(project_name TEXT PRIMARY KEY, data TEXT NOT NULL)"
        )
        conn.execute(
            "INSERT OR REPLACE INTO project_kanban(project_name, data) VALUES (?, ?)",
            ("坏数据", "{{not json}}"),
        )
        conn.commit()
        conn.close()

        kb = get_kanban("坏数据")
        for s in STAGES:
            assert kb["stages"][s] == STATUS_TODO

    def test_preserves_detail_after_normalize(self, temp_db):
        """归一化不应丢失自定义字段"""
        from services.kanban_service import get_kanban, save_kanban
        kb = get_kanban("项目A")
        kb["some_custom_key"] = "custom_value"
        save_kanban("项目A", kb)

        loaded = get_kanban("项目A")
        assert loaded.get("some_custom_key") == "custom_value"

    def test_multiple_projects_isolated(self, temp_db):
        """不同项目的看板数据互不干扰"""
        from services.kanban_service import get_kanban, save_kanban
        kb1 = get_kanban("项目A")
        kb1["stages"]["踏勘"] = "✅"
        save_kanban("项目A", kb1)

        kb2 = get_kanban("项目B")
        kb2["stages"]["设计"] = "🔄"
        save_kanban("项目B", kb2)

        loaded1 = get_kanban("项目A")
        loaded2 = get_kanban("项目B")
        assert loaded1["stages"]["踏勘"] == "✅"
        assert loaded1["stages"]["设计"] == STATUS_TODO
        assert loaded2["stages"]["设计"] == "🔄"
        assert loaded2["stages"]["踏勘"] == STATUS_TODO
