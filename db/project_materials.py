# -*- coding: utf-8 -*-
"""
项目物料领料管理 — project_materials 表 CRUD

职责范围：
- 项目物料领料记录增删改查
- 一站式领料操作（记录+扣库存+记流水）
- 领料数量修改自动调整库存差额
- 领料删除自动归还库存
- 项目物料汇总/明细/总金额查询
"""
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any

from db.pool import get_connection

logger = logging.getLogger(__name__)


# ===== 查询 =====


def search_project_materials(project_id: str = "") -> List[Dict[str, Any]]:
    """查询项目用料"""
    try:
        with get_connection() as conn:
            if project_id:
                rows = conn.execute(
                    "SELECT * FROM project_materials WHERE project_id=? ORDER BY id", (project_id,)
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM project_materials ORDER BY project_id, id").fetchall()
            return [dict(r) for r in rows]
    except Exception as e:
        logger.error(f"查询项目用料失败: {e}")
        return []


def get_project_materials_summary(project_id: str) -> List[Dict[str, Any]]:
    """按项目汇总物料领料（按名称和规格分组）"""
    try:
        with get_connection() as conn:
            rows = conn.execute("""
                SELECT name, spec, unit, SUM(qty) as total_qty,
                       ROUND(SUM(total_price) / SUM(qty), 2) as avg_price,
                       SUM(total_price) as total_price
                FROM project_materials
                WHERE project_id=?
                GROUP BY name, spec
                ORDER BY name
            """, (project_id,)).fetchall()
            return [dict(r) for r in rows]
    except Exception as e:
        logger.error(f"汇总项目物料失败: {project_id} - {e}")
        return []


def get_project_materials_detail(project_id: str) -> List[Dict[str, Any]]:
    """获取项目物料领料明细（按时间倒序）"""
    try:
        with get_connection() as conn:
            rows = conn.execute("""
                SELECT id, project_id, name, spec, unit, qty, unit_price,
                       total_price, batch, material_code, created_at
                FROM project_materials
                WHERE project_id=?
                ORDER BY id DESC
            """, (project_id,)).fetchall()
            return [dict(r) for r in rows]
    except Exception as e:
        logger.error(f"查询项目物料明细失败: {project_id} - {e}")
        return []


def get_project_material_total(project_id: str) -> float:
    """计算项目物料总金额"""
    try:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT COALESCE(SUM(total_price), 0) as total FROM project_materials WHERE project_id=?",
                (project_id,)
            ).fetchone()
            return float(row["total"]) if row else 0.0
    except Exception as e:
        logger.error(f"计算项目物料总金额失败: {project_id} - {e}")
        return 0.0


# ===== 新增 =====


def add_project_material(project_id: str, name: str, spec: str = "",
                         qty: float = 0, unit: str = "", unit_price: float = 0,
                         location: str = "") -> bool:
    """添加项目用料"""
    try:
        total_price = round(qty * unit_price, 2)
        with get_connection() as conn:
            conn.execute("""
                INSERT INTO project_materials (project_id, name, spec, qty, unit, unit_price, total_price, location, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (project_id, name, spec, qty, unit, unit_price, total_price, location, datetime.now().isoformat()))
            conn.commit()
            return True
    except Exception as e:
        logger.error(f"添加项目用料失败: {e}")
        return False


def add_project_material_with_stockout(project_id: str, material_code: str,
                                        name: str, spec: str = "", unit: str = "",
                                        qty: float = 0, unit_price: float = 0,
                                        batch: str = "", operator: str = "",
                                        location: str = "") -> bool:
    """一站式：记录项目领料 + 扣库存 + 记流水（原子操作）

    用事务包装三个操作：
    1. INSERT INTO project_materials
    2. UPDATE materials SET stock = stock - qty
    3. INSERT INTO stock_transactions
    """
    if qty <= 0:
        logger.warning(f"领料数量必须大于0 (收到 {qty})")
        return False

    total_price = round(qty * unit_price, 2)
    try:
        with get_connection() as conn:
            # 1. 检查库存是否充足
            row = conn.execute(
                "SELECT stock, unit_price FROM materials WHERE code=?",
                (material_code,)
            ).fetchone()
            if not row:
                logger.warning(f"物料编码 {material_code} 不存在")
                return False
            stock_before = float(row["stock"])
            if stock_before < qty:
                logger.warning(f"库存不足: {material_code} 需 {qty} 现有 {stock_before}")
                return False

            # 2. 写入 project_materials
            now = datetime.now().isoformat()
            conn.execute("""
                INSERT INTO project_materials
                    (project_id, name, spec, qty, unit, unit_price, total_price,
                     location, created_at, material_code, batch)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (project_id, name, spec, qty, unit, unit_price, total_price,
                  location or "", now, material_code, batch or ""))

            # 3. 扣库存
            stock_after = stock_before - qty
            conn.execute(
                "UPDATE materials SET stock=?, updated_at=? WHERE code=?",
                (stock_after, now, material_code)
            )

            # 4. 写流水
            conn.execute("""
                INSERT INTO stock_transactions
                    (material_code, type, qty, stock_before, stock_after,
                     operator, project_id, remark, time, unit_price)
                VALUES (?, 'out', ?, ?, ?, ?, ?, ?, ?, ?)
            """, (material_code, qty, stock_before, stock_after,
                  operator, project_id, batch or "", now, unit_price))

            conn.commit()
            logger.info(f"项目领料成功: {project_id} - {name}x{qty} @ ¥{unit_price}")
            return True
    except Exception as e:
        logger.error(f"项目领料失败: {project_id} - {name}x{qty}: {e}")
        return False


# ===== 修改 =====


def update_project_material_qty(pm_id: int, new_qty: float) -> bool:
    """修改项目物料数量，自动调整库存差额"""
    try:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT material_code, qty, unit_price FROM project_materials WHERE id=?",
                (pm_id,)
            ).fetchone()
            if not row:
                logger.warning(f"project_materials id={pm_id} 不存在")
                return False

            material_code = row["material_code"]
            old_qty = float(row["qty"])
            unit_price = float(row["unit_price"])

            if not material_code:
                logger.warning(f"project_materials id={pm_id} 没有关联物料编码，无法调整库存")
                return False

            diff = new_qty - old_qty
            if diff == 0:
                return True

            if diff > 0:
                stock_row = conn.execute(
                    "SELECT stock FROM materials WHERE code=?", (material_code,)
                ).fetchone()
                if not stock_row:
                    return False
                if float(stock_row["stock"]) < diff:
                    logger.warning(f"库存不足: {material_code} 需增 {diff} 现有 {stock_row['stock']}")
                    return False

            new_total = round(new_qty * unit_price, 2)
            now = datetime.now().isoformat()
            conn.execute(
                "UPDATE project_materials SET qty=?, total_price=?, created_at=? WHERE id=?",
                (new_qty, new_total, now, pm_id)
            )
            conn.execute(
                "UPDATE materials SET stock=stock-?, updated_at=? WHERE code=?",
                (diff, now, material_code)
            )

            cur_stock = conn.execute(
                "SELECT stock FROM materials WHERE code=?", (material_code,)
            ).fetchone()[0]
            stype = "out" if diff > 0 else "in"
            note = f"领料修改(增{diff})" if diff > 0 else f"领料修改(减{abs(diff)})"
            conn.execute("""
                INSERT INTO stock_transactions
                    (material_code, type, qty, stock_before, stock_after,
                     operator, project_id, remark, time, unit_price)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (material_code, stype, abs(diff),
                  cur_stock + diff, cur_stock, "", "", note, now, unit_price))

            conn.commit()
            return True
    except Exception as e:
        logger.error(f"修改项目物料数量失败 id={pm_id}: {e}")
        return False


# ===== 删除 =====


def delete_project_material(pm_id: int) -> bool:
    """删除项目物料行，自动归还库存"""
    try:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT material_code, name, qty, unit_price FROM project_materials WHERE id=?",
                (pm_id,)
            ).fetchone()
            if not row:
                return False

            material_code = row["material_code"]
            name = row["name"]
            qty = float(row["qty"])
            unit_price = float(row["unit_price"])

            conn.execute("DELETE FROM project_materials WHERE id=?", (pm_id,))

            if material_code:
                now = datetime.now().isoformat()
                conn.execute(
                    "UPDATE materials SET stock=stock+?, updated_at=? WHERE code=?",
                    (qty, now, material_code)
                )
                cur_stock = conn.execute(
                    "SELECT stock FROM materials WHERE code=?", (material_code,)
                ).fetchone()[0]
                conn.execute("""
                    INSERT INTO stock_transactions
                        (material_code, type, qty, stock_before, stock_after,
                         operator, project_id, remark, time, unit_price)
                    VALUES (?, 'in', ?, ?, ?, ?, ?, ?, ?, ?)
                """, (material_code, qty, cur_stock - qty, cur_stock,
                      "", "", f"删除领料: {name}", now, unit_price))

            conn.commit()
            return True
    except Exception as e:
        logger.error(f"删除项目物料失败 id={pm_id}: {e}")
        return False
