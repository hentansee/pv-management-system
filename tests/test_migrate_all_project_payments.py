"""
付款 blob → 独立表迁移测试。

验证 migrate_all_project_payments：
- 把 projects.data 中的 payments/inter_payments/misc_payments 抽到 project_payments
- 按项目幂等，重复调用不重复写入
- 无付款 blob 的项目被跳过
"""
from db import (
    save_project,
    get_payments,
    migrate_all_project_payments,
)


def test_migrate_blob_payments_to_table(temp_db):
    pid = "P-2024-001"
    data = {
        "name": "历史项目",
        "payments": [
            {"batch_name": "一期", "ratio": 0.5, "paid_amount": 1000.0,
             "pay_date": "2024-01-10", "remark": "预付款"},
        ],
        "inter_payments": [
            {"batch_name": "居间A", "ratio": 1.0, "paid_amount": 300.0,
             "pay_date": "2024-02-10", "remark": "居间费"},
        ],
        "misc_payments": [
            {"expense_type": "差旅费", "amount": 200.0,
             "pay_date": "2024-03-10", "remark": "出差"},
        ],
    }
    save_project(pid, "历史项目", data)

    result = migrate_all_project_payments()

    assert pid in result
    assert result[pid].get("engineering") == 1
    assert result[pid].get("intermediary") == 1
    assert result[pid].get("misc") == 1

    eng = get_payments(pid, "engineering")
    assert len(eng) == 1
    assert eng[0]["paid_amount"] == 1000.0
    inter = get_payments(pid, "intermediary")
    assert inter[0]["paid_amount"] == 300.0
    misc = get_payments(pid, "misc")
    assert misc[0]["amount"] == 200.0


def test_migrate_idempotent(temp_db):
    pid = "P-2024-002"
    data = {"name": "x", "payments": [{"batch_name": "b", "paid_amount": 10}]}
    save_project(pid, "x", data)

    first = migrate_all_project_payments()
    assert pid in first

    # 第二次调用：已迁移，应整体跳过（不重复写入）
    second = migrate_all_project_payments()
    assert pid not in second

    eng = get_payments(pid, "engineering")
    assert len(eng) == 1  # 仍为 1 条，未重复


def test_migrate_skips_project_without_blob_payments(temp_db):
    pid = "P-2024-003"
    save_project(pid, "无付款项目", {"name": "无付款项目"})

    result = migrate_all_project_payments()

    assert pid not in result
    assert get_payments(pid, "engineering") == []


def test_migrate_empty_database_noop(temp_db):
    # 没有任何项目时，迁移应为空操作且不报错
    result = migrate_all_project_payments()
    assert result == {}
