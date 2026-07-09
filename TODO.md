# 技术债务追踪清单

> 持续维护，在每个阶段结束时更新。
> 标记了预估影响和触发条件，便于按优先级排序。

---

## P0 — 架构违规（已全部清空 ✅）

| # | 项 | 状态 | 备注 |
|---|-----|------|------|
| — | config.py 反向依赖 services | ✅ 已修复 | Phase 1 T1.1 |
| — | Tab 直连 DB | ✅ 已修复 | Phase 1 T1.2 |
| — | Project 双份维护 88 行同步代码 | ✅ 已修复 | Phase 1 T1.3 |

---

## P1 — 可维护性（待办）

| # | 项 | 影响 | 触发条件 |
|---|-----|------|---------|
| TD-1 | `@cache` 装饰器键冲突风险 | 低 | 复杂参数组合时产生的哈希碰撞，极低概率 |
| TD-2 | `Project.payments` 仍用 `List[Dict]` 而非 `List[PaymentRecord]` | 中 | 需要同时修改 `payment/` 目录下所有对话框代码 |
| TD-3 | `Project.pay_info` / `inter_pay_info` 仍用 `Dict` | 中 | 同上，与 TD-2 一起处理 |
| TD-4 | `logging_config.py` 中 Logger 单例与标准 logging 模块并存 | 低 | 行为一致但不优雅，可统一为模块级 Logger |
| TD-5 | `font_utils.py` 目录归属不明确 | 低 | 应归入 `config/` 或 `utils/` |
| TD-6 | `storage/file_storage.py` 的 `delete_file`/`list_files`/`get_file_size` 未改为异常模式 | 低 | `save_file` 已改，其他函数可后续统一 |
| TD-7 | `db/compat.py` 中的 ConnectionPool 应标记为最终移除目标 | 低 | 当 `test_db_pool.py` 不再有引用时移除 |

---

## P2 — 代码整洁（待办）

| # | 项 | 影响 | 触发条件 |
|---|-----|------|---------|
| TD-8 | `tabs/project_tab.py` 仍使用扁平字段（`user_name` 等）而非 `customer.name` | 中 | 逐步迁移，短期内保持兼容 |
| TD-9 | 项目树中使用 emoji 做状态标记，不一致 | 低 | 统一为 CSS/图标方案 |
| TD-10 | `main.py` 中 `_create_left_panel()` 仍 ~70 行 | 低 | 可抽为独立 `LeftPanel` 类 |

---

## P3 — 新功能前置条件

| # | 项 | 影响 | 触发条件 |
|---|-----|------|---------|
| TD-11 | 补全 `event_bus.py` 的信号类型标注（`pyqtSignal` → 带类型参数） | 中 | 引入类型检查时 |
| TD-12 | `services/project_service.py` 中 `check_database_integrity()` 实现过于简单 | 低 | 需要真正完整性检查时 |
| TD-13 | `handlers/export_handler.py` 的 `export_statistics_report()` 未纳入模板方法 | 低 | 增加类似导出格式时合并 |

---

## 已关闭

| # | 项 | 关闭原因 | 解决阶段 |
|---|-----|---------|---------|
| — | config.py 反向依赖 | 修复 | Phase 1 |
| — | Tab 直连 DB | 修复 | Phase 1 |
| — | Project 双份维护 | 修复 | Phase 1 |
| — | db/_state.py 透传层 | 删除 | Phase 1 |
| — | ConnectionPool 死代码 | 移入 compat | Phase 1 |
| — | test_missing_reportlab 测试失败 | 修复（reportlab 已安装） | Phase 2 |
| — | from_dict 中 customer.name → user_name 映射 Bug | 修复 | Phase 2 |
| — | models.py 包拆分 | 完成 | Phase 3 |
| — | config/ 目录规范化 | 完成 | Phase 3 |
| — | base_data.py 空壳 | 删除 | Phase 3 |
| — | main.py TabLoader 拆分 | 完成 | Phase 3 |
| — | conftest.py temp_db 引用已删除的 _state | 修复 | Phase 4 事后 |
