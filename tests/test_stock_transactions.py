"""
库存流水查询 + 批量物料写入 — 数据层收口测试（FP-3）

覆盖 FP-3 收口新增/迁移到数据层的函数：
- db.stock_transactions.get_transactions        （历史记录查询）
- db.stock_transactions.get_project_usage_summary（项目用料统计，含 type 兼容修复）
- db.materials.bulk_upsert_materials            （批量导入物料）

策略：temp_db 隔离库，直接插 stock_transactions 造数据，验证查询行为。
"""
import pytest


def _insert_tx(conn, code, ttype, qty, unit_price=0.0,
               project_id="", time="2026-01-01", operator="", remark=""):
    """向 stock_transactions 插入一条流水（测试辅助）"""
    conn.execute(
        "INSERT INTO stock_transactions "
        "(material_code, type, qty, stock_before, stock_after, "
        " operator, project_id, remark, unit_price, time) "
        "VALUES (?, ?, ?, 0, 0, ?, ?, ?, ?, ?)",
        (code, ttype, qty, operator, project_id, remark, unit_price, time),
    )


# ====================== get_transactions ======================


class TestGetTransactions:
    """按时间/物料过滤查询库存流水"""

    def test_returns_all_within_range(self, temp_db):
        from db import get_connection, get_transactions
        with get_connection() as conn:
            _insert_tx(conn, "A-1", "in", 10, time="2026-01-05")
            _insert_tx(conn, "A-2", "out", 5, time="2026-01-10")
            conn.commit()

        rows = get_transactions("2026-01-01", "2026-01-31")
        assert len(rows) == 2
        # 返回 dict，含约定字段
        keys = set(rows[0].keys())
        assert {"time", "code", "type", "qty", "operator",
                "project_id", "remark", "unit_price"} <= keys

    def test_filter_by_material_code(self, temp_db):
        from db import get_connection, get_transactions
        with get_connection() as conn:
            _insert_tx(conn, "A-1", "in", 10, time="2026-01-05")
            _insert_tx(conn, "B-2", "out", 5, time="2026-01-06")
            conn.commit()

        rows = get_transactions("2026-01-01", "2026-01-31", "A-1")
        assert len(rows) == 1
        assert rows[0]["code"] == "A-1"

    def test_time_range_excludes_outside(self, temp_db):
        from db import get_connection, get_transactions
        with get_connection() as conn:
            _insert_tx(conn, "A-1", "in", 10, time="2025-12-31")
            _insert_tx(conn, "A-2", "in", 10, time="2026-02-01")
            conn.commit()

        rows = get_transactions("2026-01-01", "2026-01-31")
        assert rows == []

    def test_ordered_by_time_desc(self, temp_db):
        from db import get_connection, get_transactions
        with get_connection() as conn:
            _insert_tx(conn, "A-1", "in", 10, time="2026-01-05")
            _insert_tx(conn, "A-2", "in", 10, time="2026-01-20")
            conn.commit()

        rows = get_transactions("2026-01-01", "2026-01-31")
        assert rows[0]["time"] == "2026-01-20"
        assert rows[1]["time"] == "2026-01-05"

    def test_empty_when_no_data(self, temp_db):
        from db import get_transactions
        assert get_transactions("2026-01-01", "2026-12-31") == []


# ====================== get_project_usage_summary ======================


class TestGetProjectUsageSummary:
    """项目用料聚合统计 — 含 FP-1 引入的 type 值兼容修复回归测试"""

    def test_aggregates_english_out(self, temp_db):
        """数据层标准值 'out' 应被统计（FP-1 回归防护）"""
        from db import get_connection, get_project_usage_summary
        with get_connection() as conn:
            _insert_tx(conn, "PV-001", "out", 10, unit_price=500,
                       project_id="项目A")
            _insert_tx(conn, "PV-001", "out", 5, unit_price=500,
                       project_id="项目A")
            conn.commit()

        rows = get_project_usage_summary()
        assert len(rows) == 1
        assert rows[0]["project"] == "项目A"
        assert rows[0]["code"] == "PV-001"
        assert rows[0]["total_qty"] == 15
        assert rows[0]["total_price"] == 7500.0

    def test_includes_legacy_chinese_out(self, temp_db):
        """兼容历史遗留中文值 '出库'"""
        from db import get_connection, get_project_usage_summary
        with get_connection() as conn:
            _insert_tx(conn, "PV-001", "出库", 8, unit_price=100,
                       project_id="项目B")
            conn.commit()

        rows = get_project_usage_summary()
        assert len(rows) == 1
        assert rows[0]["total_qty"] == 8
        assert rows[0]["total_price"] == 800.0

    def test_excludes_stock_in(self, temp_db):
        """入库记录不计入用料统计"""
        from db import get_connection, get_project_usage_summary
        with get_connection() as conn:
            _insert_tx(conn, "PV-001", "in", 100, unit_price=500,
                       project_id="项目A")
            conn.commit()

        assert get_project_usage_summary() == []

    def test_excludes_empty_project(self, temp_db):
        """无项目归属的出库不计入"""
        from db import get_connection, get_project_usage_summary
        with get_connection() as conn:
            _insert_tx(conn, "PV-001", "out", 10, unit_price=500,
                       project_id="")
            conn.commit()

        assert get_project_usage_summary() == []

    def test_groups_by_project_and_material(self, temp_db):
        from db import get_connection, get_project_usage_summary
        with get_connection() as conn:
            _insert_tx(conn, "PV-001", "out", 10, unit_price=500,
                       project_id="项目A")
            _insert_tx(conn, "STL-001", "out", 20, unit_price=100,
                       project_id="项目A")
            _insert_tx(conn, "PV-001", "out", 5, unit_price=500,
                       project_id="项目B")
            conn.commit()

        rows = get_project_usage_summary()
        assert len(rows) == 3

    def test_filters_by_project_id(self, temp_db):
        """C2 修复回归：仅返回指定项目的聚合行，其余项目被排除"""
        from db import get_connection, get_project_usage_summary
        with get_connection() as conn:
            _insert_tx(conn, "PV-001", "out", 10, unit_price=500,
                       project_id="项目A")
            _insert_tx(conn, "PV-001", "out", 5, unit_price=500,
                       project_id="项目B")
            conn.commit()

        rows = get_project_usage_summary(project_id="项目A")
        assert len(rows) == 1
        assert rows[0]["project"] == "项目A"

    def test_empty_project_id_returns_all(self, temp_db):
        """project_id='' 时（全部项目）仍返回全部"""
        from db import get_connection, get_project_usage_summary
        with get_connection() as conn:
            _insert_tx(conn, "PV-001", "out", 10, unit_price=500,
                       project_id="项目A")
            _insert_tx(conn, "PV-002", "out", 5, unit_price=500,
                       project_id="项目B")
            conn.commit()

        assert len(get_project_usage_summary(project_id="")) == 2

    def test_limit_caps_rows(self, temp_db):
        """limit 保护 UI 渲染，截断聚合行"""
        from db import get_connection, get_project_usage_summary
        with get_connection() as conn:
            for i in range(5):
                _insert_tx(conn, f"PV-{i:03d}", "out", 1, unit_price=1,
                           project_id=f"P{i}")
            conn.commit()

        assert len(get_project_usage_summary(limit=3)) == 3


# ====================== bulk_upsert_materials ======================


class TestBulkUpsertMaterials:
    """批量导入物料（INSERT OR REPLACE 收口）"""

    def _item(self, code, name="物料", stock=10, unit_price=1.0):
        return {"code": code, "name": name, "spec": "", "unit": "个",
                "stock": stock, "warning": 0, "category": "", "unit_price": unit_price}

    def test_insert_new_materials(self, temp_db):
        from db import bulk_upsert_materials, get_material
        n = bulk_upsert_materials([self._item("M-1"), self._item("M-2")])
        assert n == 2
        assert get_material("M-1") is not None
        assert get_material("M-2") is not None

    def test_upsert_replaces_existing(self, temp_db):
        from db import bulk_upsert_materials, get_material
        bulk_upsert_materials([self._item("M-1", stock=10, unit_price=1.0)])
        # 相同 code 再次导入 → 覆盖
        n = bulk_upsert_materials([self._item("M-1", stock=99, unit_price=8.8)])
        assert n == 1
        mat = get_material("M-1")
        assert mat["stock"] == 99
        assert mat["unit_price"] == 8.8

    def test_empty_list_returns_zero(self, temp_db):
        from db import bulk_upsert_materials
        assert bulk_upsert_materials([]) == 0


# ====================== N-P8 / S3 加固回归 ======================

class TestGetTransactionsEmptyRange:
    """N-P8：空时间区间不应退化为只匹配空时间串"""

    def test_empty_range_returns_all(self, temp_db):
        from db import get_connection, get_transactions
        with get_connection() as conn:
            _insert_tx(conn, "A-1", "in", 10, time="2026-03-04")
            _insert_tx(conn, "A-2", "out", 5, time="2026-05-09")
            conn.commit()

        # 起止均为空 → 返回全部，而非只匹配 time=''
        rows = get_transactions("", "")
        assert len(rows) == 2

    def test_empty_range_includes_empty_time_row(self, temp_db):
        from db import get_connection, get_transactions
        with get_connection() as conn:
            _insert_tx(conn, "A-1", "in", 10, time="")
            conn.commit()
        assert len(get_transactions("", "")) == 1


class TestUpdateMaterialWhitelist:
    """S3：update_material 仅允许白名单列，杜绝标识符拼接注入"""

    def _seed(self, temp_db):
        from db import bulk_upsert_materials
        bulk_upsert_materials([{
            "code": "M-1", "name": "物料", "spec": "", "unit": "个",
            "stock": 10, "warning": 0, "category": "", "unit_price": 1.0,
        }])

    def test_rejects_unknown_column(self, temp_db):
        from db import update_material
        self._seed(temp_db)
        with pytest.raises(ValueError):
            update_material("M-1", bogus_column="dropped")

    def test_allows_known_column(self, temp_db):
        from db import update_material, get_material
        self._seed(temp_db)
        assert update_material("M-1", name="改名后") is True
        assert get_material("M-1")["name"] == "改名后"


class TestSafeIdent:
    """S3：_safe_ident 拦截非法 SQL 标识符"""

    def test_allows_valid(self):
        from db.schema import _safe_ident
        assert _safe_ident("stock_transactions") == "stock_transactions"
        assert _safe_ident("unit_price") == "unit_price"

    def test_rejects_injection(self):
        from db.schema import _safe_ident
        for bad in ("a'; DROP TABLE x--", "a b", "1col", ""):
            with pytest.raises(ValueError):
                _safe_ident(bad)
