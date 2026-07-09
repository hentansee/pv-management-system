# 光伏智云管理系统 — 代码分析报告

> 分析日期：2026-06-26 | 评估基于全栈架构最佳实践（Full-Stack Dev 原则）

---

## 一、架构总览

```
┌─────────────────────────────────────────────────────┐
│                 表现层 (tabs/ + ui/)                 │
│  PVAllInOne(QMainWindow) → 10个 Tab(懒加载+BaseTab) │
│         跨模块通信: EventBus(Qt Signal单例)          │
├─────────────────────────────────────────────────────┤
│              业务逻辑层 (services/)                  │
│  ProjectService  ProfitService  InventoryService     │
│  ExportService  DeviceService                        │
│  纯逻辑无UI依赖，通过 db 层访问数据                   │
├─────────────────────────────────────────────────────┤
│              数据访问层 (db/)                        │
│  pool.py (单连接+WAL) + 子模块(项目/物料/领料/规格)   │
│  SQLite (pv_data.db)                                 │
├─────────────────────────────────────────────────────┤
│              领域模型 (models.py)                    │
│  Project(dataclass) → TankanData/SiteData/...        │
│  同时支持扁平化字段(旧格式)和领域对象(新格式)          │
└─────────────────────────────────────────────────────┘
```

---

## 二、符合最佳实践（✅ 做对的）

### ✅ 2.1 分层架构清晰

严格按照 **Controller(Tab) → Service → DB** 三层分离：

| 层 | 职责 | 正确性 |
|---|------|--------|
| Tab | 构建UI、绑定信号、处理用户交互 | ✅ 不包含业务逻辑 |
| Service | 业务规则、校验、事务编排 | ✅ 不导入 PySide6 Widget |
| DB | 数据查询、写入、迁移 | ✅ 纯SQL/纯函数 |

**证据**：`InventoryService` 中 `stock_in()` / `stock_out()` 等操作不依赖任何UI类型，纯 Python + db 层函数调用。

### ✅ 2.2 领域模型类型化

- `Project` 使用 `dataclass`，组合 `CustomerInfo` / `CompanyInfo` / `BankInfo` / `TankanData` / `DeviceData` / `ProjectProgress` 等子模型
- `SiteData` / `PVModule` / `InverterInfo` 都是 type-rich 的 dataclass
- `__post_init__` 自动将旧 JSON dict 转换为新领域对象（向后兼容）

### ✅ 2.3 事件总线解耦

`EventBus` 单例 + PySide6 Signal：
```python
bus.save_data_requested.connect(self.save_data)  # 替代 parent() 回调
```
定义了 8 个独立信号覆盖：数据持久化、跨Tab协调、缓存、导出、状态栏。

### ✅ 2.4 异常层次体系

`services/exceptions.py` 定义了 10 个异常类的层次结构：
```
PVSystemError
├── ProjectError → BackupError
├── TankanError
├── DeviceError
├── ProfitError
├── InventoryError
├── DatabaseError
├── ExportError
├── ValidationError
└── FileError
```

### ✅ 2.5 配置集中化

- `config.py` 集中管理：窗口尺寸、面板配置、缓存配置、组件配置、验证规则
- `logging_config.py` 统一日志配置 + `@log_exception` 装饰器

### ✅ 2.6 测试覆盖良好

- 22 个测试文件，覆盖 db 层、service 层、模型层、utils 层
- `conftest.py` 提供共享 fixture：`temp_db`、`sample_project`、`qapp`、`no_message_box`
- 支持自定义 marker：`--runslow` 控制慢测试

### ✅ 2.7 单连接管理合理

`db/pool.py` 使用单连接 + WAL 模式，对桌面单用户应用是最优选择：
```python
@contextmanager
def get_connection():
    yield conn  # 自动 commit/rollback
```

### ✅ 2.8 字典——以事务为中心的原子操作

`db/materials.py` 的 `reduce_inventory_stock` / `add_inventory_stock` 在同一事务中完成：
- 扣库存 + 写流水（stock_transactions）
- 自动记录变动前后的库存快照

---

## 三、存在问题（⚠️ 需改进）

### ⚠️ 3.1 库存 Tab 两层连接管理并存

**问题**：`tabs/inventory_tab/` 使用旧版 `_get_conn()` / `_release_conn()` 模式，而非新版 `get_connection()` 上下文管理器。

```python
# ❌ 旧模式（InventoryTab）
conn = self._get_conn()     # → get_pool().acquire()
try:
    rows = conn.execute(...)
finally:
    self._release_conn(conn)  # → get_pool().release(conn)

# ✅ 新模式（db/pool.py）
with get_connection() as conn:
    rows = conn.execute(...)  # 自动 commit/rollback
```

**影响**：
- 缺少统一的连接初始化（WAL、foreign_keys 可能未设置）
- 缺少自动的异常回滚机制
- 连接管理代码冗余（每处都要 try/finally）

**建议**：将 InventoryTab 中的 `_get_conn()` / `_release_conn()` 改为使用 `get_connection()` 上下文管理器。

### ⚠️ 3.2 Schema 定义重复

**问题**：`materials` 和 `stock_transactions` 表的 DDL 同时存在于：
- `db/schema.py`（标准位置）
- `tabs/inventory_tab/__init__.py` 的 `_init_db()` 方法

```python
# 在 UI 层重复创建表
def _init_db(self):
    cur.execute('''CREATE TABLE IF NOT EXISTS materials (... )''')
    cur.execute('''CREATE TABLE IF NOT EXISTS stock_transactions (... )''')
```

**影响**：如果修改 `db/schema.py` 的表结构，容易漏掉 UI 层的重复定义，导致不一致。

**建议**：
- 移除 `_init_db()`
- 修改 `db/schema.py` 确保 `init_tables()` 覆盖所有表
- InventoryTab 直接依赖 `init_tables()` 即可

### ⚠️ 3.3 日志非结构化

**问题**：使用文本格式日志（`logging_config.py`）而非结构化 JSON 日志：
```python
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
# ❌ 不可 parse，无法被日志分析工具（ELK/Grafana）消费
```

**建议**：改为结构化 JSON 格式，便于后续运维分析：
```python
LOG_FORMAT = '{"time":"%(asctime)s","name":"%(name)s","level":"%(levelname)s","msg":"%(message)s"}'
```

### ⚠️ 3.4 库存 Tab 右键菜单未实现

**问题**：`tabs/inventory_tab/__init__.py:362-364`：
```python
def _on_table_context_menu(self, pos):
    """库存表格上下文菜单（待实现）"""
    EventBus.instance().status_message.emit("表格右键菜单功能待实现", 2000)
```

只是一个桩代码，右键无实际功能。

### ⚠️ 3.5 部分 DB 模块仍然使用旧版 `_state.py` 兼容层

`db/_state.py` 是纯兼容层，但在多处（如 `conftest.py`、`project_service.py`）仍在引用：
```python
from db import _state
_state.DB_PATH = db_path
_state._pool = None
```

**影响**：增加心智负担——新人需要理解两套 API。

**建议**：逐步移除 `_state.py` 引用，统一使用 `db/pool.py` 的 API。

### ⚠️ 3.6 InventoryTab 缺少 `set_project` 实现

```python
def set_project(self, project):
    pass  # ❌ 空实现
```

InventoryTab 是全局库存管理，不依赖当前项目，这本身合理；但 `load_data()` 和 `clear()` 实现也可能引起混淆：
- `load_data()` 调用 `_init_db()` + `_search_stock()`
- `clear()` 只清空表格行

语义上应当保持一致并添加注释说明。

### ⚠️ 3.7 缺少 Type Hints 完整性

部分模块缺少类型注解：
- `db/_state.py` 未标注类型
- `utils/__init__.py` 部分函数缺少类型签名
- `tabs/inventory_tab/stock_io_mixin.py` 缺少方法签名类型

### ⚠️ 3.8 硬编码路径分散

多处使用硬编码的字符串路径：
```python
# ❌ 在多个文件中重复
"pv_data.db"
"inventory.db"
"豆包.ico"
```

建议统一抽取到 `config.py` 或更集中的位置。

### ⚠️ 3.9 CacheManager 与 EventBus 双单例模式

两个模块都实现了单例模式，但手法不同：
- `EventBus`：`__new__` 方式
- `CacheManager`：`__new__` + `_init()` 双初始化（防止 `__init__` 重复执行）

`CacheManager` 的 `__new__` 每次都重置 `_init()`，而 `_init()` 内部判断 `_instance` 存在就不执行——但判断写入了 `cls._instance is None`，而 `__new__` 已经赋值了 `_instance`，所以第二次 `__new__` 会重置吗？不对，`__new__` 的 `is None` 检查只执行创建，后续获取已有实例不会执行 `_init`。让我确认一下：

```python
def __new__(cls):
    if cls._instance is None:
        cls._instance = super().__new__(cls)
        cls._instance._init()  # 只在首次调用时执行
    return cls._instance
```

对，这个模式是正确的。只是需要一个 `_initialized` flag 来防止 `__init__` 重复执行，因为即使返回同一个实例，Python 在 `cls()` 后还会调用 `__init__`。

### ⚠️ 3.10 InventoryTab 中 `_on_menu_changed` 的信号阻塞模式

```python
self.inv_menu.blockSignals(True)
self.inv_menu.setCurrentRow(0)
self.inv_menu.blockSignals(False)
```

这种模式在多个地方使用，虽然有效但是比较脆弱。已有工作记忆记录了这种修复方式。

---

## 四、改进建议优先级

| 优先级 | 项目 | 影响范围 | 工作量 |
|--------|------|---------|--------|
| 🔴 P0 | InventoryTab 连接管理统一 | 库存模块 | 中（2-3天） |
| 🔴 P0 | Schema 定义去重 | 数据一致性 | 小（半天） |
| 🟡 P1 | 日志改为结构化 JSON | 运维可观测性 | 小 |
| 🟡 P1 | 右键菜单实现 | 用户体验 | 小 |
| 🟡 P1 | 移除 `_state.py` 引用 | 代码清洁 | 中 |
| 🟢 P2 | Type Hints 补全 | 代码质量 | 大 |
| 🟢 P2 | 硬编码路径抽取 | 维护性 | 小 |

---

## 五、整体评分

| 维度 | 评分 | 说明 |
|------|------|------|
| 架构清晰度 | ⭐⭐⭐⭐☆ | 三层分离明确，跨模块通信优雅 |
| 代码可维护性 | ⭐⭐⭐⭐☆ | 整洁但存在少量遗留模式 |
| 测试覆盖 | ⭐⭐⭐⭐☆ | 22个测试文件，2个自定义marker |
| 异常处理 | ⭐⭐⭐⭐⭐ | 完整的10类异常层次体系 |
| 领域建模 | ⭐⭐⭐⭐⭐ | dataclass + 向后兼容设计优秀 |
| UI/业务分离 | ⭐⭐⭐⭐☆ | Service层纯逻辑，但InventoryTab有遗留连接模式 |
| 配置管理 | ⭐⭐⭐⭐☆ | config.py集中，但路径有硬编码 |
| 日志系统 | ⭐⭐⭐☆☆ | 功能完整但有格式改进空间 |

**综合评分：⭐⭐⭐⭐（4/5）——架构优良，少数局部待优化**
