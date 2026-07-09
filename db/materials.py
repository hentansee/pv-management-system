# -*- coding: utf-8 -*-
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

logger = logging.getLogger(__name__)


# ===== 物料查询 =====


def get_materials(category: str = "", keyword: str = "") -> List[Dict[str, Any]]:
    """查询物料列表"""
    try:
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
            return [dict(r) for r in conn.execute(sql, params).fetchall()]
    except Exception as e:
        logger.error(f"查询物料列表失败: {e}")
        return []


def get_material_categories() -> List[str]:
    """获取所有物料分类（去重排序）"""
    try:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT DISTINCT category FROM materials "
                "WHERE category IS NOT NULL AND category != '' ORDER BY category"
            ).fetchall()
            return [r[0] for r in rows]
    except Exception as e:
        logger.error(f"获取物料分类失败: {e}")
        return []


def get_material(code: str) -> Optional[Dict[str, Any]]:
    """获取单个物料"""
    try:
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM materials WHERE code=?", (code,)).fetchone()
            return dict(row) if row else None
    except Exception as e:
        logger.error(f"获取物料失败: {e}")
        return None


# ===== 物料管理 =====


def add_material(code: str, name: str, spec: str = "", unit: str = "",
                 stock: float = 0, warning: float = 0, category: str = "",
                 unit_price: float = 0, supplier: str = "") -> bool:
    """添加物料"""
    try:
        with get_connection() as conn:
            conn.execute("""
                INSERT INTO materials (code, name, spec, unit, stock, warning, category, unit_price, supplier, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (code, name, spec, unit, stock, warning, category, unit_price, supplier, datetime.now().isoformat()))
            conn.commit()
            return True
    except Exception as e:
        logger.error(f"添加物料失败: {e}")
        return False


def update_material(code: str, **kwargs) -> bool:
    """更新物料信息"""
    try:
        with get_connection() as conn:
            fields, values = [], []
            for key in ('name', 'spec', 'unit', 'stock', 'warning', 'category', 'unit_price', 'supplier', 'spec_code'):
                if key in kwargs:
                    fields.append(f"{key} = ?")
                    values.append(kwargs[key])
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


def delete_material(code: str) -> bool:
    """删除物料"""
    try:
        with get_connection() as conn:
            conn.execute("DELETE FROM materials WHERE code=?", (code,))
            conn.commit()
            return True
    except Exception as e:
        logger.error(f"删除物料失败: {e}")
        return False


# ===== 库存操作 =====


def get_low_stock_materials() -> List[Dict[str, Any]]:
    """获取库存不足预警物料"""
    try:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM materials WHERE stock < warning AND warning > 0 ORDER BY stock ASC"
            ).fetchall()
            return [dict(r) for r in rows]
    except Exception as e:
        logger.error(f"查询低库存物料失败: {e}")
        return []


def get_materials_stats() -> Dict[str, Any]:
    """获取库存统计"""
    try:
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
    except Exception as e:
        logger.error(f"获取库存统计失败: {e}")
        return {"total_stock": 0, "warn_count": 0, "zero_count": 0, "category_stats": {}}


def clear_all_materials() -> bool:
    """清空所有物料和库存流水（危险操作，不可恢复）"""
    try:
        with get_connection() as conn:
            conn.execute("DELETE FROM materials")
            conn.execute("DELETE FROM stock_transactions")
            conn.commit()
            logger.warning("已清空所有物料和库存流水数据")
            return True
    except Exception as e:
        logger.error(f"清空物料失败: {e}")
        return False


def reduce_inventory_stock(code: str, quantity: float) -> bool:
    """原子扣减库存"""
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
            unit_price = float(row['unit_price'] or 0)
            conn.execute("""
                INSERT INTO stock_transactions (material_code, type, qty, stock_before, stock_after, unit_price, time)
                VALUES (?, 'out', ?, ?, ?, ?, ?)
            """, (code, quantity, new_stock + quantity, new_stock, unit_price, datetime.now().isoformat()))
            conn.commit()
            return True
    except Exception as e:
        logger.error(f"库存扣减异常: {code} - {e}")
        return False


def add_inventory_stock(code: str, quantity: float) -> bool:
    """原子增加库存"""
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
            unit_price = float(row['unit_price'] or 0)
            conn.execute("""
                INSERT INTO stock_transactions (material_code, type, qty, stock_before, stock_after, unit_price, time)
                VALUES (?, 'in', ?, ?, ?, ?, ?)
            """, (code, quantity, new_stock - quantity, new_stock, unit_price, datetime.now().isoformat()))
            conn.commit()
            logger.info(f"库存增加成功: {code} +{quantity} (当前 {new_stock})")
            return True
    except Exception as e:
        logger.error(f"库存增加异常: {code} - {e}")
        return False
