"""Tab 统一接口协议与基类。

本模块定义了 ITab 抽象接口协议和 BaseTab 基类，所有业务 Tab
必须继承 BaseTab 并实现 ITab 定义的核心方法。

同时也定义了 Mixin 宿主协议（TankanTabProtocol / PaymentTabProtocol），
供 GongshangMixin / HuyongMixin / PaymentMixins 声明它们对宿主的依赖。

Phase 2.2: Tab 接口协议抽象 — 强化版

设计要点
--------
- ITab 使用标准 abc.ABC，不直接依赖 QWidget，作为纯净的接口协议层。
- BaseTab 使用组合 metaclass ``_QABCMeta`` 同时兼容 QWidget 和 ABC，
  所有子类必须实现 @abstractmethod 声明的方法，否则实例化时报 TypeError。
- ``__init__`` 中通过 ``set_project()`` 触发 ``load_data()``，
  保证项目关联即加载的一致性语义。
- MixinProtocol 使用 typing.Protocol（PEP 544），实现结构化子类型检查。
"""

from __future__ import annotations

__all__ = ["ITab", "BaseTab", "TankanTabProtocol", "PaymentTabProtocol"]

from abc import ABC, ABCMeta, abstractmethod
from typing import TYPE_CHECKING, Optional, Protocol, runtime_checkable

from PySide6.QtWidgets import QWidget

if TYPE_CHECKING:
    from models import Project


def resolve_initial_projects(parent) -> list:
    """从父级（通常为 MainWindow）安全提取当前项目列表。

    用于 Tab 在 ``__init__`` 中兜底缓存初始项目，避免
    ``EventBus.projects_updated`` 信号在 Tab 懒加载前已发射、导致
    看板/概览统计首次显示为 0 的回归（见 FP-12 修复记录）。
    """
    if parent is None:
        return []
    projects = getattr(parent, "projects", None)
    return list(projects) if projects else []


# ---------------------------------------------------------------------------
# Mixin 宿主协议（结构化子类型检查，PEP 544）
# ---------------------------------------------------------------------------

@runtime_checkable
class TankanTabProtocol(Protocol):
    """GongshangMixin / HuyongMixin 期望宿主 Tab 提供的接口"""
    project: Optional["Project"]

    def _save_data(self) -> None: ...


@runtime_checkable
class PaymentTabProtocol(Protocol):
    """Payment Mixins 期望宿主 Tab 提供的接口"""
    project: Optional["Project"]

    def _save_data(self) -> None: ...

    def load_data(self) -> None: ...


# ---------------------------------------------------------------------------
# 组合 metaclass
# ---------------------------------------------------------------------------
class _QABCMeta(ABCMeta, type(QWidget)):
    """同时兼容 QWidget 继承与 Python ABC 抽象机制的 metaclass。

    MRO: ABCMeta → Shiboken.ObjectType → type
    ABCMeta 居前，确保 ``__new__`` / ``__init__`` 优先初始化
    ABC 注册表 (``_abc_impl``)，避免 ``isinstance`` / ``issubclass``
    出现 ``AttributeError: '_abc_impl'``。

    显式覆盖 ``__call__`` 以绕过 Shiboken.ObjectType 的 C-level
    ``__call__`` slot 覆盖，确保实例化时强制执行 ABC 抽象方法检查。
    """

    def __call__(cls, *args, **kwargs):
        """实例化入口：先检查抽象方法，通过后再创建实例。"""
        if cls.__abstractmethods__:
            names = ", ".join(sorted(cls.__abstractmethods__))
            raise TypeError(
                f"Can't instantiate abstract class {cls.__name__} "
                f"with abstract method{'s' if ',' in names else ''} {names}"
            )
        return super().__call__(*args, **kwargs)


# ---------------------------------------------------------------------------
# ITab 接口协议
# ---------------------------------------------------------------------------
class ITab(ABC):
    """Tab 统一接口协议 (Interface Protocol)。

    定义所有 Tab 必须实现的核心方法签名，确保调用方可以
    以一致的方式操作任意 Tab。

    抽象方法
    --------
    init_ui : 构建 Tab 的全部 UI 组件。
    load_data : 从当前项目对象加载数据到 UI 控件。
    save_data : 将 UI 控件的当前值写回项目对象并持久化。
    clear : 清空所有 UI 控件并重置到初始状态。
    set_project : 设置当前关联的项目对象。
    """

    @abstractmethod
    def init_ui(self) -> None:
        """初始化并构建 Tab 的全部 UI 组件。

        该方法在 ``BaseTab.__init__`` 中自动调用，子类只需在这里
        创建控件、布局、信号连接，无需手动调用。
        """

    @abstractmethod
    def load_data(self) -> None:
        """从 ``self.project`` 加载数据到 UI 控件。

        调用时机
        --------
        - ``set_project()`` 设置新项目后自动调用
        - 外部需要刷新当前 Tab 时显式调用
        """

    @abstractmethod
    def save_data(self) -> None:
        """保存 UI 控件当前值到 ``self.project`` 并触发持久化。

        子类实现应调用 ``EventBus.instance().save_data_requested.emit()``
        或等效机制确保数据落盘。
        """

    @abstractmethod
    def clear(self) -> None:
        """清空 / 重置该 Tab 的所有 UI 控件到初始状态。

        通常在项目切换或关闭时调用，不应触发数据保存。
        """

    @abstractmethod
    def set_project(self, project: Optional["Project"]) -> None:
        """设置当前关联的项目对象。

        Parameters
        ----------
        project : Project | None
            Project 实例，或 ``None`` 表示解除关联。
        """


# ---------------------------------------------------------------------------
# BaseTab 基类
# ---------------------------------------------------------------------------
class BaseTab(QWidget, ITab, metaclass=_QABCMeta):
    """Tab 基类，提供默认的布局初始化和 ``set_project`` 逻辑。

    子类需实现 ``init_ui`` / ``load_data`` / ``save_data`` /
    ``clear`` / ``set_project`` 五个抽象方法。

    使用示例
    --------

    .. code-block:: python

        class MyTab(BaseTab):
            def init_ui(self) -> None:
                label = QLabel("Hello")
                # 自行创建并安装布局
                from PySide6.QtWidgets import QVBoxLayout
                layout = QVBoxLayout(self)
                layout.addWidget(label)

            def load_data(self) -> None: ...
            def save_data(self) -> None: ...
            def clear(self) -> None: ...
            def set_project(self, project) -> None:
                super().set_project(project)
    """

    # ------------------------------------------------------------------
    # 抽象方法（继承自 ITab，子类必须实现）
    # ------------------------------------------------------------------

    @abstractmethod
    def init_ui(self) -> None:
        """初始化并构建 Tab 的全部 UI 组件。"""

    @abstractmethod
    def load_data(self) -> None:
        """从当前项目对象加载数据到 UI 控件。"""

    @abstractmethod
    def save_data(self) -> None:
        """将 UI 控件的当前值写回项目对象并持久化。"""

    @abstractmethod
    def clear(self) -> None:
        """清空 / 重置该 Tab 的所有 UI 控件到初始状态。"""

    # ------------------------------------------------------------------
    # 具体实现
    # ------------------------------------------------------------------

    def __init__(
        self,
        project: Optional["Project"] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        """初始化 BaseTab。

        Parameters
        ----------
        project : Project | None
            关联的 Project 对象，默认为 ``None``。
        parent : QWidget | None
            父级 QWidget。
        """
        super().__init__(parent)
        self._project: Optional["Project"] = None
        # 子类 init_ui 自行创建布局，此处不预先设置，避免与子类冲突
        self.init_ui()
        # 通过 set_project 触发 load_data，保证项目关联即加载的一致性语义
        self.set_project(project)

    # ------------------------------------------------------------------
    # property：统一对外暴露 project
    # ------------------------------------------------------------------
    @property
    def project(self) -> Optional["Project"]:
        """当前关联的 Project 实例。"""
        return self._project

    @project.setter
    def project(self, value: Optional["Project"]) -> None:
        self._project = value

    # ------------------------------------------------------------------
    # set_project：默认实现（子类可覆盖并调用 super()）
    # ------------------------------------------------------------------

    def set_project(self, project: Optional["Project"]) -> None:
        """设置当前项目并自动调用 ``load_data``。

        Parameters
        ----------
        project : Project | None
            要关联的 Project 实例。``None`` 表示解除关联。
        """
        self._project = project
        self.load_data()