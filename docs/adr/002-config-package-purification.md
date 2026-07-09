# ADR-002: config 包纯配置化

**日期**: 2026-06-27
**状态**: 已实施
**影响范围**: `config/`, `services/device_service.py`, `utils/__init__.py`

## 上下文

`config.py` 本来是纯配置层，但混合了：
- 配置常量（`WindowConfig`, `ComponentConfig` 等）✅
- 设备型号库的惰性加载逻辑（`_ensure_loaded()`）❌ 层污染
- 4 个模块级可变列表（`PV_MODULE_LIST`, `INVERTER_LIST` 等）❌ 充当运行时数据仓库

`config.py` 调用了 `services.device_service` → 形成**反向依赖**（配置层依赖业务层）。

## 决策

1. 将 `_ensure_loaded()` 和所有设备列表变量从 config.py 移除
2. 新增 `DeviceSpecLoader` 单例类（位于 `services/device_service.py`）管理设备型号库加载
3. `config.py` → `config/__init__.py` 移入包，仅保留纯配置
4. JSON 数据文件移入 `config/data/` 子目录

## 理由

- 配置层不应感知业务层的存在，这是基础架构原则
- `_ensure_loaded()` 依赖 `services/device_service` 形成循环依赖风险（`services/project_service.py` 又 import `config`）
- `DeviceSpecLoader` 是深度模块（小接口 + 大实现），替代 4 个全局可变列表

## 后果

- config/ 现在是纯 Python 包，`from config import STYLE_SHEET` 仍然有效
- 所有引用 `config.PV_MODULE_LIST` 的地方改为 `DeviceSpecLoader().get_modules()`
- 新增 `utils/build_panel_presets()` 改用 DeviceSpecLoader
