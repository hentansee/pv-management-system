"""
库存流水写入路径护栏测试（FP-E1 安全网）

锁定 db/materials.py 与 db/project_materials.py 五个写入函数向
stock_transactions 落库的正确列映射，防止 FP-E1 抽 record_stock_transaction
深模块时引入列错位回归。

策略：temp_db 隔离库，seed 物料，调用公共写入 API，直接 SELECT
stock_transactions 逐列断言。
"""
import pytest


@pytest.fixture
def seed_material(temp_db):
    """在临时库插入一个库存 100 / 单价 5 的物料 M-1"""
    from db import bulk_upsert_materials
    bulk_upsert_materials([{
        "code": "M-1", "name": "测试面板", "spec": "540W",
        "unit": "块", "stock": 100.0, "warning": 0,
        "category": "组件", "unit_price": 5.0,
    }])
    return "M-1"


def _last_tx(conn):
    return conn.execute(
        "SELECT * FROM stock_transactions ORDER BY rowid DESC LIMIT 1"
    ).fetchone()


# ====================== reduce_material_stock ======================

class TestReduceMaterialStock:
    def test_records_out_transaction(self, temp_db, seed_material):
        from db import reduce_material_stock, get_connection
        ok = reduce_material_stock(
            "M-1", 30, operator="张三", project_id="P1",
            remark="出库测试", unit_price=6.0, date="2026-03-01T10:00:00",
        )
        assert ok is True
        with get_connection() as conn:
            row = _last_tx(conn)
            assert row["type"] == "out"
            assert row["qty"] == 30
            assert row["material_code"] == "M-1"
            assert row["stock_before"] == 100   # 扣减前
            assert row["stock_after"] == 70     # 扣减后
            assert row["operator"] == "张三"
            assert row["project_id"] == "P1"
            assert row["remark"] == "出库测试"
            assert row["unit_price"] == 6.0
            assert row["time"] == "2026-03-01T10:00:00"


# ====================== add_material_stock ======================

class TestAddMaterialStock:
    def test_records_in_transaction(self, temp_db, seed_material):
        from db import add_material_stock, get_connection
        ok = add_material_stock(
            "M-1", 50, operator="李四", project_id="P2",
            remark="入库测试", unit_price=7.0, date="2026-03-02T11:00:00",
        )
        assert ok is True
        with get_connection() as conn:
            row = _last_tx(conn)
            assert row["type"] == "in"
            assert row["qty"] == 50
            assert row["stock_before"] == 100   # 增加前
            assert row["stock_after"] == 150    # 增加后
            assert row["operator"] == "李四"
            assert row["project_id"] == "P2"
            assert row["remark"] == "入库测试"
            assert row["unit_price"] == 7.0
            assert row["time"] == "2026-03-02T11:00:00"


# ====================== add_project_material_with_stockout ======================

class TestAddProjectMaterial:
    def test_records_out_transaction(self, temp_db, seed_material):
        from db import add_project_material_with_stockout, get_connection
        ok = add_project_material_with_stockout(
            "P1", "M-1", "测试面板", spec="540W", unit="块",
            qty=20, unit_price=10.0, operator="王五", batch="B1",
            remark="领料备注", date="2026-03-03T12:00:00",
        )
        assert ok is True
        with get_connection() as conn:
            row = _last_tx(conn)
            assert row["type"] == "out"
            assert row["qty"] == 20
            assert row["material_code"] == "M-1"
            assert row["project_id"] == "P1"
            assert row["operator"] == "王五"
            assert row["remark"] == "领料备注"    # remark 优先于 batch
            assert row["unit_price"] == 10.0
            assert row["stock_before"] == 100
            assert row["stock_after"] == 80
            assert row["time"] == "2026-03-03T12:00:00"

    def test_remark_falls_back_to_batch(self, temp_db, seed_material):
        from db import add_project_material_with_stockout, get_connection
        ok = add_project_material_with_stockout(
            "P1", "M-1", "测试面板", qty=5, unit_price=10.0,
            batch="BB", date="2026-03-03T12:00:00",
        )
        assert ok is True
        with get_connection() as conn:
            row = _last_tx(conn)
            assert row["remark"] == "BB"


# ====================== update_project_material_qty ======================

class TestUpdateProjectMaterialQty:
    def _add_one(self, temp_db):
        from db import add_project_material_with_stockout, get_connection
        add_project_material_with_stockout(
            "P1", "M-1", "测试面板", qty=20, unit_price=10.0,
            date="2026-03-03T12:00:00",
        )
        with get_connection() as conn:
            return conn.execute(
                "SELECT id FROM project_materials WHERE material_code='M-1'"
            ).fetchone()["id"]

    def test_increase_records_out(self, temp_db, seed_material):
        pm_id = self._add_one(temp_db)
        from db import update_project_material_qty, get_connection
        ok = update_project_material_qty(pm_id, 35)  # diff = +15
        assert ok is True
        with get_connection() as conn:
            row = _last_tx(conn)
            assert row["type"] == "out"
            assert row["qty"] == 15
            assert row["stock_before"] == 80   # 改前 (100-20)
            assert row["stock_after"] == 65    # 改后 (80-15)
            assert "领料修改(增15.0)" in row["remark"]
            assert row["unit_price"] == 10.0

    def test_decrease_records_in(self, temp_db, seed_material):
        pm_id = self._add_one(temp_db)
        from db import update_project_material_qty, get_connection
        ok = update_project_material_qty(pm_id, 10)  # diff = -10
        assert ok is True
        with get_connection() as conn:
            row = _last_tx(conn)
            assert row["type"] == "in"
            assert row["qty"] == 10
            assert "领料修改(减10.0)" in row["remark"]
            assert row["stock_before"] == 80   # 改前 (100-20)
            assert row["stock_after"] == 90    # 改后 (80+10 归还)

    def test_no_change_no_transaction(self, temp_db, seed_material):
        pm_id = self._add_one(temp_db)
        from db import update_project_material_qty, get_connection
        ok = update_project_material_qty(pm_id, 20)  # diff = 0
        assert ok is True
        with get_connection() as conn:
            n = conn.execute("SELECT COUNT(*) AS c FROM stock_transactions").fetchone()["c"]
            assert n == 1  # 只有领料时的 1 条，修改未产生新流水


# ====================== delete_project_material ======================

class TestDeleteProjectMaterial:
    def test_records_in_on_return(self, temp_db, seed_material):
        from db import (add_project_material_with_stockout,
                        delete_project_material, get_connection)
        add_project_material_with_stockout(
            "P1", "M-1", "测试面板", qty=20, unit_price=10.0,
            date="2026-03-03T12:00:00",
        )
        with get_connection() as conn:
            pm_id = conn.execute(
                "SELECT id FROM project_materials WHERE material_code='M-1'"
            ).fetchone()["id"]
        ok = delete_project_material(pm_id)
        assert ok is True
        with get_connection() as conn:
            row = _last_tx(conn)
            assert row["type"] == "in"
            assert row["qty"] == 20
            assert row["remark"] == "删除领料: 测试面板"
            assert row["stock_before"] == 80    # 删前 (100-20)
            assert row["stock_after"] == 100    # 归还后
            assert row["unit_price"] == 10.0


# ====================== record_stock_transaction 直接单元 ======================

class TestRecordStockTransaction:
    def test_named_params_write_correctly(self, temp_db):
        from db.stock_transactions import record_stock_transaction
        from db import get_connection
        with get_connection() as conn:
            record_stock_transaction(
                conn, material_code="X-9", ttype="out", qty=3,
                stock_before=50, stock_after=47, operator="赵六",
                project_id="PX", remark="直接单元", unit_price=2.5,
            )
            conn.commit()
            row = conn.execute("SELECT * FROM stock_transactions").fetchone()
            assert row["material_code"] == "X-9"
            assert row["type"] == "out"
            assert row["qty"] == 3
            assert row["stock_before"] == 50
            assert row["stock_after"] == 47
            assert row["operator"] == "赵六"
            assert row["project_id"] == "PX"
            assert row["remark"] == "直接单元"
            assert row["unit_price"] == 2.5
            assert row["time"]  # 自动填充时间戳

    def test_default_time_filled(self, temp_db):
        from db.stock_transactions import record_stock_transaction
        from db import get_connection
        with get_connection() as conn:
            record_stock_transaction(
                conn, material_code="X-9", ttype="in", qty=1,
                stock_before=0, stock_after=1,
            )
            conn.commit()
            row = conn.execute("SELECT * FROM stock_transactions").fetchone()
            assert row["time"]
