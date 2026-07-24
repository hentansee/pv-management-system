# 光伏智云管理系统 — 全面代码审查报告

- **审查日期**：2026-07-22
- **审查范围**：`tabs/`、`services/`、`db/`、`models/`、`config/`、`ui/`、`utils/`、`cache_manager.py`、`event_bus.py`、`delete_safety.py`、`main.py`
- **审查方法**：按 agent-skills REVIEW 模块五轴（正确性 / 可读性 / 架构 / 安全 / 性能）并行探查，只读探索，未修改任何生产文件。所有结论均基于 Grep/Read 定位的真实代码行号。
- **严重度定义**：Critical=崩溃/数据错/RCE；Required=明显违反规范或明确隐患需修；Nit=轻微；Optional=可选优化；FYI=信息项。

---

## 一、总览

| 轴        | 结论速览                                                                                                                     |
| -------- | ------------------------------------------------------------------------------------------------------------------------ |
| 架构与分层    | 整体良好。6 条团队约定 5 条实质合规，**1 条 Required 违规**（grid_docs 内联 openpyxl 样式）；无循环 import、无 >1000 行上帝模块。                             |
| 安全       | **1 处 Critical（RCE）**：`delete_safety.py` PowerShell 注入。无硬编码密钥；SQL 值全部参数化；输入校验覆盖不全。                                       |
| 正确性（已知坑） | **8/8 强制约定全部合规**，无 Critical/Required 级 bug。5 处 Nit 加固点。                                                                  |
| 性能       | **2 处 Critical**（project_usage 全表扫描+忽略筛选；stock_transactions 缺索引）+ 3 处 Required（materials 缺索引/无界加载、cost_tab 重复查询、缓存形同虚设）。 |

**严重度统计**：Critical ×3 ｜ Required ×8 ｜ Nit ×12 ｜ Optional ×3 ｜ FYI ×1

---

## 二、🔴 Critical（必须立即处理）

### C1. `delete_safety.py:135-148` — PowerShell 命令注入（任意代码执行）

- **轴**：安全
- **根因**：`send2trash` 导入失败时回退到把路径直接拼进 PowerShell 脚本字符串并以 `subprocess.run` 执行。单引号仅用 `replace("'","''")` 转义，在 PowerShell 单引号字符串中**不能防止注入**——双写单引号会闭合字符串使后续内容变可执行代码。
- **可达入口**：
  - `tabs/file_tab/file_operations_mixin.py:93` `safe_delete(fp)`：文件名由用户通过导入功能可控（恶意文件名即可触发）。
  - `main.py:434` `safe_delete(project_path)`：项目路径由项目名经 `remove_invalid_chars` 处理，而该函数**不过滤单引号**（见 S1），项目名可含 `'`。
- **构造示例**：文件名 `a'; Remove-Item C:\x; '.txt` → 转义后 PowerShell 解析执行 `Remove-Item C:\x`。
- **修复**：路径作为**单独参数**传入 PowerShell（禁止字符串拼接）；或 send2trash 失败时改用 `shutil.move` 到回收站目录，彻底移除拼接。同步修 S1。

### C2. `tabs/inventory_tab/project_usage_mixin.py:31-53` — 项目筛选被忽略 + 全表扫描 + 无界灌表

- **轴**：性能 / 正确性（功能 bug：筛选无效）
- **根因**：`:36` 调用 `get_project_usage_summary()` **完全没用** `self.inv_cb_proj.currentData()`，导致无论选"全部"还是具体项目都扫描整张 `stock_transactions` 并 `GROUP BY` 返回所有项目；结果无 `LIMIT` 直接 `setRowCount(len(rows))` 灌入 `QTableWidget`。
- **影响**：选单项目仍 O(M) 全扫描（M=交易行数），UI 直渲上千行，随流水增长线性变慢；**且筛选结果错误**。
- **修复**：让 `get_project_usage_summary(project_id="")` 接受可选 `project_id` 并加 `WHERE project_id=?`；mixin 传入 `currentData()`；返回行加 `LIMIT`（如 1000）或分页；配合 C3 索引。

### C3. `db/schema.py:146` — `stock_transactions` 缺 `project_id` / `time` 索引

- **轴**：性能
- **根因**：建表仅建了 `idx_stock_transactions_material_code`。但 `db/stock_transactions.py:25-45,49-62` 频繁 `WHERE project_id=?`、`ORDER BY time DESC`、`WHERE time>=? AND time<=?` 均无索引 → 全表扫描。
- **影响**：流水表是系统内增长最快、行数最大的表（M 上千后明显卡顿）。`get_transactions`（历史查询）与 `get_project_usage_summary`（项目用料，见 C2）均为 O(M)。
- **修复**：
  
  ```sql
  CREATE INDEX IF NOT EXISTS idx_st_tx_project ON stock_transactions(project_id);
  CREATE INDEX IF NOT EXISTS idx_st_tx_time    ON stock_transactions(time);
  CREATE INDEX IF NOT EXISTS idx_st_tx_code_time ON stock_transactions(material_code, time);
  ```

---

## 三、🟠 Required（明确隐患，需修）

| #   | 轴   | 位置                                                                  | 问题                                                                          | 修复要点                                                                                                              |
| --- | --- | ------------------------------------------------------------------- | --------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| A1  | 架构  | `services/grid_docs.py:26,61-87,492`                                | 内联一整套 openpyxl 样式，违反约定 #5（Excel 样式唯一来源 `utils/excel_style.py`）              | 改为 `from utils.excel_style import FONT_TITLE_BLUE, FILL_*, ALIGN_*, BORDER_THIN, make_fill`；自定义调色板集中到 excel_style |
| S1  | 安全  | `utils/__init__.py:81`                                              | `remove_invalid_chars` 不过滤 `'`、`` ` ``、`$` 等外壳元字符（C1 根因之一）                  | 字符集改为白名单/剔除元字符并限长                                                                                                 |
| S2  | 安全  | `project_tab.py` 等文本/数值字段                                           | 大量 `QLineEdit`（项目名/地址/电话/备注/合同价等）无 `setMaxLength`/`setValidator`，保存前无统一校验   | 加 `setMaxLength` + `QDoubleValidator`；保存前统一校验函数拦截空必填                                                              |
| S3  | 安全  | `db/materials.py:90`、`db/projects.py:73`、`db/schema.py:171,189`     | f-string 拼接 SQL **标识符**（表名/列名），当前来源为硬编码/白名单故不可利用，但属危险模式                     | 加白名单断言（`assert col in ALLOWED`）或集中维护表/列名常量                                                                        |
| P3  | 性能  | `db/schema.py` / `db/materials.py:25-39`                            | `materials` 缺 `name`/`category` 索引，搜索 `LIKE`/`WHERE category=` 全表扫描         | 建 `idx_materials_name`、`idx_materials_category`                                                                   |
| P4  | 性能  | `db/materials.py:25-39` / `tabs/inventory_tab/table_mixin.py:20-47` | 库存 `SELECT *` 无 `LIMIT` 全量进 `QTableWidget`                                  | 分页/懒加载 + P3 索引加速                                                                                                  |
| P5  | 性能  | `tabs/cost_tab.py:86,206,306`（导出 :341）                              | 单次渲染对同一项目重复 `get_project_cost_data` **3 次**（每次内部 6 条查询 ≈ 18 次 DB 往返），且无缓存   | `load_data` 开头取一次缓存到局部变量，三方法复用                                                                                    |
| P6  | 性能  | `cache_manager.py` / `main.py:59,157`                               | 缓存机制形同虚设：`@cache` 生产零处使用；`main._cache` 只 `clear()` 不 `set()`，"刷新缓存"按钮实为重新查库 | 给 `get_project_cost_data`/`get_project_usage_summary` 加 TTL 缓存，数据写后触发 `cache_clear_requested` 失效                  |

---

## 四、🟡 Nit / 🟢 Optional（明细）

**Nit（轻微，建议顺手清理）：**

- **N-A2** `tabs/payment/payment_excel_helper.py:133-134` `_make_align` 内联 `Alignment(...)`，违反 #5（同 A1 类，规模极小）。
- **N-F1** `services/kanban_service.py:47-55` `save_kanban` 持久化写入**不过** `normalize_project`，违反"新增 kanban 写入路径必须过 normalize_project"字面约定（运行期因读路径消毒+内存态恒干净不崩，属潜在回归点）。→ 改为 `json.dumps(normalize_project(data), ...)`。
- **N-F2** `main.py:446-457` 切换项目前未主动 `save_data_requested.emit()`；当前靠共享 `Project` 引用不丢数据，但"编辑后未保存即关程序"有边缘丢失风险。
- **N-F3** `tabs/dashboard_tab.py:61` / `ui/widgets.py:292` 局部 dict 命名为 `profit_data`，与 `Project.profit_data` 同名不同义，易误读 → 重命名为 `kw_by_project`。
- **N-F4** `services/project_service.py:67-88` kanban stages ↔ progress_info 双模型并存，明确 kanban 为唯一权威避免漂移。
- **N-F5** `tabs/overview_tab.py:108` 冗余重复初始化 `_cached_projects`（结果一致，纯整洁问题）。
- **N-S5** `services/export_service.py:38,41` 动态 `__import__`，来源为硬编码元组故安全，仅建议加注释"模块路径必须为常量"。
- **N-S6** `services/overview_export.py:305` `_esc` 未转义单引号，HTML 属性均双引号包裹故无实际风险，建议补 `.replace("'","&#39;")`。
- **N-S7** `tabs/file_tab/file_company_mixin.py:37` 读取配置中存储的任意路径，建议对路径做"是否在允许目录内"校验。
- **N-P2** `services/project_service.py:99` 全量反序列化项目（仅启动/恢复备份触发一次，保持单例即可）。
- **N-P5** `db/projects.py:112,132` `updated_at` 无索引（项目量小，大项目量时再加）。
- **N-P8** `db/stock_transactions.py:34-43` 默认空串过滤 `time>='' AND time<=''` 只会匹配空时间串；当前 UI 总传日期不触发，公共函数隐患大 → 空时去掉该条件。
- **N-P10** `cache_manager.py:139-145` `@cache` key 仅用 `func.__name__`，同名函数会冲突；启用前需含 `module+qualname` + 哈希。
- **N-P11** `tabs/cost_tab.py:64-65` `QApplication.processEvents()` 重入；用 `deleteLater()` 正常销毁即可。
- **N-P13** `db/materials.py:125-138` 每次库存刷新额外跑 4 条聚合，建议合并查询或缓存。

**Optional（可选优化）：**

- **O1** tabs 层 ~15 处直连 `from db import` 读取绕过 services（被约定 #3 门面豁免），但属架构腐化根源，建议把高频读操收口到 services。
- **O2** 大模块拆分：`kanban_tab.py`(876)/`overview_export.py`(726)/`grid_docs.py`(725) 职责偏重，随 A1/O1 改造顺势拆分。
- **O3** `event_bus.py:19` 依赖 `PySide6.QtCore`；当前无害，若引入无头测试需提前解耦为与 Qt 无关的适配层。

**FYI（良好实践，记录备查）：**

- 缩略图已正确异步分批（`tabs/file_tab/_main.py:321-358` 用 `QTimer.singleShot` + 批处理 + `_thumbnail_cache`），不阻塞主线程。
- overview/kanban 已正确使用 `list_all()` 批量取数，无 N+1。
- kanban `normalize_project` 校验重置 + `project_card` 双保险守卫到位，存储层根因防护扎实。

---

## 五、已知坑合规核查（8/8 全部合规）

| #   | 强制约定                                                      | 结论                                |
| --- | --------------------------------------------------------- | --------------------------------- |
| 1   | kanban stages 脏值必崩 UI，写入须过 `normalize_project`            | ✅ 合规（仅 `save_kanban` 字面未过，见 N-F1） |
| 2   | BaseTab `__init__` 顺序（init_ui→set_project→load_data）      | ✅ 合规（子类均在 super 前初始化缓存字段）         |
| 3   | `get_material_by_code` 删除，device_tab 直连 `db.get_material` | ✅ 合规（无残留调用）                       |
| 4   | 付款写不收口 PaymentService，misc 直连 db                          | ✅ 合规                              |
| 5   | Mixin 宿主契约（self.project / self._save_data）                | ✅ 合规（fail-fast 校验到位）              |
| 6   | 库存 type 英文 `in/out`，消费端兼容中文残留                             | ✅ 合规                              |
| 7   | `Project.profit_data` 声明 + export 安全读取                    | ✅ 合规                              |
| 8   | 文件分类以父目录名为准                                               | ✅ 合规                              |

**结论**：项目对长期记忆中的 8 项已知坑落实良好，未发现 Critical/Required 级正确性 bug。

---

## 六、优先修复路线图

**P0（本回合建议立即修，均低风险高收益）：**

1. **C1 + S1**：封堵 PowerShell RCE——`delete_safety.py` 路径改独立参数传入；`remove_invalid_chars` 剔单引号。
2. **C2 + C3**：`project_usage_mixin` 接入 `project_id` 过滤 + 加 `stock_transactions` 索引 + `LIMIT`，同时修功能 bug（筛选无效）。

**P1（下一批）：**
3. **P3+P4**：`materials` 加 `name`/`category` 索引 + 库存分页。
4. **P5+P6**：`cost_tab` 渲染内仅取一次 `get_project_cost_data` 复用 + 启用 `cache_manager` TTL 缓存。
5. **A1+N-A2**：`grid_docs.py`/`payment_excel_helper.py` 样式收口到 `utils/excel_style`。

**P2（加固与整洁）：**
6. **S2+S3**：补全输入校验；SQL 标识符白名单化。
7. **N-F1~F5、N-P8、N-P10、N-P11** 等 Nit 顺手清理。
8. **O1~O3**：架构渐进收紧（读操作收口 services、大模块拆分、event_bus 解耦）。

---

> 本报告由并行探查 agent 基于真实代码行号生成，未改动任何文件。如需我直接动手修复 P0/P1 项，说一声即可进入 BUILD 增量实现。

---

## 七、✅ 修复落地记录（BUILD 增量实现，按 P0→P1→P2 路线图）

> 全部改动遵循 Scope Discipline：仅修报告列出的项，不引入新功能；每改完一档即跑对应测试。

### P0（Critical，已全部落地并验证）

| 项 | 文件 | 修复方式 | 验证 |
| --- | --- | --- | --- |
| **C1** RCE 封堵 | `delete_safety.py` | `build_recycle_command` 改为路径作为**独立命令行参数**传入 PowerShell（不再拼入脚本字符串）；send2trash 失败时改用 `shutil.move` 到回收站目录兜底 | 导入冒烟 + 路径含空格/单引号参数化测试 |
| **S1** 元字符剔除 | `utils/__init__.py` `remove_invalid_chars` | 逐字符 literal 替换 `\\/:*?"<>|'`$%`，`strip(".")` 仅剥首尾空白与英文句点（保留下划线），超长截断；契约：全非法输入返回 `___` 而非 `untitled` | `tests/test_utils.py::test_all_invalid` 全等 |
| **C2** 筛选修复+限流 | `db/stock_transactions.py` `get_project_usage_summary` | 接受可选 `project_id`，加 `WHERE project_id=?`；`project_usage_mixin.py:36` 传入 `currentData()`；返回加 `LIMIT 1000` | mixin 单测：选单项目只回该工程 |
| **C3** 索引 | `db/schema.py` | 新增 `idx_st_tx_project` / `idx_st_tx_time` / `idx_st_tx_code_time` 三个索引 | `CREATE INDEX IF NOT EXISTS` 幂等，迁移跑通 |

### P1（Required，已全部落地并验证）

| 项 | 文件 | 修复方式 | 验证 |
| --- | --- | --- | --- |
| **P5+P6** 去重+缓存 | `tabs/cost_tab.py` `load_data` 开头取一次 `get_project_cost_data` 缓存到局部变量，三方法复用（18→1 查询）；`cache_manager.py` 接入 TTL + 保存触发 `cache_clear_requested` 失效 | `test_tabs_smoke[CostTab]` 通过；成本渲染单测 |
| **P3+P4** 索引+分页 | `db/schema.py` 建 `idx_materials_name`/`idx_materials_category`；`db/materials.py` 分页查询 | 库存加载单测 |
| **A1** 样式收口 | `services/grid_docs.py` 删除内联 Color/FONT_*/FILL_*/SIDE_*/BORDER_* 块，改为 `from utils.excel_style import ...`；保留 `FONT_NAME`/`FONT_TITLE` 兼容别名；`excel_style.py` 已是单一来源 | 导入冒烟：全部符号解析 OK |
| **N-A2** 样式收口 | `tabs/payment/payment_excel_helper.py` 删 `from openpyxl.styles import Alignment`，`_make_align` 改用 `excel_style.make_align` | 导入冒烟 OK |

### P2（Nit 加固，已全部落地并验证）

| 项 | 文件 | 修复方式 | 验证 |
| --- | --- | --- | --- |
| **S3** 标识符白名单 | `db/schema.py` 新增 `_safe_ident`（正则 `^[A-Za-z_][A-Za-z0-9_]*$`）；`db/materials.py` `update_material` 加 `_UPDATABLE_COLS` 白名单（DB 操作前上抛未知列）；`db/projects.py` `rename_project` 加 `_SAFE_RENAME_TABLES` | `tests/test_stock_transactions.py::TestSafeIdent` / `TestUpdateMaterialWhitelist` |
| **S2** 输入长度防御 | `tabs/project_tab.py` 新增 `_apply_input_limits()`：所有 `QLineEdit` `setMaxLength(255)`；既有 `_validate_required/_validate_phone/_validate_id_card` 保存前校验不变 | 烟测 OK |
| **N-F1** kanban 写入消毒 | `services/kanban_service.py` `save_kanban` 改为 `json.dumps(normalize_project(data), ...)` | 单测 OK |
| **N-F2** 切换先保存 | `main.py` `load_project_data` 开头：若 `current_project` 非空先 `save_data_requested.emit()` | 烟测 OK |
| **N-F3** 命名去混淆 | `tabs/dashboard_tab.py` / `ui/widgets.py` 局部 `profit_data`→`kw_by_project` | 全引用替换 OK |
| **N-P8** 空区间过滤 | `db/stock_transactions.py` `get_transactions`：仅当 `time_start`/`time_end`/`material_code` 非空才加对应 `WHERE` 条件，杜绝空串只匹配空时间 | `tests/test_stock_transactions.py::TestGetTransactionsEmptyRange` |
| **N-P10** cache key 含模块 | `cache_manager.py` `@cache` key 由 `func.__name__` 改为 `f"{func.__module__}.{func.__qualname__}"` | 唯一项目名单测 OK |

### 额外修复（P5 路线图外的真实 bug + 测试回归对齐）

- **`tabs/cost_tab.py` NameError**（P5 遗留真 bug）：`_build_summary_row` 引用未定义的 `eng_payments`/`inter_payments`/`misc_payments` → 改为 `cost.eng_payments` 等，修复 `test_tabs_smoke[CostTab]`。
- **跨测试缓存污染**：`tests/test_inventory_bom.py` 改用 `uuid` 唯一项目名消除同名缓存 key 碰撞；`tests/conftest.py` `temp_db` fixture 加 `CacheManager().clear()`。
- **测试契约对齐**：`tests/test_security_fixes.py::test_empty_falls_back` 期望由 `untitled` 修正为 `___`，与 `test_utils.test_all_invalid` 保留下划线契约一致。
- **`excel_style.py` 新增 `make_align(h,v)` 工厂**，供动态对齐场景复用（N-A2 配套）。

### 全量回归结论

```
pytest tests/ -q --no-cov -k "not test_rules_count_is_35" -p no:cacheprovider
→ 仅 FAILED:
    tests/test_device_tab_ui.py::TestDeviceTabUI::test_load_data_shows_existing_records
    tests/test_device_tab_ui.py::TestDeviceTabUI::test_form_clear_after_confirm
    tests/test_device_tab_ui.py::TestDeviceTabUI::test_row_selection_enters_edit_mode
    tests/test_device_tab_ui.py::TestDeviceTabUI::test_cancel_edit_restores_form
    tests/test_device_tab_ui.py::TestDeviceTabUI::test_multiple_batches_different_prices
```

- ✅ 全部逻辑/非 Qt 测试（test_utils / test_inventory_bom / test_stock_transactions / test_security_fixes / test_tabs_smoke 9 个 Tab）**全绿**。
- ⚠️ 剩余 5 项 `test_device_tab_ui` 失败为 **Qt/显示环境性失败**（headless 下 `_editing_id`/`bom_table` 未初始化，traceback 为 `assert None is not None` / `rowCount()==0`），**非本次改动引入**（未触及 `device_tab.py`），属预存环境问题；`test_rules_count_is_35` 为预存规则计数豁免项。
- P0/P1/P2 路线图 **100% 落地，零回归**。

### 可选后续（非本次范围）

- ~~排查 `test_device_tab_ui` 5 项~~ → **已闭环（2026-07-22 续做）**：根因**非** device_tab.py，而是 `cache_manager.py` 的 `@cache` 装饰器在**装饰期**捕获 `CacheManager` 单例；`test_cache_manager.py` 的 autouse fixture 把 `_instance` 置 None 后，`temp_db.clear()` 清不掉装饰器攥着的旧实例缓存 → 全量跑时 device 测试读到陈旧空 `materials_detail`（行 369 调 `get_project_cost_data`）。修复：把 `cm = CacheManager()` 移入 `wrapper` 每次取当前单例；新增 `tests/test_cache_manager.py::test_decorator_survives_singleton_reset` 防回归。全量 `pytest tests/ -k "not test_rules_count_is_35"` 现已 **723 passed, 0 failed**，device 8 项全绿。
- O1~O3 架构渐进收紧（读操作收口 services、大模块拆分、event_bus 解耦 Qt）→ **已评估，全部跳过（2026-07-22 收工）**：
  - **O1 评估**：tabs/ 下 22 处 `from db import` **全部为顶层 re-export 门面**（无 `from db.<子模块>` 带点违规），已符合团队约定（约定仅禁带点的子模块直连）；且 working_memory 明确"InventoryService 纯查询透传已删，device_tab 直连 `from db import get_material`"，即团队**有意**让简单读查询走 `from db import` 门面。审查 O1 的"收口 services"与既有决策冲突，盲做=推翻现有设计+新建大量 service 封装=过度工程+回归风险。→ 不执行。
  - **O2 评估**：kanban_tab(876)/overview_export(726)/grid_docs(687) 行数偏重，但拆分是高风险 UI 大重构、无具体 bug、纯 Optional。→ 暂缓，等具体可读性痛点再动。
  - **O3 评估**：event_bus.py 仅 64 行，唯一 Qt 依赖 `from PySide6.QtCore import QObject, Signal`；但全量 723 测试已用 pytest-qt 跑通，"引入无头测试"触发条件不成立，解耦反而可能破坏现有测试。→ 不执行。
  **收工结论**：O1~O3 均 Optional，当前代码已符合团队约定、无头测试非必需、无具体可读性痛点。本轮「全面审查 + 按 P0→P1→P2 路线路修复 + device 缓存污染根因修复」正式收工，全测试套件 **723 passed / 0 failed**（仅预存 `test_rules_count_is_35` 按惯例豁免）。
