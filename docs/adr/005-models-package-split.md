# ADR-005: models.py 包拆分

**日期**: 2026-06-27
**状态**: 已实施
**影响范围**: `models/`（新建）, `models.py`（删除）

## 上下文

根级 `models.py` 包含 319 行、15 个 dataclass 和一个复杂 Project 模型。
`models/` 目录已存在但为空——这是一个"命名不一致"的问题。

## 决策

将 `models.py` 拆分为 `models/` 包：

```
models/
├── __init__.py    # 统一导出，from models import X 兼容
├── project.py     # Project 核心模型（序列化/反序列化）
├── device.py      # PVModule, InverterInfo, DeviceData ...
├── tankan.py      # TankanData, SiteData
├── domain.py      # CustomerInfo, CompanyInfo, BankInfo ...
└── payment.py     # PaymentRecord, PayInfo, InterPaymentRecord ...
```

## 理由

- 按领域边界拆分，每个子模块 ~30-95 行，易于导航
- 消除 `models/` 目录存在但为空的命名不一致
- 便于后续按领域独立演进（引入新类型时不需要修改整个 models.py）

## 后果

- `from models import Project` 仍然有效（通过 `__init__.py` 重导出）
- 所有生产代码和测试代码无需修改 import 语句
- 发现并解决了一处循环导入（`gongshang_mixin.py` → `tankan_tab/__init__.py` 的循环依赖，通过删除死代码 `load_sites_from_project` 解决）
