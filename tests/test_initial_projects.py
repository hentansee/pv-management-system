"""Tests for tabs.base_tab.resolve_initial_projects.

纯函数单测——无需 QApplication，锁定 FP-12 修复：看板/概览 Tab 在
__init__ 时从父级（MainWindow）兜底取项目列表，避免统计首次显示为 0。
"""
import pytest

from tabs.base_tab import resolve_initial_projects


class _FakeParent:
    def __init__(self, projects):
        self.projects = projects


def test_parent_none_returns_empty():
    assert resolve_initial_projects(None) == []


def test_parent_without_projects_attr_returns_empty():
    # 普通 object 没有 projects 属性 -> 返回 []
    assert resolve_initial_projects(object()) == []


def test_parent_with_empty_list_returns_empty():
    assert resolve_initial_projects(_FakeParent([])) == []


def test_parent_with_projects_returns_same_items():
    expected = [1, 2, 3]
    result = resolve_initial_projects(_FakeParent(expected))
    assert result == expected


def test_return_is_copy_not_alias():
    original = [1, 2, 3]
    result = resolve_initial_projects(_FakeParent(original))
    result.append(4)
    # 原列表不受影响（返回的是 list() 副本）
    assert original == [1, 2, 3]
    assert result == [1, 2, 3, 4]
