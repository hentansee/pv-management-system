"""
物料库 CRUD — 中央物料库管理（materials 表 + stock_transactions 表）

职责范围：
- 物料库增删改查（materials 表）
- 库存增加/扣减原子操作
- 低库存预警查询
- 库存统计
"""
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any

from db.pool import get_connection
from db._error import _db_error_handler
from db.stock_transactions import record_stock_transaction

logger = logging.getLogger(__name__)


# ===== 物料查询 =====


@_db_error_handler(default_return=[])
def get_materials(category: str = "", keyword: str = "",
                limit: Optional[int] = None) -> List[Dict[str, Any]]:
    """查询物料列表。

    Args:
        category: 按分类过滤
        keyword:  按编码/名称/规格模糊搜索
        limit:    返回行数上限（None 表示不限制），用于避免大库存无界灌表
    """
    with get_connection() as conn:
        conditions, params = [], []
        if category:
            conditions.append("category = ?")
            params.append(category)
        if keyword:
            conditions.append("(code LIKE ? OR name LIKE ? OR spec LIKE ?)")
            params.extend([f"%{keyword}%", f"%{keyword}%", f"%{keyword}%"])
        sql = "SELECT * FROM materials"
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY category, name"
        if limit:
            sql += " LIMIT ?"
            params.append(limit)
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


@_db_error_handler(default_return=[])
def get_material_categories() -> List[str]:
    """获取所有物料分类（去重排序）"""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT category FROM materials "
            "WHERE category IS NOT NULL AND category != '' ORDER BY category"
        ).fetchall()
        return [r[0] for r in rows]


@_db_error_handler(default_return=None)
def get_material(code: str) -> Optional[Dict[str, Any]]:
    """获取单个物料"""
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM materials WHERE code=?", (code,)).fetchone()
        return dict(row) if row else None


# ===== 物料管理 =====


@_db_error_handler(default_return=False)
def add_material(code: str, name: str, spec: str = "", unit: str = "",
                 stock: float = 0, warning: float = 0, category: str = "",
                 unit_price: float = 0, supplier: str = "") -> bool:
    """添加物料"""
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO materials (code, name, spec, unit, stock, warning, category, unit_price, supplier, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (code, name, spec, unit, stock, warning, category, unit_price, supplier, datetime.now().isoformat()))
        conn.commit()
        return True


def update_material(code: str, **kwargs) -> bool:
    """更新物料信息"""
    _UPDATABLE_COLS = {
        'name', 'spec', 'unit', 'stock', 'warning',
        'category', 'unit_price', 'supplier', 'spec_code',
    }
    # S3：标识符白名单化——DB 操作前先校验，异常直接上抛（不被 except 吞掉）
    for key in kwargs:
        if key not in _UPDATABLE_COLS:
            raise ValueError(f"不允许更新的列: {key}")
    try:
        with get_connection() as conn:
            fields, values = [], []
            for key, value in kwargs.items():
                fields.append(f"{key} = ?")
                values.append(value)
            if not fields:
                return False
            cursor = conn.execute(
                f"UPDATE materials SET {', '.join(fields)}, updated_at=? WHERE code=?",
                values + [datetime.now().isoformat(), code]
            )
            if cursor.rowcount == 0:
                logger.warning(f"更新物料失败: {code} 不存在")
                return False
            conn.commit()
            return True
    except Exception as e:
        logger.error(f"更新物料失败: {e}")
        return False


@_db_error_handler(default_return=False)
def delete_material(code: str) -> bool:
    """删除物料"""
    with get_connection() as conn:
        conn.execute("DELETE FROM materials WHERE code=?", (code,))
        conn.commit()
        return True


# ===== 库存操作 =====


@_db_error_handler(default_return=[])
def get_low_stock_materials() -> List[Dict[str, Any]]:
    """获取库存不足预警物料"""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM materials WHERE stock < warning AND warning > 0 ORDER BY stock ASC"
        ).fetchall()
        return [dict(r) for r in rows]


@_db_error_handler(default_return={"total_stock": 0, "warn_count": 0, "zero_count": 0, "category_stats": {}})
def get_materials_stats() -> Dict[str, Any]:
    """获取库存统计"""
    with get_connection() as conn:
        total = conn.execute("SELECT COALESCE(SUM(stock),0) FROM materials").fetchone()[0]
        warn = conn.execute("SELECT COUNT(*) FROM materials WHERE stock < warning AND warning > 0").fetchone()[0]
        zero = conn.execute("SELECT COUNT(*) FROM materials WHERE stock <= 0").fetchone()[0]
        cat_cnt = conn.execute("SELECT category, COUNT(*) as cnt FROM materials GROUP BY category").fetchall()
        return {
            "total_stock": float(total),
            "warn_count": int(warn),
            "zero_count": int(zero),
            "category_stats": {r['category'] or '未分类': r['cnt'] for r in cat_cnt},
        }


@_db_error_handler(default_return=False)
def clear_all_materials() -> bool:
    """清空所有物料和库存流水（危险操作，不可恢复）"""
    with get_connection() as conn:
        conn.execute("DELETE FROM materials")
        conn.execute("DELETE FROM stock_transactions")
        conn.commit()
        logger.warning("已清空所有物料和库存流水数据")
        return True


def reduce_material_stock(code: str, quantity: float, operator: str = "",
                          unit_price: float = None, project_id: str = "",
                          remark: str = "", date: str = None) -> bool:
    """原子扣减库存（可选记录操作人/项目/备注/单价/日期到流水）"""
    try:
        with get_connection() as conn:
            cursor = conn.execute(
                "UPDATE materials SET stock = stock - ? WHERE code = ? AND stock >= ?",
                (quantity, code, quantity)
            )
            conn.commit()
            if cursor.rowcount == 0:
                logger.warning(f"库存扣减失败: {code} 库存不足或不存在 (需扣 {quantity})")
                return False
            row = conn.execute("SELECT stock, unit_price FROM materials WHERE code=?", (code,)).fetchone()
            new_stock = row['stock']
            tx_price = unit_price if unit_price is not None else float(row['unit_price'] or 0)
            tx_time = date or datetime.now().isoformat()
            record_stock_transaction(
                conn,
                material_code=code,
                ttype="out",
                qty=quantity,
                stock_before=new_stock + quantity,
                stock_after=new_stock,
                operator=operator,
                project_id=project_id,
                remark=remark,
                unit_price=tx_price,
                time=tx_time,
            )
            conn.commit()
            return True
    except Exception as e:
        logger.error(f"库存扣减异常: {code} - {e}")
        return False


def add_material_stock(code: str, quantity: float, operator: str = "",
                       unit_price: float = None, project_id: str = "",
                       remark: str = "", date: str = None) -> bool:
    """原子增加库存（可选记录操作人/项目/备注/单价/日期到流水）"""
    try:
        with get_connection() as conn:
            cursor = conn.execute(
                "UPDATE materials SET stock = stock + ? WHERE code = ?",
                (quantity, code)
            )
            conn.commit()
            if cursor.rowcount == 0:
                logger.warning(f"库存增加失败: {code} 物料不存在 (需增 {quantity})")
                return False
            row = conn.execute("SELECT stock, unit_price FROM materials WHERE code=?", (code,)).fetchone()
            new_stock = row['stock']
            tx_price = unit_price if unit_price is not None else float(row['unit_price'] or 0)
            tx_time = date or datetime.now().isoformat()
            record_stock_transaction(
                conn,
                material_code=code,
                ttype="in",
                qty=quantity,
                stock_before=new_stock - quantity,
                stock_after=new_stock,
                operator=operator,
                project_id=project_id,
                remark=remark,
                unit_price=tx_price,
                time=tx_time,
            )
            conn.commit()
            logger.info(f"库存增加成功: {code} +{quantity} (当前 {new_stock})")
            return True
    except Exception as e:
        logger.error(f"库存增加异常: {code} - {e}")
        return False


@_db_error_handler(default_return=0)
def bulk_upsert_materials(items: List[Dict[str, Any]]) -> int:
    """批量写入物料（存在则覆盖，不存在则插入）。

    封装 UI 层原先手写的 ``INSERT OR REPLACE INTO materials``，
    使数据写入统一收口到数据层。

    Args:
        items: 物料字典列表，每项含
               code/name/spec/unit/stock/warning/category/unit_price
    Returns:
        int: 成功写入数量
    """
    if not items:
        return 0
    imported = 0
    with get_connection() as conn:
        cur = conn.cursor()
        for item in items:
            cur.execute(
                "INSERT OR REPLACE INTO materials "
                "(code, name, spec, unit, stock, warning, category, unit_price) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (item["code"], item["name"], item["spec"], item["unit"],
                 item["stock"], item["warning"], item["category"], item["unit_price"]),
            )
            imported += 1
    return imported
