# 光伏设计工具优化 - Product Requirements Document

## Overview
- **Summary**: 优化光伏设计工具，实现组件拖拽自动对齐、支持出檐、改善异形屋顶绘制，并增强3D可视化联动
- **Purpose**: 解决用户操作不便、功能缺失和3D可视化无用的问题
- **Target Users**: 光伏系统设计人员和安装工程师

## Goals
- [ ] 实现组件拖拽时自动与相邻组件对齐
- [ ] 支持组件超出场地边界（出檐）
- [ ] 提供手动绘制异形屋顶的功能
- [ ] 完善3D可视化与排布的联动
- [ ] 添加阴影遮挡计算功能

## Non-Goals (Out of Scope)
- 不重构核心排布算法
- 不修改底层数据结构
- 不实现复杂的CAD集成

## Background & Context
当前系统存在以下问题：
1. 组件拖拽时无法自动对齐，难以实现整齐排布
2. 组件被强制限制在场地内，无法实现出檐
3. 异形屋顶无法手动绘制，只有长/宽输入
4. 3D可视化与2D排布无联动，功能形同虚设
5. 缺少阳光遮挡计算

## Functional Requirements
- **FR-1**: 组件拖拽时自动与相邻组件对齐（磁吸效果）
- **FR-2**: 支持组件部分或完全出檐（移除场地边界限制）
- **FR-3**: 提供多边形绘制工具用于手动创建异形屋顶
- **FR-4**: 3D可视化实时同步2D排布变化
- **FR-5**: 实现阴影遮挡计算并在3D中可视化

## Non-Functional Requirements
- **NFR-1**: 对齐功能响应延迟 < 100ms
- **NFR-2**: 3D可视化刷新时间 < 500ms
- **NFR-3**: 绘制工具支持精确坐标输入

## Constraints
- **Technical**: Python + PySide6 + PanelLayoutEngine
- **Business**: 保持现有功能不变，仅增强现有功能
- **Dependencies**: 使用现有Canvas和Visualization模块

## Assumptions
- 组件对齐距离阈值为0.2米
- 支持任意多边形绘制
- 3D可视化使用现有的Visualization3D模块

## Acceptance Criteria

### AC-1: 组件拖拽自动对齐
- **Given**: 用户正在拖拽组件
- **When**: 组件靠近其他组件边缘
- **Then**: 组件自动对齐，显示对齐辅助线
- **Verification**: `human-judgment`
- **Notes**: 对齐阈值可调整

### AC-2: 组件出檐支持
- **Given**: 用户拖拽组件
- **When**: 将组件拖到场地边界外
- **Then**: 组件可以放置在场地外，实现出檐效果
- **Verification**: `human-judgment`

### AC-3: 手动绘制异形屋顶
- **Given**: 用户需要创建异形屋顶
- **When**: 使用多边形绘制工具
- **Then**: 可以绘制任意多边形形状的屋顶
- **Verification**: `human-judgment`

### AC-4: 3D可视化联动
- **Given**: 2D排布有变化
- **When**: 打开3D视图
- **Then**: 3D视图自动更新显示当前排布
- **Verification**: `human-judgment`

### AC-5: 阴影遮挡计算
- **Given**: 3D视图中显示了排布
- **When**: 选择某个时间点
- **Then**: 计算并可视化阴影遮挡效果
- **Verification**: `human-judgment`

## Open Questions
- [ ] 对齐距离阈值设置为多少合适？
- [ ] 出檐是否需要设置最大限制？
- [ ] 阴影计算是否需要考虑全年不同时间段？
