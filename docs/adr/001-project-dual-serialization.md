# ADR-001: Project 双格式序列化

**日期**: 2026-06-27
**状态**: 已实施
**影响范围**: `models/`, `services/project_service.py`, `tabs/`

## 上下文

原有 `Project` dataclass 同时维护两套数据表示：
1. 22 个扁平字段（`user_name`, `gender`, `bank_card` 等）
2. 4 个领域 dataclass（`CustomerInfo`, `CompanyInfo`, `BankInfo`, `ProjectProgress`）

两者之间通过 `_sync_flat_to_domain()` / `_sync_domain_to_flat()` 同步。

## 决策

1. `to_dict()` **同时输出**扁平字段 + 领域对象（不再 pop 领域对象）
2. `from_dict()` 优先尝试从领域对象恢复，回退到扁平字段
3. 删除 `_sync_domain_to_flat()`（22 行死代码，未被任何地方调用）
4. `_sync_flat_to_domain()` 标记为废弃，仅用于旧 JSON 迁移

## 理由

- 存量 UI 代码仍大量引用扁平字段（`project.user_name`），直接移除会破坏兼容性
- 双输出确保无论新旧版本读取都能正确重建
- 领域对象是序列化"主源"，扁平字段是兼容"副源"
- 发现并修复了 `from_dict` 中 `customer.name` → `user_name` 的字段映射 Bug

## 后果

- to_dict 输出体积略增（多了一组冗余字段），但对 JSON 存储影响可忽略
- 后续重构可逐步将 UI 代码从扁平字段迁移到领域对象
