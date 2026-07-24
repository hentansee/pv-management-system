"""
库存-物料清单 打通模块测试 — Phase 3

测试新加的 6 个数据库函数和物料清单 Tab 的核心行为。

分层策略：
1. 数据库层 — 用 temp_db fixture 验证所有 CRUD 函数
2. 业务规则 — 库存不足拒绝、改数量自动调库存、删行归还库存
"""
import pytest
from datetime import datetime

# ====================== 数据库层测试 ======================


class TestAddProjectMaterialWithStockout:
    """测试 add_project_material_with_stockout — 一站式出库"""

    def test_basic_stockout(self, temp_db):
        """正常领料：写记录 + 扣库存 + 记流水"""
        from db import add_project_material_with_stockout
        from db import get_connection

        # 准备：创建物料和库存
        with get_connection() as conn:
            conn.execute("""
                INSERT INTO materials (code, name, spec, unit, stock, unit_price)
                VALUES ('PV-001', '光伏组件', '720Wp', '块', 100, 500.00)
            """)
            conn.commit()

        ok = add_project_material_with_stockout(
            project_id="测试项目",
            material_code="PV-001",
            name="光伏组件",
            spec="720Wp",
            unit="块",
            qty=10,
            unit_price=500.00,
            batch="第一批",
            operator="测试员",
        )
        assert ok is True

        # 验证库存已扣减
        with get_connection() as conn:
            stock = conn.execute(
                "SELECT stock FROM materials WHERE code='PV-001'"
            ).fetchone()[0]
            assert stock == 90  # 100 - 10

            # 验证 project_materials 记录
            pm = conn.execute(
                "SELECT * FROM project_materials WHERE project_id='测试项目'"
            ).fetchone()
            assert pm is not None
            assert pm["name"] == "光伏组件"
            assert pm["qty"] == 10
            assert pm["unit_price"] == 500.00
            assert pm["total_price"] == 5000.00
            assert pm["material_code"] == "PV-001"
            assert pm["batch"] == "第一批"

            # 验证 stock_transactions 流水
            tx = conn.execute(
                "SELECT * FROM stock_transactions WHERE material_code='PV-001' AND type='out'"
            ).fetchone()
            assert tx is not None
            assert tx["qty"] == 10
            assert tx["stock_before"] == 100
            assert tx["stock_after"] == 90
            assert tx["unit_price"] == 500.00
            assert tx["project_id"] == "测试项目"

    def test_insufficient_stock_rejected(self, temp_db):
        """库存不足时应拒绝并返回 False"""
        from db import add_project_material_with_stockout
        from db import get_connection

        with get_connection() as conn:
            conn.execute("""
                INSERT INTO materials (code, name, spec, unit, stock, unit_price)
                VALUES ('PV-001', '光伏组件', '720Wp', '块', 5, 500.00)
            """)
            conn.commit()

        ok = add_project_material_with_stockout(
            project_id="测试项目",
            material_code="PV-001",
            name="光伏组件",
            qty=10,  # 库存只有 5
            unit_price=500.00,
        )
        assert ok is False

        # 验证库存未被修改
        with get_connection() as conn:
            stock = conn.execute(
                "SELECT stock FROM materials WHERE code='PV-001'"
            ).fetchone()[0]
            assert stock == 5

            # 验证没有写入记录
            rows = conn.execute(
                "SELECT COUNT(*) FROM project_materials WHERE project_id='测试项目'"
            ).fetchone()[0]
            assert rows == 0

    def test_nonexistent_material(self, temp_db):
        """不存在的物料编码应拒绝"""
        from db import add_project_material_with_stockout

        ok = add_project_material_with_stockout(
            project_id="测试项目",
            material_code="NONEXIST",
            name="不存在",
            qty=5,
            unit_price=10.00,
        )
        assert ok is False

    def test_zero_qty_rejected(self, temp_db):
        """数量为 0 时应拒绝"""
        from db import add_project_material_with_stockout
        from db import get_connection

        with get_connection() as conn:
            conn.execute("""
                INSERT INTO materials (code, name, unit, stock)
                VALUES ('TEST-01', '测试物料', '个', 100)
            """)
            conn.commit()

        ok = add_project_material_with_stockout(
            project_id="测试项目",
            material_code="TEST-01",
            name="测试物料",
            qty=0,  # 零数量
            unit_price=10.00,
        )
        assert ok is False

    def test_different_prices_same_material(self, temp_db):
        """同一物料不同批次不同单价，应分别记录"""
        from db import add_project_material_with_stockout
        from db import get_connection

        with get_connection() as conn:
            conn.execute("""
                INSERT INTO materials (code, name, spec, unit, stock, unit_price)
                VALUES ('PV-001', '光伏组件', '720Wp', '块', 200, 500.00)
            """)
            conn.commit()

        # 第一批 ¥500
        ok1 = add_project_material_with_stockout(
            project_id="测试项目", material_code="PV-001",
            name="光伏组件", spec="720Wp", unit="块",
            qty=50, unit_price=500.00, batch="第一批",
        )
        assert ok1 is True

        # 第二批 ¥520（涨价了）
        ok2 = add_project_material_with_stockout(
            project_id="测试项目", material_code="PV-001",
            name="光伏组件", spec="720Wp", unit="块",
            qty=30, unit_price=520.00, batch="第二批",
        )
        assert ok2 is True

        with get_connection() as conn:
            rows = conn.execute(
                "SELECT qty, unit_price, batch FROM project_materials "
                "WHERE project_id='测试项目' ORDER BY id"
            ).fetchall()
            assert len(rows) == 2
            assert rows[0]["qty"] == 50
            assert rows[0]["unit_price"] == 500.00
            assert rows[0]["batch"] == "第一批"
            assert rows[1]["qty"] == 30
            assert rows[1]["unit_price"] == 520.00
            assert rows[1]["batch"] == "第二批"

            # 验证库存 = 200 - 50 - 30 = 120
            stock = conn.execute(
                "SELECT stock FROM materials WHERE code='PV-001'"
            ).fetchone()[0]
            assert stock == 120


class TestUpdateProjectMaterialQty:
    """测试 update_project_material_qty — 改数量自动调库存"""

    @pytest.fixture
    def setup_record(self, temp_db):
        """创建一条领料记录供修改测试"""
        from db import add_project_material_with_stockout
        from db import get_connection

        with get_connection() as conn:
            conn.execute("""
                INSERT INTO materials (code, name, stock, unit_price)
                VALUES ('CBL-001', '直流线缆', 500, 3.48)
            """)
            conn.commit()

        add_project_material_with_stockout(
            project_id="测试项目", material_code="CBL-001",
            name="直流线缆", unit="米",
            qty=100, unit_price=3.48, batch="第一批",
        )
        # 返回 project_materials 的 ID
        with get_connection() as conn:
            row = conn.execute(
                "SELECT id, qty FROM project_materials WHERE project_id='测试项目'"
            ).fetchone()
            return row["id"], row["qty"], 500 - 100  # pm_id, old_qty, remaining_stock

    def test_increase_qty(self, temp_db, setup_record):
        """增加数量 → 补扣库存差额"""
        from db import update_project_material_qty
        from db import get_connection

        pm_id, old_qty, initial_stock = setup_record
        # 从 100 → 150，差额 +50
        ok = update_project_material_qty(pm_id, 150)
        assert ok is True

        with get_connection() as conn:
            pm = conn.execute(
                "SELECT qty, total_price FROM project_materials WHERE id=?",
                (pm_id,)
            ).fetchone()
            assert pm["qty"] == 150
            assert pm["total_price"] == 150 * 3.48  # 522.00

            stock = conn.execute(
                "SELECT stock FROM materials WHERE code='CBL-001'"
            ).fetchone()[0]
            # 初始库存 500 - 100 - 50 = 350
            assert stock == initial_stock - 50

    def test_decrease_qty(self, temp_db, setup_record):
        """减少数量 → 归还库存差额"""
        from db import update_project_material_qty
        from db import get_connection

        pm_id, old_qty, initial_stock = setup_record
        # 从 100 → 60，差额 -40
        ok = update_project_material_qty(pm_id, 60)
        assert ok is True

        with get_connection() as conn:
            pm = conn.execute(
                "SELECT qty FROM project_materials WHERE id=?", (pm_id,)
            ).fetchone()
            assert pm["qty"] == 60

            stock = conn.execute(
                "SELECT stock FROM materials WHERE code='CBL-001'"
            ).fetchone()[0]
            # 初始库存 500 - 100 + 40 = 440
            assert stock == initial_stock + 40

    def test_same_qty_noop(self, temp_db, setup_record):
        """数量不变 → 无操作"""
        from db import update_project_material_qty
        from db import get_connection

        pm_id, old_qty, initial_stock = setup_record
        ok = update_project_material_qty(pm_id, old_qty)
        assert ok is True

        # 库存不变
        with get_connection() as conn:
            stock = conn.execute(
                "SELECT stock FROM materials WHERE code='CBL-001'"
            ).fetchone()[0]
            assert stock == initial_stock

    def test_increase_beyond_stock(self, temp_db, setup_record):
        """增加数量超过剩余库存 → 拒绝"""
        from db import update_project_material_qty
        from db import get_connection

        pm_id, old_qty, initial_stock = setup_record
        # 当前剩余 400，增加 999 肯定超
        ok = update_project_material_qty(pm_id, old_qty + 999)
        assert ok is False

        # 数据不变
        with get_connection() as conn:
            pm = conn.execute(
                "SELECT qty FROM project_materials WHERE id=?", (pm_id,)
            ).fetchone()
            assert pm["qty"] == old_qty


class TestDeleteProjectMaterial:
    """测试 delete_project_material — 删行自动归还库存"""

    def test_delete_with_material_code(self, temp_db):
        """有物料编码的领料记录 → 删除并归还库存"""
        from db import add_project_material_with_stockout, delete_project_material
        from db import get_connection

        with get_connection() as conn:
            conn.execute("""
                INSERT INTO materials (code, name, stock)
                VALUES ('STL-001', 'C型钢', 200)
            """)
            conn.commit()

        add_project_material_with_stockout(
            project_id="测试项目", material_code="STL-001",
            name="C型钢", qty=50, unit_price=98.10,
        )

        with get_connection() as conn:
            pm_id = conn.execute(
                "SELECT id FROM project_materials WHERE project_id='测试项目'"
            ).fetchone()["id"]

        ok = delete_project_material(pm_id)
        assert ok is True

        with get_connection() as conn:
            # 验证记录已删除
            count = conn.execute(
                "SELECT COUNT(*) FROM project_materials WHERE id=?", (pm_id,)
            ).fetchone()[0]
            assert count == 0

            # 验证库存已归还 200 - 50 + 50 = 200
            stock = conn.execute(
                "SELECT stock FROM materials WHERE code='STL-001'"
            ).fetchone()[0]
            assert stock == 200

    def test_delete_nonexistent(self, temp_db):
        """删除不存在的 ID → 返回 False"""
        from db import delete_project_material
        ok = delete_project_material(99999)
        assert ok is False


class TestGetProjectMaterials:
    """测试汇总/明细/总金额查询函数"""

    @pytest.fixture
    def setup_multi(self, temp_db):
        """创建多条不同物料的领料记录"""
        from db import add_project_material_with_stockout
        from db import get_connection

        with get_connection() as conn:
            conn.execute("""
                INSERT INTO materials (code, name, spec, unit, stock, unit_price)
                VALUES ('PV-001', '光伏组件', '720Wp', '块', 500, 500.00),
                       ('STL-001', 'C型钢', '140×3m', '根', 1000, 98.10),
                       ('STL-002', 'M水槽', '125×50×6m', '根', 800, 47.28)
            """)
            conn.commit()

        add_project_material_with_stockout(
            project_id="测试项目", material_code="PV-001",
            name="光伏组件", spec="720Wp", unit="块",
            qty=100, unit_price=500.00, batch="第一批",
        )
        add_project_material_with_stockout(
            project_id="测试项目", material_code="PV-001",
            name="光伏组件", spec="720Wp", unit="块",
            qty=50, unit_price=520.00, batch="第二批",
        )
        add_project_material_with_stockout(
            project_id="测试项目", material_code="STL-001",
            name="C型钢", spec="140×3m", unit="根",
            qty=200, unit_price=98.10,
        )
        add_project_material_with_stockout(
            project_id="其他项目", material_code="STL-002",
            name="M水槽", spec="125×50×6m", unit="根",
            qty=50, unit_price=47.28,
        )

    def test_get_project_materials_summary(self, temp_db, setup_multi):
        """按名称+规格分组汇总，只汇总指定项目"""
        from db import get_project_materials_summary

        rows = get_project_materials_summary("测试项目")
        # 2 种物料：光伏组件 + C型钢
        assert len(rows) == 2

        pv = [r for r in rows if r["name"] == "光伏组件"][0]
        assert pv["total_qty"] == 150  # 100 + 50
        assert pv["total_price"] == 100 * 500 + 50 * 520  # 76000
        # 平均单价
        expected_avg = round(76000 / 150, 2)
        assert pv["avg_price"] == expected_avg

        steel = [r for r in rows if r["name"] == "C型钢"][0]
        assert steel["total_qty"] == 200
        assert steel["total_price"] == 200 * 98.10

    def test_get_project_materials_detail(self, temp_db, setup_multi):
        """按时间倒序获得明细，只返回指定项目"""
        from db import get_project_materials_detail

        rows = get_project_materials_detail("测试项目")
        assert len(rows) == 3  # 3 条记录
        # 按 id DESC，最后添加的 C型钢 排第一
        names = [r["name"] for r in rows]
        assert names == ["C型钢", "光伏组件", "光伏组件"]

        # 验证字段完整
        r = rows[0]
        assert "id" in r
        assert "project_id" in r
        assert "material_code" in r
        assert "unit_price" in r
        assert "total_price" in r
        assert "batch" in r

    def test_get_project_material_total(self, temp_db, setup_multi):
        """计算指定项目物料总金额"""
        from db import get_project_material_total

        total = get_project_material_total("测试项目")
        expected = 100 * 500 + 50 * 520 + 200 * 98.10
        assert total == expected

        # 另一个项目
        other = get_project_material_total("其他项目")
        assert other == 50 * 47.28

    def test_empty_project_returns_zero(self, temp_db):
        """没有领料记录的项目返回 0"""
        from db import (
            get_project_materials_summary,
            get_project_materials_detail,
            get_project_material_total,
        )
        assert get_project_materials_summary("空项目") == []
        assert get_project_materials_detail("空项目") == []
        assert get_project_material_total("空项目") == 0.0


# ====================== Tab 接口一致性测试 ======================


class TestDeviceTabInterface:
    """验证新的 DeviceTab（物料清单）符合 BaseTab 接口"""

    def test_implements_all_required_methods(self):
        """确保所有抽象方法已实现"""
        from tabs.device_tab import DeviceTab
        from tabs.base_tab import ITab

        for name in {"init_ui", "load_data", "save_data", "clear"}:
            method = getattr(DeviceTab, name, None)
            assert method is not None, f"DeviceTab 缺少方法 {name}"
            is_abstract = getattr(method, "__isabstractmethod__", False)
            assert not is_abstract, f"DeviceTab.{name} 仍为抽象方法"

    def test_can_instantiate(self):
        """可以成功实例化"""
        from tabs.device_tab import DeviceTab
        try:
            tab = DeviceTab()
            assert tab is not None
        except TypeError as e:
            pytest.fail(f"DeviceTab 实例化失败: {e}")


# ====================== Cost Tab 材料成本读取测试 ======================


class TestCostTabMaterialSource:
    """验证 Cost Tab 从 project_materials 读取材料成本"""

    def test_material_total_from_db(self, temp_db):
        """CostTab 材料成本应读取 project_materials 表（经 ProjectService.get_project_cost_data 单一来源）"""
        import uuid
        from services.project_service import ProjectService
        from db import add_project_material_with_stockout
        from db import get_connection

        # 唯一项目名，避免全量跑时与同名缓存 key 碰撞
        pid = "CostMat_" + uuid.uuid4().hex[:8]

        # 准备：创建物料和领料
        with get_connection() as conn:
            conn.execute("""
                INSERT INTO materials (code, name, stock, unit_price)
                VALUES ('MAT-001', '测试物料', 100, 50.00)
            """)
            conn.commit()

        add_project_material_with_stockout(
            project_id=pid,
            material_code="MAT-001",
            name="测试物料",
            qty=20,
            unit_price=50.00,
        )

        cost = ProjectService.get_project_cost_data(pid)
        total = cost.material_total
        assert total == 1000.00  # 20 × 50

    def test_material_total_empty_project(self, temp_db):
        """没有领料记录的项目返回 0"""
        import uuid
        from services.project_service import ProjectService

        # 唯一项目名，避免全量跑时与同名缓存 key 碰撞
        pid = "CostEmpty_" + uuid.uuid4().hex[:8]
        cost = ProjectService.get_project_cost_data(pid)
        assert cost.material_total == 0.0
