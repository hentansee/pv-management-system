"""
InventoryService 测试 — TDD 全覆盖

测试策略：
1. 使用 temp_db fixture 创建隔离的 SQLite 数据库
2. 每个测试独立准备数据，互不干扰
3. 所有方法按"正常路径 → 边界 → 异常"顺序排列
4. 数据验证通过查询 db 层确认（不 mock layer）
"""

import pytest
from services.inventory_service import InventoryService
from db import add_material as _add_material, get_material
from db import get_materials_stats
from db import add_inventory_stock, reduce_inventory_stock
from db import add_project_material_with_stockout
from db import get_project_materials_detail


# ==============================
# T1: add_material
# ==============================


class TestAddMaterial:
    """添加物料 — 参数校验"""

    def test_add_material_success(self, temp_db):
        """正常添加物料应返回 True 并持久化"""
        ok = InventoryService.add_material("CBL-001", "直流电缆", "PV1-F 4mm²")
        assert ok is True
        mat = get_material("CBL-001")
        assert mat is not None
        assert mat["name"] == "直流电缆"
        assert mat["spec"] == "PV1-F 4mm²"

    def test_add_material_empty_code(self, temp_db):
        """空编码应返回 False"""
        ok = InventoryService.add_material("", "直流电缆")
        assert ok is False

    def test_add_material_empty_name(self, temp_db):
        """空名称应返回 False"""
        ok = InventoryService.add_material("CBL-001", "")
        assert ok is False

    def test_add_material_with_all_fields(self, temp_db):
        """添加完整字段的物料"""
        ok = InventoryService.add_material(
            code="INV-001", name="逆变器", spec="30kW",
            unit="台", stock=5, warning=2,
            category="逆变器", unit_price=8500.0, supplier="华为"
        )
        assert ok is True
        mat = get_material("INV-001")
        assert mat["unit"] == "台"
        assert mat["stock"] == 5.0
        assert mat["warning"] == 2.0
        assert mat["unit_price"] == 8500.0
        assert mat["supplier"] == "华为"

    def test_add_material_duplicate_code(self, temp_db):
        """重复编码应返回 False（数据库约束）"""
        InventoryService.add_material("DUPE", "原物料")
        ok = InventoryService.add_material("DUPE", "重复物料")
        assert ok is False  # 主键冲突


# ==============================
# T2: update_material
# ==============================


class TestUpdateMaterial:
    """更新物料 — 带库存校验"""

    @pytest.fixture(autouse=True)
    def setup(self, temp_db):
        _add_material("UPD-001", "可更新物料", stock=100)
        yield

    def test_update_stock_valid(self, temp_db):
        """正常更新库存应返回 True"""
        ok = InventoryService.update_material("UPD-001", stock=50)
        assert ok is True
        mat = get_material("UPD-001")
        assert mat["stock"] == 50.0

    def test_update_stock_negative(self, temp_db):
        """库存不能为负"""
        ok = InventoryService.update_material("UPD-001", stock=-5)
        assert ok is False
        mat = get_material("UPD-001")
        assert mat["stock"] == 100.0  # 未改变

    def test_update_name(self, temp_db):
        """更新名称"""
        ok = InventoryService.update_material("UPD-001", name="新名称")
        assert ok is True
        assert get_material("UPD-001")["name"] == "新名称"

    def test_update_nonexistent(self, temp_db):
        """更新不存在的物料返回 False"""
        ok = InventoryService.update_material("NOT-EXIST", name="不会存在")
        assert ok is False

    def test_update_no_kwargs(self, temp_db):
        """不传任何更新字段返回 False"""
        ok = InventoryService.update_material("UPD-001")
        assert ok is False


# ==============================
# T3: delete_material
# ==============================


class TestDeleteMaterial:
    """删除物料 — 带库存安全防护"""

    def test_delete_empty_stock_success(self, temp_db):
        """零库存物料可直接删除"""
        _add_material("DEL-001", "零库存物料", stock=0)
        ok, msg = InventoryService.delete_material("DEL-001")
        assert ok is True
        assert "成功" in msg
        assert get_material("DEL-001") is None

    def test_delete_with_stock_no_force(self, temp_db):
        """有库存但不强制 → 失败"""
        _add_material("DEL-002", "有库存物料", stock=50)
        ok, msg = InventoryService.delete_material("DEL-002", force=False)
        assert ok is False
        assert "仍有库存" in msg

    def test_delete_with_stock_force(self, temp_db):
        """有库存且强制 → 成功"""
        _add_material("DEL-003", "强制删除", stock=50)
        ok, msg = InventoryService.delete_material("DEL-003", force=True)
        assert ok is True
        assert get_material("DEL-003") is None

    def test_delete_nonexistent(self, temp_db):
        """删除不存在的物料"""
        ok, msg = InventoryService.delete_material("NOT-EXIST")
        assert ok is False
        assert "不存在" in msg


# ==============================
# T4: validate_stock_available
# ==============================


class TestValidateStockAvailable:
    """库存预检查（只读，不入库）"""

    def test_stock_sufficient(self, temp_db):
        """库存充足时返回 True"""
        _add_material("STK-001", "充足物料", stock=100)
        ok, msg, current = InventoryService.validate_stock_available("STK-001", 30)
        assert ok is True
        assert current == 100.0

    def test_stock_insufficient(self, temp_db):
        """库存不足时返回 False"""
        _add_material("STK-002", "不足物料", stock=10)
        ok, msg, current = InventoryService.validate_stock_available("STK-002", 50)
        assert ok is False
        assert "库存不足" in msg
        assert current == 10.0

    def test_material_not_found(self, temp_db):
        """物料不存在时返回 False"""
        ok, msg, current = InventoryService.validate_stock_available("NOT-EXIST", 10)
        assert ok is False
        assert "不存在" in msg
        assert current == 0

    def test_exact_stock_match(self, temp_db):
        """库存刚好等于需求量 → 充足"""
        _add_material("STK-003", "刚好够", stock=50)
        ok, msg, current = InventoryService.validate_stock_available("STK-003", 50)
        assert ok is True
        assert current == 50.0


# ==============================
# T5: stock_in
# ==============================


class TestStockIn:
    """入库操作"""

    def test_stock_in_success(self, temp_db):
        """正常入库"""
        _add_material("IN-001", "入库物料", stock=50)
        ok = InventoryService.stock_in("IN-001", 30)
        assert ok is True
        assert get_material("IN-001")["stock"] == 80.0

    def test_stock_in_zero(self, temp_db):
        """入库数量为 0 应拒绝"""
        _add_material("IN-002", "零入库", stock=50)
        ok = InventoryService.stock_in("IN-002", 0)
        assert ok is False

    def test_stock_in_negative(self, temp_db):
        """入库数量为负应拒绝"""
        _add_material("IN-003", "负入库", stock=50)
        ok = InventoryService.stock_in("IN-003", -10)
        assert ok is False

    def test_stock_in_nonexistent(self, temp_db):
        """不存在的物料入库应失败"""
        ok = InventoryService.stock_in("NOT-EXIST", 10)
        assert ok is False

    def test_stock_in_with_operator(self, temp_db):
        """带操作人入库"""
        _add_material("IN-004", "操作入库", stock=0)
        ok = InventoryService.stock_in("IN-004", 100, operator="张三")
        assert ok is True
        assert get_material("IN-004")["stock"] == 100.0


# ==============================
# T6: stock_out
# ==============================


class TestStockOut:
    """出库操作"""

    def test_stock_out_success(self, temp_db):
        """正常出库"""
        _add_material("OUT-001", "出库物料", stock=100)
        ok = InventoryService.stock_out("OUT-001", 30)
        assert ok is True
        assert get_material("OUT-001")["stock"] == 70.0

    def test_stock_out_insufficient(self, temp_db):
        """库存不足时拒绝出库"""
        _add_material("OUT-002", "不足出库", stock=10)
        ok = InventoryService.stock_out("OUT-002", 50)
        assert ok is False
        assert get_material("OUT-002")["stock"] == 10.0  # 未改变

    def test_stock_out_zero(self, temp_db):
        """出库数量为 0 应拒绝"""
        _add_material("OUT-003", "零出库", stock=50)
        ok = InventoryService.stock_out("OUT-003", 0)
        assert ok is False

    def test_stock_out_negative(self, temp_db):
        """出库数量为负应拒绝"""
        _add_material("OUT-004", "负出库", stock=50)
        ok = InventoryService.stock_out("OUT-004", -5)
        assert ok is False

    def test_stock_out_nonexistent(self, temp_db):
        """不存在的物料出库应失败"""
        ok = InventoryService.stock_out("NOT-EXIST", 10)
        assert ok is False

    def test_stock_out_exact(self, temp_db):
        """出库数量刚好等于库存"""
        _add_material("OUT-005", "精确出库", stock=50)
        ok = InventoryService.stock_out("OUT-005", 50)
        assert ok is True
        assert get_material("OUT-005")["stock"] == 0.0


# ==============================
# T7: batch_stock_in
# ==============================


class TestBatchStockIn:
    """批量入库（复合操作）"""

    def test_batch_all_success(self, temp_db):
        """全部成功"""
        _add_material("B-001", "批量A", stock=10)
        _add_material("B-002", "批量B", stock=20)
        ops = [
            {"code": "B-001", "quantity": 5},
            {"code": "B-002", "quantity": 10},
        ]
        success, errors = InventoryService.batch_stock_in(ops)
        assert success == 2
        assert errors == []
        assert get_material("B-001")["stock"] == 15.0
        assert get_material("B-002")["stock"] == 30.0

    def test_batch_partial_fail(self, temp_db):
        """部分失败——不存在的物料"""
        _add_material("B-003", "唯一成功", stock=10)
        ops = [
            {"code": "B-003", "quantity": 5},
            {"code": "B-NOT", "quantity": 10},
        ]
        success, errors = InventoryService.batch_stock_in(ops)
        assert success == 1
        assert len(errors) == 1
        assert "B-NOT" in errors[0]
        assert get_material("B-003")["stock"] == 15.0  # 成功的已入库

    def test_batch_empty(self, temp_db):
        """空列表"""
        success, errors = InventoryService.batch_stock_in([])
        assert success == 0
        assert errors == []

    def test_batch_with_operator(self, temp_db):
        """批量入库带操作人"""
        _add_material("B-005", "批量操作", stock=0)
        ops = [{"code": "B-005", "quantity": 30, "operator": "李四"}]
        success, errors = InventoryService.batch_stock_in(ops)
        assert success == 1


# ==============================
# T8: add_project_material
# ==============================


class TestAddProjectMaterial:
    """项目领料（一站式：写记录+扣库存+记流水）"""

    def test_add_project_material_success(self, temp_db):
        """正常领料"""
        _add_material("PM-001", "光伏组件", "600W", unit="块", stock=100, unit_price=1200)
        ok = InventoryService.add_project_material(
            project_id="proj-1", material_code="PM-001",
            name="光伏组件", spec="600W", unit="块",
            qty=20, unit_price=1200, batch="批01", operator="张三"
        )
        assert ok is True
        # 验证库存已扣减
        assert get_material("PM-001")["stock"] == 80.0
        # 验证项目用料记录
        details = get_project_materials_detail("proj-1")
        assert len(details) == 1
        assert details[0]["qty"] == 20
        assert details[0]["total_price"] == 24000.0  # 20 × 1200

    def test_add_project_material_insufficient_stock(self, temp_db):
        """库存不足时拒绝"""
        _add_material("PM-002", "线缆", stock=10)
        ok = InventoryService.add_project_material(
            project_id="proj-2", material_code="PM-002",
            name="线缆", qty=50, unit_price=5
        )
        assert ok is False
        assert get_material("PM-002")["stock"] == 10.0  # 未扣减

    def test_add_project_material_empty_project_id(self, temp_db):
        """空项目 ID 拒绝"""
        _add_material("PM-003", "物料", stock=100)
        ok = InventoryService.add_project_material(
            project_id="", material_code="PM-003", name="物料", qty=10
        )
        assert ok is False

    def test_add_project_material_empty_material_code(self, temp_db):
        """空物料编码拒绝"""
        ok = InventoryService.add_project_material(
            project_id="proj-3", material_code="", name="物料", qty=10
        )
        assert ok is False

    def test_add_project_material_zero_qty(self, temp_db):
        """数量为 0 拒绝"""
        _add_material("PM-004", "物料", stock=100)
        ok = InventoryService.add_project_material(
            project_id="proj-4", material_code="PM-004", name="物料", qty=0
        )
        assert ok is False

    def test_add_project_material_nonexistent_code(self, temp_db):
        """不存在的物料编码拒绝"""
        ok = InventoryService.add_project_material(
            project_id="proj-5", material_code="NOT-EXIST", name="不存在", qty=10
        )
        assert ok is False


# ==============================
# T9: update_project_material_qty
# ==============================


class TestUpdateProjectMaterialQty:
    """修改领料数量（自动调整库存）"""

    def test_increase_qty(self, temp_db):
        """增加数量 — 检查库存是否充足，并扣减差额"""
        _add_material("UPM-001", "物料", stock=100, unit_price=10)
        add_project_material_with_stockout(
            "proj-u1", "UPM-001", "物料", "", "个", 10, 10
        )
        # 从 db 取回 id
        details = get_project_materials_detail("proj-u1")
        pm_id = details[0]["id"]
        assert get_material("UPM-001")["stock"] == 90.0  # 初始领了 10

        ok = InventoryService.update_project_material_qty(pm_id, 20)
        assert ok is True
        assert get_material("UPM-001")["stock"] == 80.0  # 多扣了 10

    def test_decrease_qty(self, temp_db):
        """减少数量 — 归还差额库存"""
        _add_material("UPM-002", "物料", stock=100, unit_price=10)
        add_project_material_with_stockout(
            "proj-u2", "UPM-002", "物料", "", "个", 30, 10
        )
        details = get_project_materials_detail("proj-u2")
        pm_id = details[0]["id"]
        assert get_material("UPM-002")["stock"] == 70.0

        ok = InventoryService.update_project_material_qty(pm_id, 20)
        assert ok is True
        assert get_material("UPM-002")["stock"] == 80.0  # 归还了 10

    def test_increase_insufficient_stock(self, temp_db):
        """增加数量但库存不够 — 拒绝"""
        _add_material("UPM-003", "物料", stock=5, unit_price=10)
        add_project_material_with_stockout(
            "proj-u3", "UPM-003", "物料", "", "个", 5, 10
        )
        details = get_project_materials_detail("proj-u3")
        pm_id = details[0]["id"]

        ok = InventoryService.update_project_material_qty(pm_id, 10)
        assert ok is False  # 还需 5 但库存只有 0

    def test_update_nonexistent_id(self, temp_db):
        """不存在的 id 返回 False"""
        ok = InventoryService.update_project_material_qty(99999, 10)
        assert ok is False

    def test_update_negative_qty(self, temp_db):
        """负数量拒绝"""
        _add_material("UPM-004", "物料", stock=100, unit_price=10)
        add_project_material_with_stockout(
            "proj-u4", "UPM-004", "物料", "", "个", 10, 10
        )
        details = get_project_materials_detail("proj-u4")
        pm_id = details[0]["id"]

        ok = InventoryService.update_project_material_qty(pm_id, -5)
        assert ok is False

    def test_update_unchanged_qty(self, temp_db):
        """数量不变 → 返回 True"""
        _add_material("UPM-005", "物料", stock=100, unit_price=10)
        add_project_material_with_stockout(
            "proj-u5", "UPM-005", "物料", "", "个", 10, 10
        )
        details = get_project_materials_detail("proj-u5")
        pm_id = details[0]["id"]

        ok = InventoryService.update_project_material_qty(pm_id, 10)
        assert ok is True
        assert get_material("UPM-005")["stock"] == 90.0  # 未变动


# ==============================
# T10: delete_project_material
# ==============================


class TestDeleteProjectMaterial:
    """删除领料（自动归还库存）"""

    def test_delete_restores_stock(self, temp_db):
        """删除后库存应归还"""
        _add_material("DPM-001", "可归还物料", stock=100, unit_price=10)
        add_project_material_with_stockout(
            "proj-d1", "DPM-001", "可归还物料", "", "个", 20, 10
        )
        details = get_project_materials_detail("proj-d1")
        pm_id = details[0]["id"]
        assert get_material("DPM-001")["stock"] == 80.0

        ok = InventoryService.delete_project_material(pm_id)
        assert ok is True
        assert get_material("DPM-001")["stock"] == 100.0  # 归还

    def test_delete_nonexistent(self, temp_db):
        """不存在的 id 返回 False"""
        ok = InventoryService.delete_project_material(99999)
        assert ok is False
