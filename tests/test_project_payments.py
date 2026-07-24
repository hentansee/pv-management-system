"""
测试 project_payments 独立表 — CRUD + 迁移
"""
import json
import pytest

from db.project_payments import (
    get_payments, add_payment, update_payment, delete_payment,
    delete_all_project_payments, save_payments_batch,
    get_all_project_payments, has_migrated_payments,
    migrate_payments_from_project,
    PAY_TYPE_ENGINEERING, PAY_TYPE_INTERMEDIARY, PAY_TYPE_MISC,
)
from db.pool import get_connection


@pytest.fixture(autouse=True)
def setup_db():
    """每个测试前清空 project_payments 表"""
    with get_connection() as conn:
        conn.execute("DELETE FROM project_payments")
        conn.execute("DELETE FROM projects WHERE id = 'test_proj'")
        # 确保 projects 表有对应记录（FOREIGN KEY）
        conn.execute(
            "INSERT OR IGNORE INTO projects (id, name, data, created_at, updated_at) "
            "VALUES ('test_proj', 'test_proj', '{}', '2026-01-01', '2026-01-01')"
        )
        conn.commit()
    yield
    with get_connection() as conn:
        conn.execute("DELETE FROM project_payments")
        conn.execute("DELETE FROM projects WHERE id = 'test_proj'")
        conn.commit()


class TestProjectPaymentsCRUD:
    """测试 project_payments 表的 CRUD 操作"""

    def test_add_and_get_engineering_payment(self):
        pid = "test_proj"
        rec = {"batch_name": "第一期", "ratio": 50.0, "paid_amount": 50000.0,
               "pay_date": "2026-01-15", "remark": ""}
        new_id = add_payment(pid, PAY_TYPE_ENGINEERING, rec)
        assert new_id is not None

        records = get_payments(pid, PAY_TYPE_ENGINEERING)
        assert len(records) == 1
        assert records[0]["batch_name"] == "第一期"
        assert records[0]["ratio"] == 50.0
        assert records[0]["paid_amount"] == 50000.0
        assert records[0]["payment_type"] == "engineering"

    def test_add_and_get_intermediary_payment(self):
        pid = "test_proj"
        rec = {"batch_name": "居间一期", "ratio": 30.0, "paid_amount": 15000.0,
               "pay_date": "2026-02-01", "remark": ""}
        add_payment(pid, PAY_TYPE_INTERMEDIARY, rec)

        records = get_payments(pid, PAY_TYPE_INTERMEDIARY)
        assert len(records) == 1
        assert records[0]["batch_name"] == "居间一期"

    def test_add_and_get_misc_payment(self):
        pid = "test_proj"
        rec = {"expense_type": "差旅费", "amount": 1500.0,
               "pay_date": "2026-01-20", "remark": "出差"}
        add_payment(pid, PAY_TYPE_MISC, rec)

        records = get_payments(pid, PAY_TYPE_MISC)
        assert len(records) == 1
        assert records[0]["expense_type"] == "差旅费"
        assert records[0]["amount"] == 1500.0

    def test_update_payment(self):
        pid = "test_proj"
        rec = {"batch_name": "第一期", "ratio": 50.0, "paid_amount": 50000.0,
               "pay_date": "2026-01-15", "remark": ""}
        new_id = add_payment(pid, PAY_TYPE_ENGINEERING, rec)
        assert new_id is not None

        ok = update_payment(new_id, {"batch_name": "第一期(已更新)", "ratio": 60.0,
                                      "paid_amount": 60000.0, "pay_date": "2026-02-01",
                                      "remark": "已修改"})
        assert ok

        records = get_payments(pid, PAY_TYPE_ENGINEERING)
        assert len(records) == 1
        assert records[0]["ratio"] == 60.0
        assert records[0]["paid_amount"] == 60000.0

    def test_delete_payment(self):
        pid = "test_proj"
        rec = {"batch_name": "第一期", "ratio": 50.0, "paid_amount": 50000.0,
               "pay_date": "2026-01-15", "remark": ""}
        new_id = add_payment(pid, PAY_TYPE_ENGINEERING, rec)
        assert new_id is not None

        ok = delete_payment(new_id)
        assert ok

        records = get_payments(pid, PAY_TYPE_ENGINEERING)
        assert len(records) == 0

    def test_save_payments_batch(self):
        pid = "test_proj"
        records = [
            {"batch_name": "第一期", "ratio": 50.0, "paid_amount": 50000.0,
             "pay_date": "2026-01-15", "remark": ""},
            {"batch_name": "第二期", "ratio": 30.0, "paid_amount": 30000.0,
             "pay_date": "2026-03-01", "remark": ""},
        ]
        ok = save_payments_batch(pid, PAY_TYPE_ENGINEERING, records)
        assert ok

        loaded = get_payments(pid, PAY_TYPE_ENGINEERING)
        assert len(loaded) == 2

        # 全量替换
        records2 = [{"batch_name": "新一期", "ratio": 100.0, "paid_amount": 100000.0,
                     "pay_date": "2026-04-01", "remark": ""}]
        save_payments_batch(pid, PAY_TYPE_ENGINEERING, records2)
        loaded2 = get_payments(pid, PAY_TYPE_ENGINEERING)
        assert len(loaded2) == 1
        assert loaded2[0]["batch_name"] == "新一期"

    def test_delete_all_project_payments(self):
        pid = "test_proj"
        add_payment(pid, PAY_TYPE_ENGINEERING,
                     {"batch_name": "一期", "ratio": 100.0, "paid_amount": 10000.0,
                      "pay_date": "", "remark": ""})
        add_payment(pid, PAY_TYPE_MISC,
                     {"expense_type": "办公费", "amount": 500.0,
                      "pay_date": "", "remark": ""})

        ok = delete_all_project_payments(pid, PAY_TYPE_ENGINEERING)
        assert ok
        assert len(get_payments(pid, PAY_TYPE_ENGINEERING)) == 0
        # misc 还在
        assert len(get_payments(pid, PAY_TYPE_MISC)) == 1

    def test_get_all_project_payments(self):
        pid = "test_proj"
        add_payment(pid, PAY_TYPE_ENGINEERING,
                     {"batch_name": "一期", "ratio": 100.0, "paid_amount": 10000.0,
                      "pay_date": "", "remark": ""})
        add_payment(pid, PAY_TYPE_INTERMEDIARY,
                     {"batch_name": "居间一期", "ratio": 50.0, "paid_amount": 5000.0,
                      "pay_date": "", "remark": ""})
        add_payment(pid, PAY_TYPE_MISC,
                     {"expense_type": "餐费", "amount": 200.0,
                      "pay_date": "", "remark": ""})

        all_p = get_all_project_payments(pid)
        assert len(all_p[PAY_TYPE_ENGINEERING]) == 1
        assert len(all_p[PAY_TYPE_INTERMEDIARY]) == 1
        assert len(all_p[PAY_TYPE_MISC]) == 1


class TestProjectPaymentsMigration:
    """测试 JSON blob → 独立表的迁移"""

    def test_migrate_payments_from_project(self):
        pid = "test_proj"
        project_data = {
            "name": "测试项目",
            "payments": [
                {"batch_name": "一期", "ratio": 50.0, "paid_amount": 50000.0,
                 "pay_date": "2026-01-15", "remark": ""},
            ],
            "inter_payments": [
                {"batch_name": "居间一", "ratio": 30.0, "paid_amount": 15000.0,
                 "pay_date": "2026-02-01", "remark": ""},
            ],
            "misc_payments": [
                {"expense_type": "差旅费", "amount": 1500.0,
                 "pay_date": "2026-01-20", "remark": "出差"},
            ],
        }

        counts = migrate_payments_from_project(pid, project_data)
        assert counts["engineering"] == 1
        assert counts["intermediary"] == 1
        assert counts["misc"] == 1

        # 验证数据正确迁移
        eng = get_payments(pid, PAY_TYPE_ENGINEERING)
        assert len(eng) == 1
        assert eng[0]["paid_amount"] == 50000.0

        inter = get_payments(pid, PAY_TYPE_INTERMEDIARY)
        assert len(inter) == 1
        assert inter[0]["paid_amount"] == 15000.0

        misc = get_payments(pid, PAY_TYPE_MISC)
        assert len(misc) == 1
        assert misc[0]["amount"] == 1500.0

    def test_has_migrated_payments(self):
        pid = "test_proj"
        assert not has_migrated_payments(pid)

        add_payment(pid, PAY_TYPE_ENGINEERING,
                     {"batch_name": "一期", "ratio": 100.0, "paid_amount": 10000.0,
                      "pay_date": "", "remark": ""})
        assert has_migrated_payments(pid)

    def test_migrate_empty_data(self):
        """空数据迁移不应报错"""
        pid = "test_proj"
        counts = migrate_payments_from_project(pid, {})
        assert counts == {}
        assert not has_migrated_payments(pid)
