# ADR-004: DeviceSpecLoader 替代 config 全局变量

**日期**: 2026-06-27
**状态**: 已实施
**影响范围**: `services/device_service.py`, `config/`, `utils/__init__.py`

## 上下文

原有设备型号库加载方式：
1. `config.py` 中 4 个模块级可变列表（`PV_MODULE_LIST`, `INVERTER_LIST`, `DC_CABLE`, `AC_CABLE`）
2. `config.py` 通过 `_ensure_loaded()` 惰性加载，但反向依赖 `services.device_service`
3. 调用方通过 `from config import PV_MODULE_LIST` 获取数据，调用方需手动调用 `_ensure_loaded()`

## 决策

在 `services/device_service.py` 中创建 `DeviceSpecLoader` 单例类：
- `get_modules()` → `List[PVModule]`（返回不可变副本）
- `get_inverters()` → `List[InverterInfo]`
- `get_modules_by_brand()` → `Dict[str, list]`
- `get_inverters_by_brand()` → `Dict[str, list]`
- `get_all_cables()` / `get_dc_cables()` / `get_ac_cables()`
- 首次调用时惰性加载并缓存

保留 `load_pv_module_list()` / `load_inverter_list()` / `load_cable_lists()` 向后兼容。

## 理由

- 消除 config.py 的反向依赖（配置层不应 import 业务层）
- 单例模式确保缓存在应用生命周期内只查询一次数据库
- 不可变副本防止调用方误修改内部缓存
- 向后兼容函数确保升级无感

## 后果

- 删除 config.py 中 4 个模块级可变列表和 ~48 行惰性加载代码
- `build_panel_presets()` 改为使用 `DeviceSpecLoader`
- DeviceSpecLoader 新增 17 个单元测试覆盖
