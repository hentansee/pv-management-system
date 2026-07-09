# 光伏设计工具优化 - Implementation Plan

## [x] Task 1: 实现组件拖拽自动对齐
- **Priority**: P0
- **Depends On**: None
- **Description**: 
  - 添加自动对齐逻辑
  - 添加对齐辅助线绘制
  - 对齐距离阈值设置为0.2米
- **Acceptance Criteria Addressed**: AC-1
- **Test Requirements**:
  - `human-judgement` TR-1.1: 拖拽组件时可以与相邻组件自动对齐
  - `human-judgement` TR-1.2: 对齐时有视觉辅助提示
- **Notes**: 实现磁吸效果，组件边缘对齐

## [x] Task 2: 支持组件出檐
- **Priority**: P0
- **Depends On**: None
- **Description**: 
  - 移除场地边界限制
  - 允许组件完全或部分超出场地
- **Acceptance Criteria Addressed**: AC-2
- **Test Requirements**:
  - `human-judgement` TR-2.1: 组件可以放置在场地外
  - `human-judgement` TR-2.2: 出檐部分正常显示
- **Notes**: 可以设置可选的最大出檐限制

## [x] Task 3: 3D可视化联动
- **Priority**: P1
- **Depends On**: Task 1
- **Description**: 
  - 修改3D可视化模块，接受2D排布数据
  - 实现排布变化时自动更新3D视图
- **Acceptance Criteria Addressed**: AC-4
- **Test Requirements**:
  - `human-judgement` TR-4.1: 3D视图与2D排布同步变化

## [x] Task 4: 手动绘制异形屋顶
- **Priority**: P1
- **Depends On**: Task 2
- **Description**: 
  - 添加多边形绘制模式
  - 支持鼠标点击添加顶点
  - 支持顶点编辑
- **Acceptance Criteria Addressed**: AC-3
- **Test Requirements**:
  - `human-judgement` TR-3.1: 可以绘制任意多边形形状的屋顶

## [x] Task 5: 阴影遮挡计算
- **Priority**: P2
- **Depends On**: Task 3
- **Description**: 
  - 实现简单的阴影计算算法
  - 在3D中可视化遮挡效果
- **Acceptance Criteria Addressed**: AC-5
- **Test Requirements**:
  - `human-judgement` TR-5.1: 可以可视化阴影遮挡
