"""Phase 2.4 测试：payment_tab.py 拆分为 tabs/payment/ 子包。

验证：
1. 子包模块可独立导入
2. Mixin 方法签名完整
3. 兼容导入：from tabs.payment_tab import PaymentTab 仍可用
4. PaymentTab 继承链路正确
"""

from __future__ import annotations

import importlib
import pytest


# ── 1. 子包模块导入 ──────────────────────────────────────────────────

def test_import_engineering_mixin():
    """engineering_payment 模块可独立导入且导出正确成员。"""
    from tabs.payment.engineering_payment import EngineeringPaymentMixin
    assert EngineeringPaymentMixin is not None


def test_import_intermediary_mixin():
    """intermediary_payment 模块可独立导入且导出正确成员。"""
    from tabs.payment.intermediary_payment import IntermediaryPaymentMixin
    assert IntermediaryPaymentMixin is not None


def test_import_misc_mixin():
    """misc_payment 模块可独立导入且导出正确成员。"""
    from tabs.payment.misc_payment import MiscPaymentMixin
    assert MiscPaymentMixin is not None


def test_import_dialogs():
    """dialogs 模块包含三个对话框类。"""
    from tabs.payment.dialogs import (
        PaymentDialog,
        IntermediaryPaymentDialog,
        MiscPaymentDialog,
    )
    assert PaymentDialog is not None
    assert IntermediaryPaymentDialog is not None
    assert MiscPaymentDialog is not None


def test_import_payment_package():
    """tabs.payment 包 __init__ 正确导出所有符号。"""
    import tabs.payment
    assert hasattr(tabs.payment, "EngineeringPaymentMixin")
    assert hasattr(tabs.payment, "IntermediaryPaymentMixin")
    assert hasattr(tabs.payment, "MiscPaymentMixin")
    assert hasattr(tabs.payment, "PaymentDialog")
    assert hasattr(tabs.payment, "IntermediaryPaymentDialog")
    assert hasattr(tabs.payment, "MiscPaymentDialog")


# ── 2. Mixin 方法签名完整性 ─────────────────────────────────────────

ENGINEERING_METHODS = [
    "_build_engineering_payment_tab",
    "_get_pay_total",
    "_calc_pay_total",
    "load_payment_data",
    "save_payment_info",
    "export_payment_excel",
    "_clear_engineering_payment",
]

INTERMEDIARY_METHODS = [
    "_build_intermediary_payment_tab",
    "_get_inter_total",
    "_calc_inter_total",
    "load_inter_payment_data",
    "save_inter_payment_info",
    "export_inter_payment_excel",
    "_clear_intermediary_payment",
]

MISC_METHODS = [
    "_build_misc_payment_tab",
    "load_misc_payment_data",
    "save_misc_payment_info",
    "add_misc_payment_record",
    "edit_misc_payment_record",
    "delete_misc_payment_record",
    "_refresh_misc_payment_table",
    "export_misc_payment_excel",
]


@pytest.mark.parametrize("method_name", ENGINEERING_METHODS)
def test_engineering_mixin_has_method(method_name):
    from tabs.payment.engineering_payment import EngineeringPaymentMixin
    assert hasattr(EngineeringPaymentMixin, method_name), (
        f"EngineeringPaymentMixin 缺少方法: {method_name}"
    )


@pytest.mark.parametrize("method_name", INTERMEDIARY_METHODS)
def test_intermediary_mixin_has_method(method_name):
    from tabs.payment.intermediary_payment import IntermediaryPaymentMixin
    assert hasattr(IntermediaryPaymentMixin, method_name), (
        f"IntermediaryPaymentMixin 缺少方法: {method_name}"
    )


@pytest.mark.parametrize("method_name", MISC_METHODS)
def test_misc_mixin_has_method(method_name):
    from tabs.payment.misc_payment import MiscPaymentMixin
    assert hasattr(MiscPaymentMixin, method_name), (
        f"MiscPaymentMixin 缺少方法: {method_name}"
    )


# ── 3. 兼容导入 ─────────────────────────────────────────────────────

def test_compat_import_payment_tab():
    """原导入路径 from tabs.payment_tab import PaymentTab 仍可用。"""
    # 清除可能的缓存
    importlib.invalidate_caches()
    from tabs.payment_tab import PaymentTab
    assert PaymentTab is not None


def test_compat_import_dialogs_from_payment_tab():
    """对话框仍可从 payment_tab 导入。"""
    importlib.invalidate_caches()
    from tabs.payment_tab import (
        PaymentDialog,
        IntermediaryPaymentDialog,
        MiscPaymentDialog,
    )
    assert PaymentDialog is not None
    assert IntermediaryPaymentDialog is not None
    assert MiscPaymentDialog is not None


# ── 4. 继承链路 ─────────────────────────────────────────────────────

def test_payment_tab_inherits_from_base_tab():
    """PaymentTab 正确继承 BaseTab。"""
    from tabs.payment_tab import PaymentTab
    from tabs.base_tab import BaseTab
    assert issubclass(PaymentTab, BaseTab)


def test_payment_tab_inherits_from_mixins():
    """PaymentTab 正确继承三个 Mixin。"""
    from tabs.payment_tab import PaymentTab
    from tabs.payment.engineering_payment import EngineeringPaymentMixin
    from tabs.payment.intermediary_payment import IntermediaryPaymentMixin
    from tabs.payment.misc_payment import MiscPaymentMixin

    assert issubclass(PaymentTab, EngineeringPaymentMixin)
    assert issubclass(PaymentTab, IntermediaryPaymentMixin)
    assert issubclass(PaymentTab, MiscPaymentMixin)


# ── 5. 公共方法可达性 ───────────────────────────────────────────────

def test_payment_tab_has_public_methods():
    """PaymentTab 实例继承所有 Mixin 的公共方法。"""
    from tabs.payment_tab import PaymentTab

    # 工程付款方法
    assert hasattr(PaymentTab, "load_payment_data")
    assert hasattr(PaymentTab, "save_payment_info")
    assert hasattr(PaymentTab, "export_payment_excel")

    # 居间人付款方法
    assert hasattr(PaymentTab, "load_inter_payment_data")
    assert hasattr(PaymentTab, "save_inter_payment_info")
    assert hasattr(PaymentTab, "export_inter_payment_excel")

    # 杂项付款方法
    assert hasattr(PaymentTab, "load_misc_payment_data")
    assert hasattr(PaymentTab, "save_misc_payment_info")
    assert hasattr(PaymentTab, "add_misc_payment_record")
    assert hasattr(PaymentTab, "edit_misc_payment_record")
    assert hasattr(PaymentTab, "delete_misc_payment_record")
    assert hasattr(PaymentTab, "export_misc_payment_excel")

    # 公共跨 Tab 方法
    assert hasattr(PaymentTab, "load_data")
    assert hasattr(PaymentTab, "save_data")
    assert hasattr(PaymentTab, "set_project")
    assert hasattr(PaymentTab, "init_ui")


# ── 6. 回归：Tab 切换自动保存应静默 ─────────────────────────────────

def _make_payment_tab_stub():
    """构造一个无需 Qt 的 PaymentTab 存根，仅用于验证 save_data 静默行为。"""
    from unittest.mock import MagicMock
    from tabs.payment_tab import PaymentTab

    # 绕过 QWidget.__init__，直接初始化 Mixin 所需的控件属性
    tab = PaymentTab.__new__(PaymentTab)
    tab.project = MagicMock()
    tab.project.name = "测试项目"
    tab._save_data = MagicMock()

    # 工程付款控件
    tab.pay_proj_name = MagicMock(text=MagicMock(return_value="测试项目"))
    tab.pay_panel_count = MagicMock(value=MagicMock(return_value=100))
    tab.pay_unit_price = MagicMock(value=MagicMock(return_value=2.5))
    tab.pay_company = MagicMock(text=MagicMock(return_value="澄观新能源"))
    tab.pay_tax_no = MagicMock(text=MagicMock(return_value=""))
    tab.pay_bank = MagicMock(text=MagicMock(return_value=""))
    tab.pay_bank_no = MagicMock(text=MagicMock(return_value=""))

    # 居间人付款控件
    tab.inter_name = MagicMock(text=MagicMock(return_value="张三"))
    tab.inter_phone = MagicMock(text=MagicMock(return_value=""))
    tab.inter_idcard = MagicMock(text=MagicMock(return_value=""))
    tab.inter_bank = MagicMock(text=MagicMock(return_value=""))
    tab.inter_bank_no = MagicMock(text=MagicMock(return_value=""))
    tab.inter_fee_mode = MagicMock(currentText=MagicMock(return_value="按W计费"))
    tab.inter_unit_price = MagicMock(value=MagicMock(return_value=0.3))
    tab.inter_capacity = MagicMock(value=MagicMock(return_value=500))
    tab.inter_panel_price = MagicMock(value=MagicMock(return_value=0.0))
    tab.inter_panel_count = MagicMock(value=MagicMock(return_value=0))

    return tab


def test_save_data_is_silent_on_tab_switch(monkeypatch):
    """Tab 切换触发的 save_data() 不应弹出任何保存成功提示。"""
    from unittest.mock import MagicMock
    import tabs.payment.engineering_payment as eng_mod
    import tabs.payment.intermediary_payment as inter_mod
    import tabs.payment.misc_payment as misc_mod

    eng_spy = MagicMock()
    inter_spy = MagicMock()
    misc_spy = MagicMock()
    monkeypatch.setattr(eng_mod, "show_success_message", eng_spy)
    monkeypatch.setattr(inter_mod, "show_success_message", inter_spy)
    monkeypatch.setattr(misc_mod, "show_success_message", misc_spy)

    tab = _make_payment_tab_stub()
    tab.save_data()

    eng_spy.assert_not_called()
    inter_spy.assert_not_called()
    misc_spy.assert_not_called()


def test_button_save_still_shows_success_message(monkeypatch):
    """用户主动点击保存按钮时仍应弹出成功提示。"""
    from unittest.mock import MagicMock
    import tabs.payment.engineering_payment as eng_mod

    eng_spy = MagicMock()
    monkeypatch.setattr(eng_mod, "show_success_message", eng_spy)

    tab = _make_payment_tab_stub()
    tab.save_payment_info()  # 默认 silent=False

    eng_spy.assert_called_once()
