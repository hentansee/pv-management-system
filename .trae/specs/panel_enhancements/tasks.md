# 光伏设计工具增强 - Implementation Plan

## [x] Task 1: 调整磁吸灵敏度
- **Priority**: P0
- **Depends On**: None
- **Description**: 
  - 将默认磁吸阈值从0.2改为0.05或0.1米
- **Acceptance Criteria Addressed**: AC-2
- **Test Requirements**:
  - `human-judgement`: 组件拖动时不要过于灵敏

## [x] Task 2: 增加组件功能
- **Priority**: P0
- **Depends On**: None
- **Description**: 
  - 在画布中添加点击添加组件功能
  - 在菜单中添加「+ 添加组件」选项
- **Acceptance Criteria Addressed**: AC-1
- **Test Requirements**:
  - `human-judgement`: 能通过菜单或点击添加新组件

## [x] Task 3: 方向键微调
- **Priority**: P0
- **Depends On**: None
- **Description**: 
  - 选中组件后用方向键微调位置
  - 步长0.1米
- **Acceptance Criteria Addressed**: AC-3
- **Test Requirements**:
  - `human-judgement`: 选中后按方向键移动组件

## [x] Task 4: 绘制尺寸显示
- **Priority**: P1
- **Depends On**: None
- **Description**: 
  - 绘制多边形时显示各边长度
  - 显示包围盒尺寸
- **Acceptance Criteria Addressed**: AC-4
- **Test Requirements**:
  - `human-judgement`: 绘制时能看到尺寸

## [x] Task 5: 场地参数联动
- **Priority**: P1
- **Depends On**: Task4
- **Description**: 
  - 绘制完成后计算包围盒尺寸
  - 自动更新参数面板的场地长和宽
- **Acceptance Criteria Addressed**: AC-5
- **Test Requirements**:
  - `human-judgement`: 绘制后参数面板自动更新
