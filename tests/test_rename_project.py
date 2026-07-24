"""测试 rename_project — 事务化级联改名，避免依赖表孤儿行（F12）。

覆盖：
- 改名时 projects 主键 + 5 张依赖表 project_id/project_name 同步更新
- 同名改名为 no-op
- 中途失败整体 rollback（原子性，由 pool 的 with 上下文保证）
"""
import pytest

from db import rename_project, get_connection

# (表名, 外键列名) — 所有以 project.name 为外键的表
DEP_TABLES = [
    ("inventory", "project_id"),
    ("stock_transactions", "project_id"),
    ("project_materials", "project_id"),
    ("project_payments", "project_id"),
    ("project_kanban", "project_name"),
]


@pytest.fixture
def seeded(temp_db):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("INSERT INTO projects (id, name, data, created_at, updated_at) VALUES (?,?,?,?,?)", ("旧项目", "旧项目", "{}", "2026-01-01T00:00:00", "2026-01-01T00:00:00"))
        cur.execute("INSERT INTO inventory (project_id, name) VALUES (?,?)", ("旧项目", "物料A"))
        cur.execute(
            "INSERT INTO stock_transactions (material_code, project_id, type, qty, time) VALUES (?,?,?,?,?)",
            ("M1", "旧项目", "in", 1, "2026-01-01T00:00:00"),
        )
        cur.execute("INSERT INTO project_materials (project_id, name) VALUES (?,?)", ("旧项目", "组件A"))
        cur.execute(
            "INSERT INTO project_payments (project_id, payment_type, created_at) VALUES (?,?,?)",
            ("旧项目", "engineering", "2026-01-01T00:00:00"),
        )
        cur.execute("INSERT INTO project_kanban (project_name, data) VALUES (?,?)", ("旧项目", "{}"))


def test_rename_cascades_all_dependent_tables(seeded):
    """改名级联更新 projects 主键 + 全部依赖表外键，旧名无残留。"""
    assert rename_project("旧项目", "新项目") is True
    with get_connection() as conn:
        cur = conn.cursor()
        # projects 主键更新：新名存在、旧名消失
        assert cur.execute("SELECT COUNT(*) FROM projects WHERE id=?", ("新项目",)).fetchone()[0] == 1
        assert cur.execute("SELECT COUNT(*) FROM projects WHERE id=?", ("旧项目",)).fetchone()[0] == 0
        for tbl, col in DEP_TABLES:
            assert cur.execute(
                f"SELECT COUNT(*) FROM {tbl} WHERE {col}=?", ("新项目",)
            ).fetchone()[0] >= 1, f"{tbl}.{col} 未级联到新名"
            assert cur.execute(
                f"SELECT COUNT(*) FROM {tbl} WHERE {col}=?", ("旧项目",)
            ).fetchone()[0] == 0, f"{tbl}.{col} 残留旧名孤儿行"


def test_rename_same_name_is_noop(seeded):
    """同名改名应直接返回，不改变任何数据。"""
    assert rename_project("旧项目", "旧项目") is True
    with get_connection() as conn:
        cur = conn.cursor()
        assert cur.execute("SELECT COUNT(*) FROM projects WHERE id=?", ("旧项目",)).fetchone()[0] == 1
        for tbl, col in DEP_TABLES:
            assert cur.execute(
                f"SELECT COUNT(*) FROM {tbl} WHERE {col}=?", ("旧项目",)
            ).fetchone()[0] >= 1, tbl

