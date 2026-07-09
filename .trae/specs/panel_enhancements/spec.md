# 光伏设计工具增强 - Product Requirement Document

## Overview
- **Summary**: 为光伏设计工具添加组件管理功能、调整磁吸灵敏度、添加键盘微调、完善异形屋顶尺寸功能并同步场地参数
- **Purpose**: 解决用户在实际使用中的具体痛点
- **Target Users**: 光伏系统设计人员和安装工程师

## Goals
- [ ] 添加手动增加组件功能
- [ ] 调整磁吸对齐灵敏度（可配置）
- [ ] 添加方向键微调功能
- [ ] 异形屋顶绘制时显示并计算尺寸
- [ ] 异形屋顶绘制后自动更新场地参数

## Non-Goals (Out of Scope)
- 不改变核心排布算法

## Background & Context
用户反馈的问题：
1. 缺少增加组件功能（虽然有画布但没添加按钮
2. 磁吸对齐过于灵敏，调整阈值需要调整
3. 希望用方向键微调位置
4. 异形屋顶绘制没有尺寸参考
5. 绘制屋顶后场地参数不联动

## Functional Requirements
- **FR-1**: 添加手动增加组件按钮（菜单功能
- **FR-2**: 磁吸阈值可配置或默认可调整
- **FR-3**: 方向键微调选中组件位置
- **FR-4**: 绘制多边形时显示测量尺寸
- **FR-5**: 异形屋顶绘制后更新场地参数
- **FR-6**: 绘制完成后计算并设置场地尺寸

## Non-Functional Requirements
- **NFR-1**: 微调步长0.1米
- **NFR-2**: 默认对齐阈值从0.2改为0.05或可配置

## Acceptance Criteria

### AC-1: 添加组件功能
- **Given**: 画布已打开
- **When**: 用户点击添加组件按钮或按某个按键
- **Then**: 在鼠标位置或当前视图中心添加一个新组件
- **Verification**: `human-judgment`

### AC-2: 调整磁吸灵敏度
- **Given**: 正在拖拽组件
- **When**: 组件靠近其他边缘
- **Then**: 磁吸阈值0.05-0.1米，不要过于灵敏
- **Verification**: `human-judgment`

### AC-3: 方向键微调
- **Given**: 组件被选中
- **When**: 按方向键
- **Then**: 组件向对应方向移动0.1米
- **Verification**: `human-judgment`

### AC-4: 绘制尺寸显示
- **Given**: 正在绘制多边形
- **When**: 鼠标移动
- **Then**: 显示各边长度和总边界尺寸
- **Verification**: `human-judgment`

### AC-5: 场地参数联动
- **Given**: 完成多边形绘制
- **When**: 双击或Enter完成
- **Then**: 参数面板的场地尺寸自动更新为多边形包围盒尺寸
- **Verification**: `human-judgment`
