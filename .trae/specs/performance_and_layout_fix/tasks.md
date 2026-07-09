# 光伏设计工具性能优化与排布功能修复 - 实现计划

## [x] Task 1: 修复布局引擎导入问题
- **Priority**: P0
- **Depends On**: None
- **Description**: 
  - 修改 `pv_designer/main_window.py` 中的导入语句，使用正确的 `panel_layout_engine.py` 中的 `LayoutEngine` 类
  - 确保 `LayoutStrategy.MAX_POWER` 正确定义
- **Acceptance Criteria Addressed**: AC-2
- **Test Requirements**:
  - `programmatic` TR-1.1: 运行排布功能测试，验证组件正确排布
  - `programmatic` TR-1.2: 确保 `calculate_layout()` 方法调用成功
- **Notes**: 需要检查 `panel_layout_engine.py` 中是否有 `LayoutStrategy` 枚举

## [x] Task 2: 优化 main.py 启动性能（延迟加载）
- **Priority**: P0
- **Depends On**: None
- **Description**: 
  - 将模块级别的 `import` 语句改为函数内部的延迟导入
  - 主要涉及：openpyxl、pandas、docx2pdf、reportlab、drawing_gen、pv_designer.ai_detector
- **Acceptance Criteria Addressed**: AC-1
- **Test Requirements**:
  - `human-judgment` TR-2.1: 启动时间明显减少
  - `programmatic` TR-2.2: 所有原有功能正常工作
- **Notes**: 需要保持功能不变，只是改变导入时机

## [ ] Task 3: 优化 pv_designer/__init__.py 启动性能
- **Priority**: P1
- **Depends On**: None
- **Description**: 
  - 将可选模块的导入改为延迟加载
  - 主要涉及：ai_detector、visualization_3d、pvlib_engine、data_quality
- **Acceptance Criteria Addressed**: AC-1
- **Test Requirements**:
  - `human-judgment` TR-3.1: 启动时间减少
- **Notes**: 这些模块已经在 try-except 块中，可能需要进一步优化

## [ ] Task 4: 测试验证
- **Priority**: P0
- **Depends On**: Task 1, Task 2
- **Description**: 
  - 测试自动排布功能是否正常工作
  - 测试启动时间是否减少
  - 测试所有原有功能是否正常
- **Acceptance Criteria Addressed**: AC-1, AC-2, AC-3
- **Test Requirements**:
  - `programmatic` TR-4.1: 排布功能测试通过
  - `human-judgment` TR-4.2: 启动时间显著减少
  - `programmatic` TR-4.3: 所有功能回归测试通过
