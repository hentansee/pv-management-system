"""测试 PaymentBatchHelper — 通用付款批次操作。

v2: 读写从 project.payments → project_payments 独立表。
"""

from __future__ import annotations

import pytest
from unittest.mock import MagicMock, patch


_PATCH_TARGET = "tabs.payment.payment_batch_helper"


@pytest.fixture
def helper():
    """创建一个带 Mock 依赖的 PaymentBatchHelper 实例。"""
    from tabs.payment.payment_batch_helper import PaymentBatchHelper

    parent = MagicMock()
    parent.project = MagicMock()
    parent.project.name = "测试项目"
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
        payment_type="engineering",
        table_widget=table,
        get_total=get_total,
        summary_labels=labels,
        progress_bar=progress,
        dialog_cls=dialog_cls,
    )


class TestPaymentBatchHelperInit:
    """PaymentBatchHelper 初始化与属性检查。"""

    def test_init_sets_attributes(self, helper):
        assert helper.payment_type == "engineering"
        assert helper.get_total() == 10000.0
        assert helper.dialog_cls is not None

    @patch(f"{_PATCH_TARGET}.get_payments", return_value=[])
    def test_get_records_empty_init(self, mock_get, helper):
        """项目无记录时返回空列表。"""
        records = helper._get_records()
        assert records == []

    @patch(f"{_PATCH_TARGET}.get_payments", return_value=[
        {"id": 1, "batch_name": "第一期", "ratio": 50.0, "paid_amount": 5000.0},
    ])
    def test_get_records_with_data(self, mock_get, helper):
        """项目有记录时正常返回。"""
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

    @patch(f"{_PATCH_TARGET}.get_payments", return_value=[
        {"id": 1, "batch_name": "第一期", "ratio": 30.0, "paid_amount": 1000.0},
        {"id": 2, "batch_name": "第二期", "ratio": 70.0, "paid_amount": 0},
    ])
    def test_refresh_table_with_data(self, mock_get, helper):
        """有批次数据时刷新表格行数正确。"""
        helper.refresh_table()
        helper.table.setRowCount.assert_called_with(2)


class TestPaymentBatchHelperSave:
    """数据保存与同步。"""

    @patch(f"{_PATCH_TARGET}.save_payments_batch", return_value=True)
    def test_save_calls_parent(self, mock_save, helper):
        """_save 调用 DB save_payments_batch + 父类 _save_data。"""
        helper._save()
        mock_save.assert_called_once()
        helper.parent._save_data.assert_called_once()


class TestPaymentBatchHelperNoProject:
    """没有项目时的安全操作。"""

    def test_add_no_project(self, helper):
        with patch(f'{_PATCH_TARGET}.show_warning_message'):
            helper.parent.project = None
            helper.add_record()
            helper.dialog_cls.assert_not_called()

    def test_edit_no_project(self, helper):
        with patch(f'{_PATCH_TARGET}.show_warning_message'):
            helper.parent.project = None
            helper.edit_record()
            helper.dialog_cls.assert_not_called()

    def test_delete_no_project(self, helper):
        with patch(f'{_PATCH_TARGET}.show_warning_message'):
            helper.parent.project = None
            helper.delete_record()
