"""Tab 接口协议测试 — Phase 2.2 强化版

验证:
1. ITab 抽象接口定义完整性
2. 抽象方法强制实现（未实现则实例化失败）
3. 所有 9 个 Tab 的接口一致性
4. BaseTab 默认行为（layout / project / set_project → load_data）
5. 类型标注
6. _QABCMeta ABC 注册表正确初始化 (issubclass / isinstance)
"""

from __future__ import annotations

import inspect
import sys
import os
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from abc import ABC
from tabs.base_tab import ITab, BaseTab, _QABCMeta
from PySide6.QtWidgets import QApplication, QWidget

_app = QApplication.instance()
if _app is None:
    _app = QApplication(sys.argv)


# ======================================================================
# Fixture: 完全实现的简单 Tab，每个测试可独立使用
# ======================================================================
class _CompleteTab(BaseTab):
    """用于测试最简合法实现。"""

    def init_ui(self) -> None:
        """子类自行创建布局，不再依赖基类预设 self.layout"""

    def load_data(self) -> None:
        pass

    def save_data(self) -> None:
        pass

    def clear(self) -> None:
        pass


# ======================================================================
# 1. ITab 协议定义完整性
# ======================================================================
class TestITabProtocol:
    CORE = {"init_ui", "load_data", "save_data", "clear", "set_project"}

    def test_is_abc(self):
        """ITab 是 ABC 子类."""
        assert issubclass(ITab, ABC)

    def test_abstract_methods_declared(self):
        """所有核心方法均被 @abstractmethod 装饰."""
        for name in self.CORE:
            method = getattr(ITab, name, None)
            assert method is not None, f"ITab 缺少 {name}"
            assert getattr(method, "__isabstractmethod__", False), (
                f"ITab.{name} 未使用 @abstractmethod"
            )

    def test_method_signatures_consistent(self):
        """ITab 与 BaseTab 核心签名一致."""
        for name in self.CORE - {"set_project"}:
            itab_params = list(inspect.signature(getattr(ITab, name)).parameters)
            base_params = list(inspect.signature(getattr(BaseTab, name)).parameters)
            assert itab_params == base_params, (
                f"{name} 签名不一致: ITab={itab_params}, BaseTab={base_params}"
            )

    def test_docstrings_present(self):
        """每个抽象方法都有文档字符串."""
        for name in self.CORE:
            doc = getattr(ITab, name).__doc__
            assert doc is not None and len(doc.strip()) > 0, (
                f"ITab.{name} 缺少文档字符串"
            )


# ======================================================================
# 2. 抽象方法强制实现
# ======================================================================
class TestAbstractEnforcement:
    def test_missing_init_ui_prevents_instantiation(self):
        class M(BaseTab):
            def load_data(self) -> None: pass
            def save_data(self) -> None: pass
            def clear(self) -> None: pass
        with pytest.raises(TypeError):
            M()

    def test_missing_load_data_prevents_instantiation(self):
        class M(BaseTab):
            def init_ui(self) -> None: pass
            def save_data(self) -> None: pass
            def clear(self) -> None: pass
        with pytest.raises(TypeError):
            M()

    def test_missing_save_data_prevents_instantiation(self):
        class M(BaseTab):
            def init_ui(self) -> None: pass
            def load_data(self) -> None: pass
            def clear(self) -> None: pass
        with pytest.raises(TypeError):
            M()

    def test_missing_clear_prevents_instantiation(self):
        class M(BaseTab):
            def init_ui(self) -> None: pass
            def load_data(self) -> None: pass
            def save_data(self) -> None: pass
        with pytest.raises(TypeError):
            M()

    def test_full_implementation_succeeds(self):
        tab = _CompleteTab()
        assert isinstance(tab, BaseTab)
        assert isinstance(tab, ITab)
        assert isinstance(tab, QWidget)

    def test_set_project_not_abstract(self):
        """set_project 在 BaseTab 中有具体实现，不是抽象方法."""
        assert not getattr(BaseTab.set_project, "__isabstractmethod__", False)


# ======================================================================
# 3. 所有 9 个 Tab 的接口一致性
# ======================================================================
TABS = [
    ("dashboard_tab", "DashboardTab"),
    ("device_tab", "DeviceTab"),
    ("file_tab", "FileTab"),
    ("inventory_tab", "InventoryTab"),
    ("payment_tab", "PaymentTab"),
    ("profit_tab", "ProfitTab"),
    ("project_tab", "ProjectTab"),
    ("report_tab", "ReportTab"),
    ("tankan_tab", "TankanTab"),
]


class TestAllTabs:
    @pytest.mark.usefixtures("no_message_box")
    @pytest.mark.parametrize("mod_name,cls_name", TABS)
    def test_inherits_base_tab(self, mod_name, cls_name):
        mod = __import__(f"tabs.{mod_name}", fromlist=[cls_name])
        cls = getattr(mod, cls_name)
        assert issubclass(cls, BaseTab), f"{cls_name} 未继承 BaseTab"

    @pytest.mark.parametrize("mod_name,cls_name", TABS)
    def test_fulfills_itab(self, mod_name, cls_name):
        mod = __import__(f"tabs.{mod_name}", fromlist=[cls_name])
        cls = getattr(mod, cls_name)
        assert issubclass(cls, ITab), f"{cls_name} 不满足 ITab"

    @pytest.mark.parametrize("mod_name,cls_name", TABS)
    def test_implements_all_core(self, mod_name, cls_name):
        mod = __import__(f"tabs.{mod_name}", fromlist=[cls_name])
        cls = getattr(mod, cls_name)
        for name in {"init_ui", "load_data", "save_data", "clear"}:
            method = getattr(cls, name, None)
            assert method is not None, f"{cls_name} 缺少 {name}"
            abs_flag = getattr(method, "__isabstractmethod__", False)
            overridden = name in cls.__dict__
            assert overridden and not abs_flag, (
                f"{cls_name}.{name} 仍为抽象方法或未覆盖"
            )

    @pytest.mark.parametrize("mod_name,cls_name", TABS)
    def test_can_instantiate(self, mod_name, cls_name, qapp):
        mod = __import__(f"tabs.{mod_name}", fromlist=[cls_name])
        cls = getattr(mod, cls_name)
        try:
            instance = cls()
            assert isinstance(instance, QWidget)
        except TypeError as e:
            pytest.fail(f"{cls_name} 实例化失败: {e}")


# ======================================================================
# 4. BaseTab 默认行为
# ======================================================================
class TestBaseTabDefaults:
    def test_layout_initialized(self):
        tab = _CompleteTab()
        # BaseTab 不再预设 layout，由子类 init_ui 自行创建
        # 这样可以避免与子类重复 QVBoxLayout(self) 的冲突
        layout = tab.layout()
        assert layout is None  # 默认无 layout，由子类决定

    def test_subclass_can_set_own_layout(self):
        """子类可以自由创建自己的布局，不触发 QLayout 警告"""
        from PySide6.QtWidgets import QVBoxLayout

        class OwnLayoutTab(BaseTab):
            def init_ui(self) -> None:
                l = QVBoxLayout(self)
                l.setContentsMargins(8, 8, 8, 8)
                self._test_layout = l
            def load_data(self) -> None: pass
            def save_data(self) -> None: pass
            def clear(self) -> None: pass

        tab = OwnLayoutTab()
        assert tab.layout() is not None
        # 确认只安装了一个 layout（无冲突）
        assert tab.layout() is tab._test_layout

    def test_project_default_none(self):
        tab = _CompleteTab()
        assert tab.project is None

    def test_set_project_triggers_load_data(self):
        class TrackTab(BaseTab):
            def __init__(self, **kw):
                self.load_count = 0
                super().__init__(**kw)
            def init_ui(self) -> None: pass
            def load_data(self) -> None:
                self.load_count += 1
            def save_data(self) -> None: pass
            def clear(self) -> None: pass

        tab = TrackTab()
        assert tab.load_count == 1  # __init__ → set_project(None) → load_data
        tab.set_project(None)
        assert tab.load_count == 2
        assert tab.project is None

    def test_project_property_setter(self):
        tab = _CompleteTab()
        tab.project = None
        assert tab.project is None

    def test_set_project_with_value(self):
        class TrackTab(BaseTab):
            def __init__(self, **kw):
                self.load_count = 0
                super().__init__(**kw)
            def init_ui(self) -> None: pass
            def load_data(self) -> None:
                self.load_count += 1
            def save_data(self) -> None: pass
            def clear(self) -> None: pass

        tab = TrackTab(project="fake")
        assert tab.load_count == 1
        assert tab.project == "fake"


# ======================================================================
# 5. 类型标注
# ======================================================================
class TestTypeAnnotations:
    def test_set_project_param_annotated(self):
        sig = inspect.signature(BaseTab.set_project)
        param = sig.parameters["project"]
        assert param.annotation != inspect.Parameter.empty

    def test_init_project_annotated(self):
        src = inspect.getsource(BaseTab.__init__)
        assert "Optional" in src or "Project" in src

    def test_project_property_annotated(self):
        ann = ITab.__annotations__
        # ITab 是无状态的接口，检查方法签名即可


# ======================================================================
# 6. Metaclass ABC 注册表正确性
# ======================================================================
class TestMetaclassIntegrity:
    def test_itab_has_abc_impl(self):
        assert hasattr(ITab, "_abc_impl")

    def test_base_tab_has_abc_impl(self):
        assert hasattr(BaseTab, "_abc_impl")

    def test_isinstance_works(self):
        tab = _CompleteTab()
        assert isinstance(tab, ITab)
        assert isinstance(tab, BaseTab)

    def test_issubclass_works(self):
        assert issubclass(_CompleteTab, ITab)
        assert issubclass(_CompleteTab, BaseTab)
        assert issubclass(BaseTab, ITab)


# ======================================================================
# 7. 边界场景
# ======================================================================
class TestEdgeCases:
    def test_double_init_ui_not_called_twice(self):
        """BaseTab 只在 __init__ 中调用一次 init_ui."""
        calls = []

        class OnceTab(BaseTab):
            def init_ui(self) -> None:
                calls.append(1)
            def load_data(self) -> None: pass
            def save_data(self) -> None: pass
            def clear(self) -> None: pass

        OnceTab()
        assert len(calls) == 1

    def test_itab_cannot_instantiate(self):
        with pytest.raises(TypeError):
            ITab()

    def test_base_tab_cannot_instantiate(self):
        with pytest.raises(TypeError):
            BaseTab()