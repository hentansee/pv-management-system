# 光伏智云管理系统 · 架构优化方案

> 基于 Matt Pocock 模块 E 架构分析 · 2026-06-26
> 按 P0→P1→P2 优先级，4 阶段渐进执行

---

## 总览

| 维度 | 当前状态 | 优化目标 |
|------|---------|---------|
| 测试覆盖率 | 8% (仅覆盖 db 层部分模块) | **>40%** (services + db 全覆盖) |
| 分层执行度 | UI 层直连 DB，3 处直接 SQL | **零直连**，全部走 Service/DB 层 |
| EventBus | 承担项目列表存储 | **纯事件总线**，状态归 ProjectService |
| 建表职责 | schema.py + inventory_tab 两处 | **统一入口** schema.py |
| config.py 状态 | 4 个模块级可变列表 | 服务类实例管理 |
| FormBuilder 推广 | 已创建但尚未全面使用 | **全面替代**手写表单 |

---

## 执行阶段

### 阶段 1 — 基础设施加固（P0）

> **目标：** 让 InventoryService + ExportService 有测试覆盖，消除建表分散风险。
> **先写测试再动代码** — 没有测试，重构就是盲飞。

#### T1.1: InventoryService 测试（225 行）

**涉及文件：**
- `tests/test_inventory_service.py`（新建）

**测试内容（按 TDD 示踪弹顺序）：**

```
test_add_material_success:
  InventoryService.add_material("CBL-001", "直流线缆", ...) → True
  验证 db 中多了这条

test_add_material_empty_code:
  InventoryService.add_material("", "直流线缆") → False

test_add_material_empty_name:
  InventoryService.add_material("CBL-001", "") → False

test_update_material_negative_stock:
  InventoryService.update_material("CBL-001", stock=-5) → False

test_update_material_valid:
  InventoryService.update_material("CBL-001", stock=100) → True
  验证 db 中 stock=100

test_delete_material_has_stock_no_force:
  先添加有库存的物料
  InventoryService.delete_material("CBL-001", force=False) → (False, "仍有库存...")

test_delete_material_has_stock_force:
  InventoryService.delete_material("CBL-001", force=True) → (True, "删除成功")

test_delete_material_not_exists:
  InventoryService.delete_material("NOT-EXIST") → (False, "物料不存在")

test_stock_in_negative_qty:
  InventoryService.stock_in("CBL-001", -10) → False

test_stock_in_zero_qty:
  InventoryService.stock_in("CBL-001", 0) → False

test_stock_in_success:
  先 add_material + 设置 stock=50
  InventoryService.stock_in("CBL-001", 30) → True
  验证 stock = 80

test_stock_out_insufficient:
  设置 stock=10
  InventoryService.stock_out("CBL-001", 50) → False

test_stock_out_success:
  设置 stock=100
  InventoryService.stock_out("CBL-001", 30) → True
  验证 stock = 70

test_batch_stock_in_all_success:
  ops = [{"code":"A","quantity":10}, {"code":"B","quantity":5}]
  success, errors = InventoryService.batch_stock_in(ops)
  assert success == 2, errors == []

test_batch_stock_in_partial_fail:
  其中一个物料不存在
  success, errors = ... → success < 总数

test_add_project_material_success:
  先设置库存充足
  InventoryService.add_project_material("proj-1", "CBL-001", ...) → True
  验证 project_materials 有记录
  验证库存已扣减

test_add_project_material_insufficient:
  设置库存不足
  → False

test_add_project_material_empty_project_id:
  → False

test_update_project_material_qty_increase:
  先创建领料记录
  update 增加 qty → True

test_update_project_material_qty_decrease:
  减少 qty → True

test_delete_project_material:
  先创建领料记录
  delete → True
  验证库存已归还
```

**依赖的 fixture：** `temp_db`（conftest 已有）
**预估：** 25 个测试，~200 行

---

#### T1.2: ExportService 测试（286 行）

**涉及文件：**
- `tests/test_export_service.py`（新建）

**测试内容：**

```
test_ensure_library_found:
  _ensure_library([("openpyxl", "openpyxl", None)]) → (True, {...})

test_ensure_library_not_found:
  _ensure_library([("nonexistent_module", "nonexistent", None)]) → (False, {})

test_ensure_dirs_creates_parent:
  tmp_path 下的深层路径 → True 且目录存在

test_ensure_dirs_existing:
  已有目录 → True

test_export_full_report:
  使用 sample_project + tmp_path
  export_full_report(sample_project, path) → (True, ...)
  验证 path 存在

test_export_pdf_report:
  (需要 pip install reportlab + 可用环境)
  使用 sample_project + tmp_path
  export_pdf_report(...) → (True, ...)

test_export_profit_report:
  使用 sample_project + tmp_path
  export_profit_report(...) → (True, ...)

test_export_projects_excel:
  使用 sample_projects_list + tmp_path
  export_projects_excel(projects, path) → (True, ...)
  验证文件存在，可读

test_export_statistics_report:
  类似上述

test_export_full_report_failure:
  不可写入路径 → (False, ...)

test_EXPORT_HANDLERS_all_keys:
  验证所有导出类型都在调度器中
  assert set(EXPORT_HANDLERS.keys()) == {...}
```

**依赖的 fixture：** `sample_project`, `sample_projects_list`（已有），`tmp_path`
**注意：** python-docx 可能未安装 → 测试依赖注入 + mock 避免
**预估：** 10 个测试，~150 行

---

#### T1.3: 收拢建表职责到 schema.py

**涉及文件：**
- `db/schema.py`
- `tabs/inventory_tab/__init__.py`

**操作步骤：**

**Step 1 — 检查 schema.py 已有表定义**

schema.py 第 41-53 行已有 `materials` 表，第 81-95 行已有 `stock_transactions` 表。但 inventory_tab 第 258-271 行的建表语句**定义相同**（只是字段位置略有差异）。

**Step 2 — 确认 inventory_tab 的 `_init_db()` 是否可以移除**

对比两处的 CREATE TABLE 语句：

| schema.py (第 41-53 行) | inventory_tab._init_db (第 258-265 行) |
|------------------------|--------------------------------------|
| `materials` 9 字段 | `materials` 9 字段 **完全一致** |
| `stock_transactions` 10 字段 | `stock_transactions` 10 字段 **完全一致** |

结论：**`materials` 和 `stock_transactions` 完全是重复创建，可以移除。**

**Step 3 — 修改代码**

```python
# tabs/inventory_tab/__init__.py
# 删除 _init_db 方法

# 修改 load_data 方法：
def load_data(self):
-   self._init_db()
    self._search_stock()
```

验证：`_init_db()` 在整个 InventoryTab 中仅被 `load_data()` 调用（第 429 行），移除后无影响。

**注意：** 确保 `db/schema.py` 的 `init_tables()` 在应用启动时被调用（在 `pool.py` 或 `_state.py` 的 `init_database` 中已有调用 → 确认）。

**预估：** 删除 ~20 行，改动 ~3 处

---

### 阶段 2 — 分层收拢（P1）

> **目标：** 所有数据库操作收敛到 db 层，UI 不再直接执行 SQL。
> **前置条件：** 阶段 1 的测试必须通过。

#### T2.1: InventoryTab 直接 SQL → db 层

**涉及文件：**
- `tabs/inventory_tab/__init__.py`
- `db/materials.py`

**4 处需要改造：**

**(a) `_get_conn()` / `_release_conn()` 废弃**

InventoryTab 使用旧版 ConnectionPool API 获取连接。全部替换为 db 层提供的函数。

**(b) `_search_stock_local()` 第 304-336 行**

```python
# 当前：直接 SELECT
conn = self._get_conn()
keyword = ...
query = "SELECT code, name, spec, unit, stock, warning, unit_price, category FROM materials"
rows = conn.execute(query, params).fetchall()
self._release_conn(conn)

# 改为：
from db import get_materials
rows = get_materials(keyword=keyword)
# get_materials 已返回 List[Dict]，无需再 dict(r)
```
**注意：** `get_materials()` 返回值是 `List[Dict]`，表格构建代码需要微调（不再需要 `r["name"]`，而是 `r["name"]` 已经兼容）。
**注意：** `get_materials()` 支持 `category` 和 `keyword` 参数，完全覆盖当前需求。

**(c) `_update_status()` 第 344-353 行**

```python
# 当前：直接 SQL
total = conn.execute("SELECT COALESCE(SUM(stock),0) FROM materials").fetchone()[0]
warn_count = conn.execute("SELECT COUNT(*) FROM materials WHERE stock < warning").fetchone()[0]

# 改为：
from db import get_materials_stats
stats = get_materials_stats()
total = stats["total_stock"]
warn_count = stats["warn_count"]
```

**（d) `_clear_all()` 第 410-421 行**

```python
# 当前：直接 DELETE
conn.execute("DELETE FROM materials")
conn.execute("DELETE FROM stock_transactions")

# 改为：在 db/materials.py 新增 clear_all_materials()
```

**新增 db/materials.py 函数：**

```python
def clear_all_materials() -> bool:
    """清空所有物料和库存流水（危险操作）"""
    try:
        with get_connection() as conn:
            conn.execute("DELETE FROM materials")
            conn.execute("DELETE FROM stock_transactions")
            conn.commit()
            return True
    except Exception as e:
        logger.error(f"清空物料失败: {e}")
        return False
```

同时在 `db/__init__.py` 中导出。

**(e) `_on_item_changed()` 第 366-394 行**

当前第 385 行已经使用了 `from db import update_material`，这部分可以保持。

**(f) 库存表格中已移除的 `_get_conn` 调用检查**

确保 `_get_conn()` 不再被任何方法使用后，安全删除或保留为桩。

---

#### T2.2: DeviceTab 直接 SQL → db 层

**涉及文件：**
- `tabs/device_tab.py`

让我先确认 device_tab 使用了哪些直接 SQL 调用。从探索报告看，它使用了 `from db import get_connection`。

##### 具体方案

**搜索所有 `get_connection` 在 device_tab 中的使用，替换为 `db.project_materials` 的相关函数**：
- `get_connection()` → 已被 `db.project_materials` 的查询函数覆盖
- `get_project_materials_detail` 已有
- `search_project_materials` 已有

**预估：** 替换 2-3 处

---

#### T2.3: EventBus 职责收敛

**涉及文件：**
- `event_bus.py`
- `main.py`
- `services/project_service.py`
- `tabs/dashboard_tab.py`
- `tabs/inventory_tab/stock_io_mixin.py`
- `tabs/inventory_tab/project_usage_mixin.py`

**方案：**

**Step 1 — EventBus 移除 `projects_list`**

```python
# event_bus.py — 删除第 56 行
- self.projects_list: list = []

# 新增一个信号
class EventBus(QObject):
    # ...
    projects_updated = Signal(list)  # 替代 projects_list 属性
```

**Step 2 — 所有读取 `bus.projects_list` 的地方改为监听信号或直接调 ProjectService**

| 位置 | 原代码 | 改后 |
|------|-------|------|
| `main.py:406` | `bus.projects_list = self.projects` | `bus.projects_updated.emit(self.projects)` |
| `main.py:509` | `bus.projects_list = self.projects` | 同上（回调中也 emit） |
| `project_service.py:165` | `EventBus.instance().projects_list = self.projects` | `bus.projects_updated.emit(self.projects)` |
| `dashboard_tab.py:57` | `projects = bus.projects_list` | `from services.project_service import ...` 或缓存 |
| `stock_io_mixin.py:116` | `for p in EventBus.instance().projects_list:` | 类似方式 |
| `project_usage_mixin.py:28` | `for p in EventBus.instance().projects_list:` | 类似方式 |

**Step 3 — 考虑过渡方案**

如果大范围改动 Tab 代码太冒险，可以采用**双轨过渡**：
1. EventBus 不再承载状态，改为 `projects_updated` 信号
2. 主窗口监听信号，写入 `main.py` 的属性
3. Tab 通过 `parent().projects` 或新加入的 `ProjectService.instance()` 获取
4. 在所有 Tab 切换前确保 projects 已更新

**更安全的一步方案：**
只改 event_bus.py 和 main.py，不碰 Tab：
- `EventBus.projects_list` 改为 property，实际存储通过 `main` 或 `ProjectService`
- 这样调用方代码不变，但状态不再存储在 EventBus

```python
# event_bus.py
class EventBus:
    @property
    def projects_list(self):
        # 从 ProjectService 获取
        from services.project_service import ProjectService
        svc = getattr(ProjectService, '_instance', None)
        return svc.projects if svc else []
    
    @projects_list.setter
    def projects_list(self, value):
        # 留给旧代码赋值用，实际存到 ProjectService
        from services.project_service import ProjectService
        # ...
```

但这里有个问题：ProjectService 不是单例，它在 main.py 中实例化。不过 main.py 第 33 行 `self._svc = ProjectService()` 就是唯一的实例。

**推荐方案：** 渐进式 property 代理，不突然 break 调用方。

---

### 阶段 3 — 胖文件拆解（P1）

> **目标：** 拆分 main.py 和 inventory_tab 的胖文件
> **前置条件：** 阶段 1 + 2 通过

#### T3.1: main.py 拆解（690 行）

**涉及文件：**
- `main.py`
- `handlers/export_handler.py`（新建）
- `handlers/event_handlers.py`（新建）

**方案：**

**(a) 导出方法提取**

main.py 第 554-665 行是 `_do_export_*` 方法，共约 110 行，可以提取到独立的 `handlers/export_handler.py`：

```python
# handlers/__init__.py — 空

# handlers/export_handler.py
class ExportHandler:
    """主窗口导出方法集"""
    def __init__(self, main_window):
        self._main = main_window
    
    def do_export_full_report(self):
        project = self._main.current_project
        # ... 从 main.py 复制过来
```

在 main.py 中：
```python
# 替换所有 _do_export_* 方法
def _init_handlers(self):
    self._export_handler = ExportHandler(self)
```

**(b) 事件回调提取**

main.py 中有 `_on_*` 事件回调和 `_handle_*` 逻辑。

建议关注的方法：
- `_on_project_selected` (~50 行)
- `_on_data_changed` (~30 行)
- 各种 `_on_sync_*` (sync_device_from_tankan 等)

可以提取到 `handlers/event_handlers.py`：

```python
# handlers/event_handlers.py
class EventHandler:
    def __init__(self, main_window):
        self._main = main_window
```

**注意保持 `self._main` 对主窗口的引用，不能循环引用。**

**预估：** 拆分后 main.py 从 690 行降至 ~500 行

---

#### T3.2: inventory_tab 进一步拆分（438 行）

**当前状态：** 已拆出 stock_io_mixin.py（315行）、history_mixin.py（78行）、project_usage_mixin.py（59行）
**剩余部分：** 439 行，主要是 init_ui（~240 行）+ 查询/编辑/菜单/清空

**方案：**

将 `_search_stock_local()`、`_update_status()`、`_on_item_changed()`、`_on_stock_double_click()` 等表格操作方法提取到 `inventory_tab/table_mixin.py`：

```python
# tabs/inventory_tab/table_mixin.py
class TableMixin:
    """库存表格操作 Mixin"""
    def _search_stock_local(self): ...
    def _update_status(self): ...
    def _on_item_changed(self, item): ...
    def _on_stock_double_click(self, row, col): ...
    def _on_table_context_menu(self, pos): ...
```

**InventoryTab 改为：**
```python
class InventoryTab(StockIOMixin, HistoryMixin, ProjectUsageMixin, TableMixin, BaseTab):
```

**预估：** inventory_tab/__init__.py 从 439 行降至 ~250 行

---

### 阶段 4 — 进一步增强（P2）

> **目标：** 提升代码质量，降低长期维护成本
> **前置条件：** 前面阶段完成，系统稳定

#### T4.1: config.py 模块状态类化

**当前问题：** 4 个模块级可变列表（PV_MODULE_LIST, PV_MODULES, INVERTER_LIST, INVERTERS）

**方案：**

```python
# config.py — 改为
class DeviceConfigManager:
    """设备配置管理器，单例，负责缓存设备列表"""
    _instance = None
    
    def __init__(self):
        self._module_list: list[PVModule] = []
        self._modules: dict = {}
        self._inverter_list: list[InverterInfo] = []
        self._inverters: dict = {}
        self._loaded = False
    
    def ensure_loaded(self):
        # 从 services.device_service 加载
        ...
    
    def clear(self):
        """用于测试清理"""
        self._loaded = False
        self._module_list.clear()
        ...
    
    # property 访问
    @property
    def module_list(self): ...
    @property
    def modules(self): ...
    @property
    def inverter_list(self): ...
    @property
    def inverters(self): ...

DEVICE_CONFIG = DeviceConfigManager()
```

**但这是一个高风险的改动**，因为全局通过 `from config import PV_MODULE_LIST` 这种模式广泛引用。

**低风险方案：** 只加 `clear()` 方法，用于测试。保持原模块级变量 API 不变。

```python
# config.py — 低风险改动
def clear_device_cache():
    """测试用途：清空设备缓存"""
    global _LOADED
    _LOADED = False  # 强制下次重新加载
```

**推荐低风险方案，** 真正重构等未来有全面测试覆盖后进行。

---

#### T4.2: FormBuilder 推广

**涉及文件：**
- `tabs/project_tab.py`（497 行）
- `tabs/payment/engineering_payment.py`（411 行）

**策略：** 渐进式替换，不用一次换完

**示例 — project_tab.py 第 50-150 行的基本信息表单：**

```python
# 当前：手写 QGroupBox + QFormLayout + 12 个 QLineEdit
group = QGroupBox("基本信息")
layout = QFormLayout(group)
layout.addRow("项目名称：", QLineEdit(...))
layout.addRow("客户姓名：", QLineEdit(...))
# ... 12 行重复

# 改为 FormBuilder：
from ui.form_builder import FormBuilder
fields = [
    ("项目名称", "line", "name"),
    ("客户姓名", "line", "user_name"),
    ("客户电话", "line", "user_phone"),
    ("身份证号", "line", "id_number"),
    # ...
]
form = FormBuilder(self)
# 但需要确认 FormBuilder 是否支持双向绑定到 Project 对象
```

**注意：** FormBuilder 的接口需要先审查，确认是否能适配 project_tab 的需求。可能需要先增强 FormBuilder。

**优先在 project_tab 中试点**（一个 section），验证后再推广到 payment 模块。

---

#### T4.3: BaseTab 契约强化

**当前问题：** InventoryTab.set_project() 和 save_data() 是空实现

**两个方案：**

**(A) 让 InventoryTab 遵守契约：**

```python
def set_project(self, project):
    self._project = project  # 虽然不直接使用但不再抛异常
    self._search_stock()

def save_data(self):
    # 库存数据已实时保存，无需额外操作
    EventBus.instance().status_message.emit("库存数据已自动保存", 2000)
```

**(B) 修改 BaseTab 契约，明确哪些方法是可选的：**

```python
# tabs/base_tab.py
class BaseTab(QWidget):
    def set_project(self, project):
        """设置当前项目。如果 Tab 不依赖项目，可以 pass。"""
        pass
    
    def save_data(self):
        """保存当前数据。如果数据已自动保存，可以 pass。"""
        pass
```

推荐方案 **(A)** — 既遵守了契约，又提供了有意义的实现。

---

### 依赖关系图

```
阶段 1 ──────────────────────────────┐
  T1.1 InventoryService 测试        │
  T1.2 ExportService 测试           │  (互不依赖，可并行)
  T1.3 schema 建表收拢 ──────────────┤
                                     │
阶段 2 ──────────────────────────────┤
  T2.1 InventoryTab SQL → db 层     ←── 依赖 T1.1 + T1.3 (有测试兜底)
  T2.2 DeviceTab SQL → db 层        ←── 依赖 T1.3 (建表收拢)
  T2.3 EventBus 职责收敛             │  (相对独立)
                                     │
阶段 3 ──────────────────────────────┤
  T3.1 main.py 拆解（ExportHandler）  │  (相对独立)
  T3.2 inventory_tab 进一步拆分       ←── 依赖 T2.1 (先改分层再拆分)
                                     │
阶段 4 ──────────────────────────────┤
  T4.1 config.py 类化 (低风险方案)     │  (独立)
  T4.2 FormBuilder 推广              │  (独立，需要审查 FormBuilder 接口)
  T4.3 BaseTab 契约强化              │  (独立)
```

### 并行策略

| 并行组 | 包含任务 | 原因 |
|--------|---------|------|
| **组 A** | T1.1, T1.2, T1.3 | 互不依赖，可同时进行 |
| **组 B** | T2.1, T2.2 | 都可依赖阶段 1 结果，可同步推进 |
| **组 C** | T2.3, T3.1, T4.1, T4.2, T4.3 | 相对独立，可并行 |

### 执行建议

1. **先跑组 A** — 这是地基，没有这些不要动其他
2. **组 B 紧随** — 核心架构问题，趁有测试保护尽快解决
3. **组 C 穿插或并行** — 可以穿插在做完组 A 后开始，不需要等组 B 完成

哪个阶段比较合适现在开干？
