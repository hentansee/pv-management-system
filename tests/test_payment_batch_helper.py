"""测试 PaymentBatchHelper — 通用付款批次操作。

Phase 2.5: 新增的 Helper，消除工程/居间付款的 CRUD 重复。
"""

from __future__ import annotations

import pytest
from unittest.mock import MagicMock, patch


@pytest.fixture
def helper():
    """创建一个带 Mock 依赖的 PaymentBatchHelper 实例。"""
    from tabs.payment.payment_batch_helper import PaymentBatchHelper

    parent = MagicMock()
    parent.project = MagicMock()
    parent.project.name = "测试项目"
    setattr(parent.project, 'payments', [])
    parent._save_data = MagicMock()

    table = MagicMock()
    get_total = MagicMock(return_value=10000.0)
    labels = {
        "total": MagicMock(),
        "paid": MagicMock(),
        "remain": MagicMock(),
    }
    progress = MagicMock()
    dialog_cls = MagicMock()

    return PaymentBatchHelper(
        parent=parent,
        records_key="payments",
        table_widget=table,
        get_total=get_total,
        summary_labels=labels,
        progress_bar=progress,
        dialog_cls=dialog_cls,
    )


class TestPaymentBatchHelperInit:
    """PaymentBatchHelper 初始化与属性检查。"""

    def test_init_sets_attributes(self, helper):
        assert helper.records_key == "payments"
        assert helper.get_total() == 10000.0
        assert helper.dialog_cls is not None

    def test_get_records_empty_init(self, helper):
        """项目无记录时返回空列表并自动初始化。"""
        records = helper._get_records()
        assert records == []

    def test_get_records_with_data(self, helper):
        """项目有记录时正常返回。"""
        helper.parent.project.payments = [{"batch_name": "第一期", "ratio": 50}]
        records = helper._get_records()
        assert len(records) == 1
        assert records[0]["batch_name"] == "第一期"


class TestPaymentBatchHelperRefresh:
    """表格刷新与汇总更新。"""

    def test_refresh_table_no_project(self, helper):
        """没有项目时表格行数归零。"""
        helper.parent.project = None
        helper.refresh_table()
        helper.table.setRowCount.assert_called_with(0)

    def test_refresh_table_with_data(self, helper):
        """有批次数据时刷新表格行数正确。"""
        helper.parent.project.payments = [
            {"batch_name": "第一期", "ratio": 30.0, "paid_amount": 1000.0},
            {"batch_name": "第二期", "ratio": 70.0, "paid_amount": 0},
        ]
        helper.refresh_table()
        helper.table.setRowCount.assert_called_with(2)


class TestPaymentBatchHelperSave:
    """数据保存与同步。"""

    def test_save_calls_parent(self, helper):
        """_save 委托父类的 _save_data。"""
        helper._save()
        helper.parent._save_data.assert_called_once()


class TestPaymentBatchHelperNoProject:
    """没有项目时的安全操作。"""

    def test_add_no_project(self, helper):
        with patch('tabs.payment.payment_batch_helper.show_warning_message'):
            helper.parent.project = None
            helper.add_record()
            helper.dialog_cls.assert_not_called()

    def test_edit_no_project(self, helper):
        with patch('tabs.payment.payment_batch_helper.show_warning_message'):
            helper.parent.project = None
            helper.edit_record()
            helper.dialog_cls.assert_not_called()

    def test_delete_no_project(self, helper):
        with patch('tabs.payment.payment_batch_helper.show_warning_message'):
            helper.parent.project = None
            helper.delete_record()
