# 光伏智云管理系统 — 领域术语表 & 架构记录

> 本文档是 Matt Pocock 工程方法论中的 CONTEXT.md。
> 新开发者 / AI 代理首次接手时，先读此文。

---

## 1. 领域术语表

| 术语 | 定义 | 备注 |
|------|------|------|
| **户用光伏** | 安装在居民住宅屋顶的光伏电站，单户并网 | project.type == "户用光伏" |
| **工商业光伏** | 安装在工商业建筑屋顶/地面的光伏电站，多场地 | project.type == "工商业光伏" |
| **全额上网** | 光伏发电全部送入电网，不自用 | project.mode |
| **自发自用** | 光伏发电优先自用，余电上网 | project.mode |
| **踏勘 (Tankan)** | 现场勘察测量，获取场地参数 | TankanData 模型 |
| **场地 (Site)** | 工商业光伏中每个独立的安装面（屋顶/空地） | SiteData 模型，支持梯形/四边形等形状 |
| **组件 (PVModule)** | 光伏板，将光能转换为电能的半导体器件 | 型号库存储在 pv_specs 表 |
| **逆变器 (Inverter)** | 将直流电 → 交流电的设备 | 型号库存储在 pv_specs 表 |
| **领料** | 从库存中提取物料用于项目施工 | project_materials 表记录 |
| **库存 (Stock)** | 中央物料库，统一管理所有物料 | materials 表 |
| **工程付款** | 按施工进度分多期支付给施工方的款项 | PaymentRecord |
| **居间人付款** | 支付给中间人的介绍费 | InterPaymentRecord |
| **杂项付款** | 差旅费、办公费等零散支出 | misc_expense_types 表 |
| **收益测算 (Profit)** | 估算电站发电收益+回收期 | ProfitService + ProfitResult |

---

## 2. 软件架构（分层图）

```
┌─────────────────────────────────────────────────┐
│               UI 层 (tabs/ + ui/)               │
│  DashboardTab  ProjectTab  TankanTab  ...        │
│  BaseTab (基类) + Mixin 组合模式                 │
│  ui/widgets.py  ui/component_dialog.py           │
├─────────────────────────────────────────────────┤
│            服务层 (services/)                    │
│  ProjectService  InventoryService  ProfitService │
│  ExportService   DeviceSpecLoader                │
│  (有业务逻辑的深模块，纯查询透传已移除)           │
├─────────────────────────────────────────────────┤
│          数据层 (db/)                            │
│  pool.py       — 连接管理 (get_connection)        │
│  materials.py  — 物料库 CRUD                     │
│  projects.py   — 项目 CRUD                       │
│  schema.py     — 表初始化 + 数据迁移              │
│  specs.py      — 设备参数 (pv_specs)             │
├─────────────────────────────────────────────────┤
│          跨切层                                   │
│  EventBus   — 基于 Qt Signal 的事件总线           │
│  CacheMgr   — LRU + TTL 缓存                     │
│  config/    — 纯配置包 (无 import services)       │
│  models/    — 纯数据模型 (Project + dataclass)    │
└─────────────────────────────────────────────────┘
```

### 关键设计原则

1. **Tab 懒加载**: 10 个 Tab 在切换时动态导入、首次访问时实例化，加快启动速度
2. **TabManager**: 封装 Tab 懒加载生命周期，从 main.py 中解耦（见 ADR-003）
3. **Service 深度 vs 深度**: 纯查询透传已从 services 层移除，直接调用 `db.xxx`；services 层只保留有业务逻辑的复合操作
4. **Project 双格式序列化**: `to_dict()` 同时输出扁平字段 + 领域对象，`from_dict()` 兼容两种格式（见 ADR-001）

---

## 3. 关键设计决策 (ADRs)

参见 `docs/adr/` 目录：

- [ADR-001: Project 双格式序列化](/docs/adr/001-project-dual-serialization.md)
- [ADR-002: config 包纯配置化](/docs/adr/002-config-package-purification.md)
- [ADR-003: TabManager 职责拆分](/docs/adr/003-tab-manager-extraction.md)
- [ADR-004: DeviceSpecLoader 替代 config 全局变量](/docs/adr/004-device-spec-loader.md)
- [ADR-005: models.py 包拆分](/docs/adr/005-models-package-split.md)

---

## 4. 排除范围（明确不做的事）

- 不引入 ORM（SQLAlchemy 等），保持 SQLite 直接操作
- 不做真正多连接池（桌面单用户应用不需要）
- 不做 Web 版，专注桌面端
- 不引入 TypeScript/前端框架
