# 光伏智云管理系统

> 专业的光伏项目管理系统，支持户用和工商业光伏项目全生命周期管理

## 项目简介

光伏智云管理系统是一个基于 Python + PySide6 开发的桌面应用程序，旨在帮助光伏行业从业者高效管理光伏项目，从项目立项、踏勘设计到施工验收的全流程管理。

## 功能特性

### 项目管理
- 项目新建、编辑、删除
- 项目分类管理（户用光伏 / 工商业光伏）
- 项目进度跟踪
- 项目数据导入导出

### 踏勘设计
- 场地参数录入（支持矩形/梯形/四边形/自定义面积）
- 组件排布测算（支持多场地工商业模式）
- 光伏板型号选型
- AI 辅助屋顶形状扫描（可选）

### 设备管理
- 光伏组件选型
- 多型号逆变器配置
- 交直流线缆规格选择
- 物料库存管理

### 财务管理
- 工程付款管理（多批次）
- 居间人付款管理
- 杂项付款管理
- 收益测算（全额上网/自发自用）

### 文档管理
- 项目资料分类存储（14个分类）
- 文件拖拽导入/批量导出
- 踏勘照片规范指引

### 导出报表
- Word 报告导出
- PDF 报告导出
- Excel 数据导出
- ZIP 归档导出

## 技术栈

- **语言**: Python 3.10+
- **框架**: PySide6 (Qt6)
- **数据库**: SQLite (单连接 + WAL 模式)
- **文档处理**: python-docx, openpyxl, reportlab
- **AI 能力**: YOLOv8 (可选), SAM (可选)

## 项目结构

```
光伏智云管理系统/
├── launcher.py              # 启动入口
├── main.py                  # 主窗口 + TabManager 委托
├── config/                  # 配置包（纯配置，无业务依赖）
│   ├── __init__.py          # 窗口/面板/缓存/组件配置
│   └── data/                # JSON 型号库
├── models/                  # 数据模型包
│   ├── __init__.py          # 统一导出
│   ├── project.py           # Project 核心模型
│   ├── device.py            # 设备参数 (PVModule/InverterInfo/DeviceData)
│   ├── tankan.py            # 踏勘数据 (TankanData/SiteData)
│   ├── domain.py            # 领域边界 (CustomerInfo/CompanyInfo/BankInfo)
│   └── payment.py           # 付款模型 (PaymentRecord/PayInfo)
├── db/                      # 数据访问层
│   ├── pool.py              # 连接管理（单连接 + 上下文管理器）
│   ├── schema.py            # 表结构 + 数据迁移
│   ├── projects.py          # 项目 CRUD
│   ├── materials.py         # 物料库 CRUD + 库存原子操作
│   ├── project_materials.py # 项目领料管理
│   ├── expense_types.py     # 杂项费用类型
│   ├── specs.py             # 设备参数 (pv_specs)
│   └── compat.py            # 废弃的 ConnectionPool 兼容层
├── services/                # 业务服务层（深模块，有业务逻辑）
│   ├── project_service.py   # 项目 CRUD + 备份恢复
│   ├── device_service.py    # DeviceSpecLoader 单例
│   ├── inventory_service.py # 库存业务校验 + 复合操作
│   ├── profit_service.py    # 收益测算业务逻辑
│   ├── export_service.py    # 导出功能（Word/PDF/Excel/ZIP）
│   └── exceptions.py        # 分层异常体系
├── tabs/                    # 功能 Tab
│   ├── base_tab.py          # Tab 基类 + ITab 接口
│   ├── tab_manager.py       # Tab 懒加载管理器
│   ├── dashboard_tab.py     # 数据看板
│   ├── project_tab.py       # 项目信息
│   ├── tankan_tab/          # 踏勘信息（户用+工商业模式）
│   ├── device_tab.py        # 物料清单
│   ├── profit_tab.py        # 收益测算
│   ├── payment/             # 付款管理（工程/居间人/杂项）
│   ├── file_tab.py          # 文件管理
│   ├── report_tab.py        # 导出报告
│   ├── inventory_tab/       # 总库存管理
│   └── cost_tab.py          # 成本总览
├── handlers/                # 导出事件处理器
│   └── export_handler.py    # 模板方法模式
├── storage/                 # 文件存储安全层
├── ui/                      # 公共 UI 组件
├── styles/                  # QSS 样式表
└── docs/                    # 文档 + ADR 架构决策记录
```

## 架构分层

```
UI (tabs/) → Services (services/) → DB (db/)
                              ↗
EventBus / CacheManager ───────
```

- **UI 层**: 只负责界面渲染和用户交互，不直接操作数据库
- **服务层**: 封装所有业务逻辑，是"深模块"（小接口 + 大实现）
- **数据层**: 纯数据访问，不包含业务逻辑
- **跨切层**: EventBus（事件总线）、CacheManager（缓存）供所有层使用

详见 [CONTEXT.md](/CONTEXT.md) 和 [docs/adr/](/docs/adr/)。

## 快速开始

### 环境要求

```bash
pip install -r requirements.txt
```

### 运行程序

```bash
python launcher.py
```

### 开发

```bash
# 安装开发依赖
pip install -e ".[dev]"

# 运行测试
pytest -x --no-cov

# 代码检查（使用 ruff）
pip install ruff
ruff check .
```

## 开发指南

- [CODING_STANDARDS.md](CODING_STANDARDS.md) — 代码规范
- [CONTEXT.md](/CONTEXT.md) — 领域术语 & 架构
- [docs/adr/](/docs/adr/) — 架构决策记录

## 许可证

MIT © 澄观新能源
