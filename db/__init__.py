"""
统一数据访问层 — 项目数据和库存数据的统一管理

兼容所有旧版 `from db import X` 导入方式。
建议新代码按需从子模块导入以减少依赖面。
"""
import logging

# 连接 & 全局状态
from db.pool import (
    get_connection,
    close_all, get_pool_stats, DB_PATH,
    get_pool, close_pool,
    init_database,
)

# DB 层错误处理：失败信号（区分「真无数据」vs「加载失败」）
from db._error import clear_last_db_error, get_last_db_error

# 项目 CRUD
from db.projects import (
    save_project, save_projects, load_project, delete_project,
    list_projects, list_projects_full, project_exists, rename_project,
)

# 中央物料库 CRUD + 库存操作
from db.materials import (
    get_materials, get_material, add_material,
    update_material, delete_material,
    get_low_stock_materials, get_materials_stats,
    reduce_material_stock, add_material_stock,
    clear_all_materials, get_material_categories,
    bulk_upsert_materials,
)

# 库存流水查询 + 写入
from db.stock_transactions import (
    get_transactions, get_project_usage_summary,
    record_stock_transaction,
    STOCK_IN, STOCK_OUT, STOCK_TYPE_DISPLAY,
)

# 项目领料管理
from db.project_materials import (
    search_project_materials, add_project_material,
    add_project_material_with_stockout,
    update_project_material_qty, delete_project_material,
    get_project_materials_summary, get_project_materials_detail,
    get_project_material_total,
)

# 杂项费用类型
from db.expense_types import (
    get_expense_types,
    add_expense_type,
)

# 设备参数
from db.specs import (
    import_pv_specs_from_json, ensure_pv_specs_loaded,
    get_pv_specs, get_pv_spec, get_pv_brands, get_pv_models,
)

# 数据迁移
from db.schema import migrate_from_old_format

# 付款记录独立表
from db.project_payments import (
    get_payments, get_payment, get_all_project_payments,
    add_payment, update_payment, delete_payment,
    delete_all_project_payments, save_payments_batch,
    migrate_payments_from_project, has_migrated_payments,
    migrate_all_project_payments,
    PAY_TYPE_ENGINEERING, PAY_TYPE_INTERMEDIARY, PAY_TYPE_MISC,
)

logger = logging.getLogger(__name__)
