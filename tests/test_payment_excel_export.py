"""付款 Excel 导出的 characterization 测试（模块 F / F5 前置）。

目的：锁死三个 GUI 耦合的导出方法当前产出的 workbook 结构，
为后续抽出 `write_payment_sheet` 深模块提供回归护栏。

策略：
- 用轻量 harness 混入对应的 *PaymentMixin（这些 mixin 无 __init__、导出路径不触碰真实控件）。
- 通过 monkeypatch 收口所有 GUI 接缝：
  * QFileDialog.getSaveFileName -> 返回临时路径（或空串模拟取消）
  * show_warning/error/success_message -> MagicMock
  * os.startfile -> no-op
  * db.get_payments -> 返回 fixture 记录（工程/居间导出依赖它）
- 导出后重新 openpyxl 打开落盘文件，断言标题/表头/数据/合计/签字区。
"""

from __future__ import annotations

import os
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from PySide6.QtWidgets import QApplication

import db
import tabs.payment.misc_payment as misc_mod
import tabs.payment.engineering_payment as eng_mod
import tabs.payment.intermediary_payment as inter_mod


# ── 夹具 ──────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def qapp():
    """提供一个 QApplication，防止任何未预期的控件构造报错。"""
    app = QApplication.instance() or QApplication(sys.argv)
    yield app


@pytest.fixture
def saved_path(tmp_path):
    return str(tmp_path / "out.xlsx")


@pytest.fixture
def patch_gui(monkeypatch, saved_path):
    """收口三个模块的 GUI 接缝，统一指向 saved_path。"""
    for mod in (misc_mod, eng_mod, inter_mod):
        monkeypatch.setattr(
            mod.QFileDialog, "getSaveFileName",
            staticmethod(lambda *a, **k: (saved_path, "")),
        )
        monkeypatch.setattr(mod, "show_warning_message", MagicMock())
        monkeypatch.setattr(mod, "show_error_message", MagicMock())
        monkeypatch.setattr(mod, "show_success_message", MagicMock())
    monkeypatch.setattr(os, "startfile", lambda p: None)
    yield


@pytest.fixture
def fake_misc_records():
    return [
        {"expense_type": "运输费", "amount": 1200.5, "pay_date": "2026-01-10", "remark": "卡车"},
        {"expense_type": "餐饮", "amount": 350.0, "pay_date": "2026-02-20", "remark": ""},
    ]


@pytest.fixture
def fake_eng_records():
    return [
        {"batch_name": "首批", "ratio": 50, "paid_amount": 5000.0, "pay_date": "2026-01-15", "remark": "预付款"},
        {"batch_name": "尾款", "ratio": 50, "paid_amount": 5000.0, "pay_date": "2026-03-30", "remark": ""},
    ]


@pytest.fixture
def fake_inter_records():
    return [
        {"batch_name": "阶段一", "ratio": 30, "paid_amount": 3000.0, "pay_date": "2026-01-12", "remark": ""},
    ]


# 轻量 harness：仅混入 mixin，不构造任何真实控件
class _MiscHarness(misc_mod.MiscPaymentMixin):
    pass


class _EngHarness(eng_mod.EngineeringPaymentMixin):
    pass


class _InterHarness(inter_mod.IntermediaryPaymentMixin):
    pass


# ── 杂项付款导出 ───────────────────────────────────────────────────────

def test_misc_export_builds_expected_workbook(qapp, patch_gui, saved_path, fake_misc_records):
    import openpyxl

    h = _MiscHarness()
    h.project = SimpleNamespace(name="测试项目")
    h._get_misc_records = lambda: fake_misc_records
    h.export_misc_payment_excel()

    wb = openpyxl.load_workbook(saved_path)
    ws = wb.active
    assert ws.title == "杂项付款明细"
    assert ws["A1"].value == "测试项目 - 杂项付款明细"

    headers = [ws.cell(row=3, column=c).value for c in range(1, 6)]
    assert headers == ["序号", "费用类型", "付款金额(元)", "付款日期", "备注"]

    # 第一行数据（序号从 1 开始）
    assert ws.cell(row=4, column=1).value == 1
    assert ws.cell(row=4, column=2).value == "运输费"
    assert ws.cell(row=4, column=3).value == pytest.approx(1200.5)
    assert ws.cell(row=4, column=3).number_format == "#,##0.00"
    assert ws.cell(row=5, column=3).value == pytest.approx(350.0)

    # 合计行 = len(records) + 5 = 7
    assert ws.cell(row=7, column=1).value == "合计"
    assert ws.cell(row=7, column=3).value == pytest.approx(1550.5)
    assert ws.cell(row=7, column=3).number_format == "#,##0.00"


def test_misc_export_no_project_shows_warning_and_writes_nothing(
    qapp, patch_gui, saved_path,
):
    h = _MiscHarness()
    h.project = None
    h.export_misc_payment_excel()

    assert not os.path.exists(saved_path)
    misc_mod.show_warning_message.assert_called_once()


def test_misc_export_cancel_dialog_writes_nothing(
    qapp, saved_path, monkeypatch, fake_misc_records,
):
    monkeypatch.setattr(
        misc_mod.QFileDialog, "getSaveFileName",
        staticmethod(lambda *a, **k: ("", "")),
    )
    monkeypatch.setattr(misc_mod, "show_warning_message", MagicMock())
    monkeypatch.setattr(misc_mod, "show_error_message", MagicMock())
    monkeypatch.setattr(misc_mod, "show_success_message", MagicMock())
    monkeypatch.setattr(os, "startfile", lambda p: None)

    h = _MiscHarness()
    h.project = SimpleNamespace(name="P")
    h._get_misc_records = lambda: fake_misc_records
    h.export_misc_payment_excel()

    assert not os.path.exists(saved_path)


def test_misc_export_empty_records_total_zero(qapp, patch_gui, saved_path):
    import openpyxl

    h = _MiscHarness()
    h.project = SimpleNamespace(name="空项目")
    h._get_misc_records = lambda: []
    h.export_misc_payment_excel()

    wb = openpyxl.load_workbook(saved_path)
    ws = wb.active
    # 合计行 = 0 + 5 = 5
    assert ws.cell(row=5, column=1).value == "合计"
    assert ws.cell(row=5, column=3).value == pytest.approx(0)


# ── 工程付款导出 ───────────────────────────────────────────────────────

def test_eng_export_builds_expected_workbook(qapp, patch_gui, saved_path, fake_eng_records, monkeypatch):
    import openpyxl

    h = _EngHarness()
    h.project = SimpleNamespace(
        name="X项目",
        pay_info={
            "proj_name": "X项目", "panel_count": 1000, "unit_price": 5.0,
            "company": "甲建筑", "tax_no": "T123", "bank": "工行", "bank_no": "B456",
        },
    )
    monkeypatch.setattr(db, "get_payments", lambda name, ptype: fake_eng_records)
    h.export_payment_excel()

    wb = openpyxl.load_workbook(saved_path)
    ws = wb.active
    assert ws.title == "付款明细"
    assert ws["A1"].value == "光伏项目施工队分批次付款明细表"

    # 项目信息行（row 3）
    assert ws.cell(row=3, column=2).value == "X项目"
    assert ws.cell(row=3, column=5).value == "1000 块"
    assert ws.cell(row=3, column=7).value == "5.00 元/块"
    assert ws.cell(row=3, column=8).value == "总价：5,000.00 元"

    headers = [ws.cell(row=5, column=c).value for c in range(1, 9)]
    assert headers == [
        "序号", "付款批次", "支付比例", "应付款金额（元）",
        "实际付款金额（元）", "付款日期", "付款状态", "备注",
    ]

    # 数据行：total = 1000 * 5 = 5000；ratio 50% -> due 2500；paid 5000 -> 已付清
    assert ws.cell(row=6, column=1).value == 1
    assert ws.cell(row=6, column=2).value == "首批"
    assert ws.cell(row=6, column=3).value == pytest.approx(0.5)
    assert ws.cell(row=6, column=3).number_format == "0.00%"
    assert ws.cell(row=6, column=4).value == pytest.approx(2500.0)
    assert ws.cell(row=6, column=5).value == pytest.approx(5000.0)
    assert ws.cell(row=6, column=7).value == "已付清"

    # 合计行 = 8（表头 5 + 2 数据行）
    assert ws.cell(row=8, column=1).value == "合计"
    assert ws.cell(row=8, column=4).value == pytest.approx(5000.0)
    assert ws.cell(row=8, column=5).value == pytest.approx(10000.0)

    # 签字区
    assert ws.cell(row=10, column=1).value == "公司名称："
    assert ws.cell(row=10, column=2).value == "甲建筑"
    assert ws.cell(row=11, column=1).value == "开户行："
    assert ws.cell(row=11, column=2).value == "工行"
    assert ws.cell(row=13, column=1).value == "工程公司签字："


def test_eng_export_missing_pay_info_empty_records(qapp, patch_gui, saved_path, monkeypatch):
    import openpyxl

    h = _EngHarness()
    h.project = SimpleNamespace(name="无信息项目")  # 无 pay_info 属性
    monkeypatch.setattr(db, "get_payments", lambda name, ptype: [])
    h.export_payment_excel()

    wb = openpyxl.load_workbook(saved_path)
    ws = wb.active
    # 合计行 = 表头 5 + 0 数据 = 6
    assert ws.cell(row=6, column=1).value == "合计"
    assert ws.cell(row=6, column=4).value == pytest.approx(0)
    assert ws.cell(row=6, column=5).value == pytest.approx(0)


# ── 居间费导出 ─────────────────────────────────────────────────────────

def test_inter_export_builds_expected_workbook(qapp, patch_gui, saved_path, fake_inter_records, monkeypatch):
    import openpyxl

    h = _InterHarness()
    h.project = SimpleNamespace(
        name="Y项目",
        inter_pay_info={"fee_mode": "按W计费", "name": "张三"},
    )
    h._get_inter_total = lambda: 10000.0
    monkeypatch.setattr(db, "get_payments", lambda name, ptype: fake_inter_records)
    h.export_inter_payment_excel()

    wb = openpyxl.load_workbook(saved_path)
    ws = wb.active
    assert ws.title == "居间费明细"
    assert ws["A1"].value == "光伏项目居间费支付明细表"

    # 项目信息行（row 3）
    assert ws.cell(row=3, column=3).value == "Y项目"
    assert ws.cell(row=3, column=6).value == "张三"
    assert ws.cell(row=3, column=9).value == "10,000.00 元 (按W计费)"

    headers = [ws.cell(row=5, column=c).value for c in range(1, 10)]
    assert headers == [
        "序号", "付款批次", "支付比例(%)", "应付款金额(元)", "实际付款金额(元)",
        "付款日期", "备注", "剩余待付金额(元)", "付款状态",
    ]

    # 数据：total=10000, ratio 30% -> due 3000; paid 3000 -> remain 0 -> 已付清
    assert ws.cell(row=6, column=1).value == 1
    assert ws.cell(row=6, column=2).value == "阶段一"
    assert ws.cell(row=6, column=3).value == 30
    assert ws.cell(row=6, column=4).value == pytest.approx(3000.0)
    assert ws.cell(row=6, column=5).value == pytest.approx(3000.0)
    assert ws.cell(row=6, column=8).value == pytest.approx(0.0)
    assert ws.cell(row=6, column=9).value == "已付清"

    # 合计行 = len(records) + 6 = 7；paid_sum=3000, remain_sum=7000
    assert ws.cell(row=7, column=1).value == "合计"
    assert ws.cell(row=7, column=5).value == pytest.approx(3000.0)
    assert ws.cell(row=7, column=8).value == pytest.approx(7000.0)

    # 签字区 = total_row + 2 = 9
    assert ws.cell(row=9, column=1).value == "居间人签字：张三"


def test_inter_export_no_project_shows_warning_and_writes_nothing(
    qapp, patch_gui, saved_path,
):
    h = _InterHarness()
    h.project = None
    h.export_inter_payment_excel()

    assert not os.path.exists(saved_path)
    inter_mod.show_warning_message.assert_called_once()
