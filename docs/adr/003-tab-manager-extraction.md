# ADR-003: TabManager 职责拆分

**日期**: 2026-06-27
**状态**: 已实施
**影响范围**: `main.py`, `tabs/tab_manager.py`

## 上下文

`main.py` 的 `PVAllInOne` 类（566 行）同时承担了：
1. 应用生命周期管理 ✅
2. Tab 懒加载编排 ❌ 可以拆分
3. EventBus 信号连接 ✅
4. 左侧面板 UI 构建（~70 行，内聚可保留）

Tab 懒加载逻辑涉及 80+ 行紧耦合的 `_tab_instances`/`_tab_loaded`/`_is_loading_tab` 内部状态。

## 决策

创建 `tabs/tab_manager.py` 的 `TabManager` 类，封装：
- Tab 注册表（10 个 Tab 的模块路径 + 类名）
- 懒加载机制（首次切换时 import + 实例化 + 挂载）
- 项目切换自动刷新
- Tab 实例访问器

## 理由

- `PVAllInOne` 职责过多，难以测试（main.py 0 测试覆盖）
- Tab 懒加载是可独立测试的功能
- `TabManager` 的接口只是 `setup()` + `on_project_changed()` + `get_instance()`，耦合度低

## 后果

- main.py 从 566→479 行（−87 行）
- TabManager 123 行，可独立测试
- `PVAllInOne.delete_project()` 中将 `tab.clear()` 循环替换为 `self._tab_mgr.on_project_cleared()`
- `load_project_data()` 中将 `tab.set_project()` 循环替换为 `self._tab_mgr.on_project_changed()`
