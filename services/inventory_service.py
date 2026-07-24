"""
库存服务 — 库存与物料清单业务逻辑层

职责：
- 封装库存写入操作（增加/扣减/领料/退料），提供业务校验和复合操作
- 纯查询透传已移除，请直接调用 `db` 层函数

设计说明（Matt Pocock — 模块深度原则）：
- 本服务只保留"做了实质性工作的操作" — 有参数校验、事务编排、库存检查等
- 纯透传的查询方法（get_materials / get_stats 等）已移除，请直接使用 db 层
- 这样接口缩小了、但每个方法做的事更多了 → 从浅模块变为深模块
"""
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple

from db import (
    add_material as _add_material,
    update_material as _update_material,
    delete_material as _delete_material,
    add_material_stock as _add_stock,
    reduce_material_stock as _reduce_stock,
    add_project_material_with_stockout as _add_pm_stockout,
    update_project_material_qty as _update_pm_qty,
    delete_project_material as _delete_pm,
)
from services.exceptions import InventoryError

logger = logging.getLogger(__name__)


class InventoryService:
    """库存与物料服务 — 深化版，专注有业务逻辑的复合操作"""

    # ──────── 物料查询 ────────


    # ──────── 物料管理（含业务校验） ────────

    @staticmethod
    def add_material(code: str, name: str, spec: str = "", unit: str = "",
                     stock: float = 0, warning: float = 0,
                     category: str = "", unit_price: float = 0,
                     supplier: str = "") -> bool:
        """添加物料，含参数校验"""
        if not code or not name:
            logger.warning("添加物料失败: 编码或名称为空")
            return False
        ok = _add_material(code, name, spec, unit, stock, warning,
                           category, unit_price, supplier)
        if ok:
            logger.info("物料添加成功: %s - %s", code, name)
        return ok

    @staticmethod
    def update_material(code: str, **kwargs) -> bool:
        """更新物料信息（保留库存警告校验）"""
        if "stock" in kwargs and kwargs["stock"] < 0:
            logger.warning(f"更新物料失败: {code} 库存不能为负")
            return False
        return _update_material(code, **kwargs)

    @staticmethod
    def delete_material(code: str, force: bool = False) -> Tuple[bool, str]:
        """删除物料（带库存检查安全防护）

        Args:
            code: 物料编码
            force: 是否强制删除（库存 > 0 时仍删除）

        Returns:
            (是否成功, 消息)
        """
        from db import get_material
        mat = get_material(code)
        if not mat:
            return False, "物料不存在"
        stock = float(mat.get("stock", 0))
        if stock > 0 and not force:
            return False, f"物料 '{mat['name']}' 仍有库存 {stock}，请先清零或用 force=True 强制删除"
        ok = _delete_material(code)
        if ok:
            logger.info("物料删除成功: %s - %s (库存: %s)", code, mat.get("name"), stock)
        return ok, "删除成功" if ok else "删除失败"

    # ──────── 库存操作（含预检查 + 原子操作） ────────

    @staticmethod
    def validate_stock_available(code: str, required_qty: float) -> Tuple[bool, str, float]:
        """预检查库存是否足够（不入库，只检查）

        Returns:
            (是否充足, 消息, 当前库存)
        """
        from db import get_material
        mat = get_material(code)
        if not mat:
            return False, f"物料 {code} 不存在", 0
        current = float(mat.get("stock", 0))
        if current < required_qty:
            return False, f"库存不足: 需 {required_qty}, 现有 {current}", current
        return True, "库存充足", current

    @staticmethod
    def stock_in(code: str, quantity: float, operator: str = "", unit_price: float = None,
                 project_id: str = "", remark: str = "", date: str = None) -> bool:
        """入库（带数量校验和操作日志；可选记录操作人/单价/项目/备注/日期到流水）"""
        if quantity <= 0:
            logger.warning("入库数量必须大于0")
            return False
        from db import get_material
        mat = get_material(code)
        if not mat:
            logger.warning(f"入库失败: 物料 {code} 不存在")
            return False
        ok = _add_stock(code, quantity, operator=operator, unit_price=unit_price,
                        project_id=project_id, remark=remark, date=date)
        if ok:
            by = f" (操作人: {operator})" if operator else ""
            logger.info(f"入库成功: {mat.get('name')} +{quantity}{by}")
        return ok

    @staticmethod
    def stock_out(code: str, quantity: float, operator: str = "", unit_price: float = None,
                  project_id: str = "", remark: str = "", date: str = None) -> bool:
        """出库（带库存预检查；可选记录操作人/单价/项目/备注/日期到流水）"""
        if quantity <= 0:
            logger.warning("出库数量必须大于0")
            return False
        ok_pre, msg, current = InventoryService.validate_stock_available(code, quantity)
        if not ok_pre:
            logger.warning(f"出库失败: {msg}")
            return False
        ok = _reduce_stock(code, quantity, operator=operator, unit_price=unit_price,
                           project_id=project_id, remark=remark, date=date)
        if ok:
            by = f" (操作人: {operator})" if operator else ""
            logger.info(f"出库成功: {code} -{quantity}{by}")
        return ok

    # ──────── 复合操作 ────────

    @staticmethod
    def batch_stock_in(operations: List[Dict[str, Any]]) -> Tuple[int, List[str]]:
        """批量入库（复合操作）

        Args:
            operations: [{"code": "...", "quantity": 1.0, "operator": ""}, ...]

        Returns:
            (成功数, 失败消息列表)
        """
        success = 0
        errors = []
        for op in operations:
            ok = InventoryService.stock_in(
                code=op.get("code", ""),
                quantity=op.get("quantity", 0),
                operator=op.get("operator", ""),
            )
            if ok:
                success += 1
            else:
                errors.append(f"{op.get('code', '?')}: 入库失败")
        logger.info(f"批量入库完成: {success}/{len(operations)} 成功")
        return success, errors

    # ──────── 项目物料操作 ────────

    @staticmethod
    def add_project_material(project_id: str, material_code: str,
                              name: str, spec: str = "", unit: str = "",
                              qty: float = 0, unit_price: float = 0,
                              batch: str = "", operator: str = "",
                              location: str = "", date: str = None,
                              remark: str = "") -> bool:
        """项目领料（一站式：写记录+扣库存+记流水，含完整校验）"""
        if not project_id or not material_code:
            logger.warning("项目领料失败: 项目ID或物料编码为空")
            return False
        if qty <= 0:
            logger.warning("项目领料失败: 数量必须大于0")
            return False

        # 预检查库存
        ok_pre, msg, _ = InventoryService.validate_stock_available(material_code, qty)
        if not ok_pre:
            logger.warning(f"项目领料失败 - {project_id}: {msg}")
            return False

        ok = _add_pm_stockout(
            project_id, material_code, name, spec, unit,
            qty, unit_price, batch, operator, location,
            date=date, remark=remark,
        )
        if ok:
            logger.info(f"项目领料成功: {project_id} - {name}x{qty}")
        return ok

    @staticmethod
    def update_project_material_qty(pm_id: int, new_qty: float) -> bool:
        """修改领料数量，自动调整库存"""
        if new_qty < 0:
            return False
        from db import get_connection
        # 先查旧数量判断是否需要预检查库存（增加时才需检查）
        with get_connection() as conn:
            row = conn.execute(
                "SELECT material_code, qty FROM project_materials WHERE id=?",
                (pm_id,)
            ).fetchone()
        if not row:
            return False
        diff = new_qty - float(row["qty"])
        if diff > 0 and row["material_code"]:
            ok_pre, msg, _ = InventoryService.validate_stock_available(
                row["material_code"], diff
            )
            if not ok_pre:
                logger.warning(f"修改领料数量失败: {msg}")
                return False

        ok = _update_pm_qty(pm_id, new_qty)
        if ok:
            logger.info(f"领料数量修改成功: id={pm_id} -> {new_qty}")
        return ok

    @staticmethod
    def delete_project_material(pm_id: int) -> bool:
        """删除领料记录，自动归还库存（记录操作日志）"""
        ok = _delete_pm(pm_id)
        if ok:
            logger.info(f"领料记录删除成功: id={pm_id} (库存已自动归还)")
        return ok
