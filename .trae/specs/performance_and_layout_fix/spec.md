# 光伏设计工具性能优化与排布功能修复 - PRD

## Overview
- **Summary**: 修复软件启动过慢问题和设计工具无法自动排布组件的功能缺陷
- **Purpose**: 提升用户体验，确保核心排布功能正常工作
- **Target Users**: 光伏设计工具的所有用户

## Goals
- [ ] 优化软件启动速度，减少启动时间
- [ ] 修复设计工具自动排布组件功能
- [ ] 确保修复后功能稳定可靠

## Non-Goals (Out of Scope)
- 不修改核心算法逻辑
- 不添加新功能
- 不改变现有UI布局

## Background & Context
1. **启动慢问题**：`main.py` 在模块级别同步导入大量依赖（openpyxl、pandas、docx2pdf、reportlab、AI检测模块等），导致启动时需要加载所有这些库
2. **排布失败问题**：`main_window.py` 导入了错误的 `LayoutEngine` 类，`layout_engine.py` 中的 `LayoutEngine` 没有 `calculate_layout()` 方法

## Functional Requirements
- **FR-1**: 将非关键模块改为延迟加载，减少启动时间
- **FR-2**: 修复 `LayoutEngine` 的导入，确保使用正确的类
- **FR-3**: 确保自动排布功能正常工作

## Non-Functional Requirements
- **NFR-1**: 启动时间减少50%以上
- **NFR-2**: 自动排布功能成功率100%
- **NFR-3**: 不影响现有功能和数据

## Constraints
- **Technical**: Python + PySide6 框架
- **Dependencies**: 保持现有依赖版本不变

## Assumptions
- [ ] 用户使用的是打包后的Windows应用
- [ ] 核心算法逻辑正确

## Acceptance Criteria

### AC-1: 启动性能优化
- **Given**: 软件未运行
- **When**: 用户启动软件
- **Then**: 启动时间显著减少（< 3秒）
- **Verification**: `human-judgment`

### AC-2: 自动排布功能修复
- **Given**: 用户打开设计工具并输入场地参数
- **When**: 点击"自动排布"按钮
- **Then**: 组件正确排布并显示在画布上
- **Verification**: `programmatic`

### AC-3: 兼容性保持
- **Given**: 修复完成后
- **When**: 运行现有功能
- **Then**: 所有原有功能正常工作
- **Verification**: `programmatic`

## Open Questions
- [ ] 是否需要添加启动性能测试指标
