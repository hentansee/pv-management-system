# 代码优化与Bug修复 - PRD

## Overview
- **Summary**: 分析并修复代码中的性能问题和潜在bug
- **Purpose**: 提升软件稳定性和性能
- **Target Users**: 光伏设计工具的所有用户

## Goals
- [ ] 修复潜在bug
- [ ] 优化关键性能热点
- [ ] 提升代码质量

## Non-Goals (Out of Scope)
- 不改变核心算法逻辑
- 不添加新功能

## Background & Context
通过代码分析，发现以下问题：

### 性能问题
1. `panel_layout_engine.py` 中 `min()`/`max()` 多次遍历列表
2. `_panel_in_obstacle()` 在循环中被频繁调用
3. 未使用的变量（如 `sin_a`）浪费计算资源

### 潜在Bug
1. 第265-269行注释说"string_counts后面会重新统计"但实际未实现
2. 串组分配逻辑可能导致最后一串永远无法完成

### 代码质量问题
1. 大量使用 `print()` 语句而不是日志系统
2. 存在未使用的变量

## Functional Requirements
- **FR-1**: 修复串组分配逻辑bug
- **FR-2**: 优化性能热点代码
- **FR-3**: 清理未使用的代码

## Non-Functional Requirements
- **NFR-1**: 排布计算性能提升30%
- **NFR-2**: 代码符合PEP8规范

## Constraints
- **Technical**: Python + PySide6 框架

## Acceptance Criteria

### AC-1: 串组分配修复
- **Given**: 排布计算完成
- **When**: 检查串组分配结果
- **Then**: 所有组件都正确分配到串组
- **Verification**: `programmatic`

### AC-2: 性能优化
- **Given**: 执行大规模排布计算
- **When**: 测量计算时间
- **Then**: 计算时间减少30%以上
- **Verification**: `programmatic`

## Open Questions
- [ ] 是否需要添加性能测试
