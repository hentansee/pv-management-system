"""
数据库表结构初始化与数据迁移
"""
import os
import json
import sqlite3
import logging
import re
from datetime import datetime

from db.pool import DB_PATH

# 旧数据迁移路径（旧 JSON / 旧 inventory.db）
_PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD_PROJECTS_JSON = os.path.join(_PROJECT_DIR, "光伏项目库", "projects.json")
OLD_INVENTORY_DB = os.path.join(_PROJECT_DIR, "inventory.db")

logger = logging.getLogger(__name__)


def init_tables(cursor):
    """创建所有数据库表"""
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            data TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT,
            name TEXT NOT NULL,
            category TEXT,
            quantity INTEGER DEFAULT 0,
            unit TEXT,
            unit_price REAL DEFAULT 0,
            supplier TEXT,
            FOREIGN KEY (project_id) REFERENCES projects(id)
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS materials (
            code TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            spec TEXT,
            unit TEXT,
            stock REAL DEFAULT 0,
            warning REAL DEFAULT 0,
            category TEXT,
            unit_price REAL DEFAULT 0,
            supplier TEXT,
            updated_at TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS inv_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT,
            name TEXT,
            type TEXT,
            qty REAL,
            operator TEXT,
            project TEXT,
            remark TEXT,
            time TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS pv_specs (
            id TEXT PRIMARY KEY,
            category TEXT NOT NULL,
            brand TEXT NOT NULL,
            model TEXT NOT NULL,
            params TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    ''')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_pv_specs_category ON pv_specs(category)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_pv_specs_brand ON pv_specs(brand)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_pv_specs_power ON pv_specs(model)')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS stock_transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            material_code TEXT NOT NULL,
            type TEXT NOT NULL,
            qty REAL NOT NULL,
            stock_before REAL DEFAULT 0,
            stock_after REAL DEFAULT 0,
            operator TEXT,
            project_id TEXT,
            remark TEXT,
            time TEXT NOT NULL,
            unit_price REAL DEFAULT 0
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS project_materials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT,
            name TEXT,
            spec TEXT,
            qty REAL DEFAULT 0,
            unit TEXT,
            unit_price REAL DEFAULT 0,
            total_price REAL DEFAULT 0,
            location TEXT,
            created_at TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS misc_expense_types (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            sort_order INTEGER DEFAULT 0
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS project_kanban (
            project_name TEXT PRIMARY KEY,
            data TEXT NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS project_payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT NOT NULL,
            payment_type TEXT NOT NULL,
            batch_name TEXT DEFAULT '',
            ratio REAL DEFAULT 0,
            paid_amount REAL DEFAULT 0,
            amount REAL DEFAULT 0,
            expense_type TEXT DEFAULT '',
            pay_date TEXT DEFAULT '',
            remark TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        )
    ''')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_pp_project_type ON project_payments(project_id, payment_type)')

    # 索引
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_stock_transactions_material_code ON stock_transactions(material_code)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_stock_transactions_project_id ON stock_transactions(project_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_stock_transactions_time ON stock_transactions(time)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_stock_transactions_code_time ON stock_transactions(material_code, time)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_materials_name ON materials(name)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_materials_category ON materials(category)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_project_materials_project_id ON project_materials(project_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_inv_history_code ON inv_history(code)')

    # 初始化默认杂项费用类型
    _seed_expense_types(cursor)

    # 旧表迁移：添加 unit_price 列（如不存在）
    _migrate_add_column(cursor, "stock_transactions", "unit_price", "REAL DEFAULT 0")
    _migrate_add_column(cursor, "materials", "unit_price", "REAL DEFAULT 0")

    # 物料清单增强：添加 material_code, batch 列
    _migrate_add_column(cursor, "project_materials", "material_code", "TEXT DEFAULT ''")
    _migrate_add_column(cursor, "project_materials", "batch", "TEXT DEFAULT ''")

    # 统一列名：将旧版 stock_transactions.project 重命名为 project_id
    _migrate_rename_column(cursor, "stock_transactions", "project", "project_id")

    # 付款记录 JSON blob → 独立表迁移已在 db.pool._init_database 中
    # 于旧数据导入之后统一处理（见 db.project_payments.migrate_all_project_payments）


# S3：DDL 标识符白名单化——拼接前强制校验，杜绝 SQL 注入
_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
def _safe_ident(name: str) -> str:
    if not isinstance(name, str) or not _IDENT_RE.match(name):
        raise ValueError(f"非法的 SQL 标识符: {name!r}")
    return name


def _migrate_rename_column(cursor, table, old_name, new_name):
    """安全重命名列（SQLite 3.25+）"""
    try:
        cursor.execute(f"ALTER TABLE {_safe_ident(table)} RENAME COLUMN {_safe_ident(old_name)} TO {_safe_ident(new_name)}")
    except Exception:
        pass  # 列可能已存在或数据库版本过低


def _seed_expense_types(cursor):
    """初始化默认杂项费用类型"""
    defaults = ["差旅费", "交通费", "餐饮费", "住宿费", "办公费", "其他"]
    for i, name in enumerate(defaults):
        cursor.execute(
            "INSERT OR IGNORE INTO misc_expense_types (name, sort_order) VALUES (?, ?)",
            (name, i)
        )


def _migrate_add_column(cursor, table, column, col_def):
    """安全地添加列（若不存在）"""
    try:
        cursor.execute(f"ALTER TABLE {_safe_ident(table)} ADD COLUMN {_safe_ident(column)} {col_def}")
    except Exception:
        pass  # 列已存在，忽略


def migrate_from_old_format(pool=None):
    """从旧格式迁移数据

    Args:
        pool: 兼容旧版 ConnectionPool 实例。不传则自动使用模块级连接。
    """
    from contextlib import nullcontext
    from db.pool import get_connection as _get_conn

    if pool is not None:
        # 旧版 ConnectionPool 实例
        ctx = pool.connection()
    else:
        ctx = _get_conn()

    with ctx as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM projects")
        if cursor.fetchone()[0] > 0:
            return

        if os.path.exists(OLD_PROJECTS_JSON):
            try:
                with open(OLD_PROJECTS_JSON, 'r', encoding='utf-8') as f:
                    projects_data = json.load(f)
                for project_id, project_data in projects_data.items():
                    name = project_data.get('name', project_id)
                    data = json.dumps(project_data, ensure_ascii=False)
                    created_at = project_data.get('created_at', datetime.now().isoformat())
                    updated_at = project_data.get('updated_at', datetime.now().isoformat())
                    cursor.execute('''
                        INSERT OR IGNORE INTO projects (id, name, data, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?)
                    ''', (project_id, name, data, created_at, updated_at))
                conn.commit()
                logger.info(f"迁移了 {len(projects_data)} 个项目")
            except Exception as e:
                logger.error(f"迁移项目数据失败: {e}")

        if os.path.exists(OLD_INVENTORY_DB):
            try:
                old_conn = sqlite3.connect(OLD_INVENTORY_DB)
                old_conn.row_factory = sqlite3.Row
                try:
                    old_cursor = old_conn.cursor()
                    old_cursor.execute("SELECT * FROM inv_materials")
                    for row in old_cursor.fetchall():
                        project_id = row[7] if len(row) > 7 else None
                        cursor.execute('''
                            INSERT INTO inventory (project_id, name, category, quantity, unit, unit_price, supplier)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                        ''', (project_id, row[1], row[2], row[3], row[4], row[5], row[6]))
                finally:
                    old_conn.close()
                conn.commit()
                logger.info("迁移了库存数据")
            except Exception as e:
                logger.error(f"迁移库存数据失败: {e}")
