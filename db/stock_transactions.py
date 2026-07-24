"""库存流水统一收口 — stock_transactions 表的查询与写入。

把分散在 UI 层（inventory_tab 的 history_mixin / project_usage_mixin / 导出）
的裸 SQL 查询，以及 db/materials、db/project_materials 中重复的流水 INSERT，
统一收口到本模块，消除多处手写列顺序错位的脆弱性（FP-E1）。
"""

import logging
from datetime import datetime
from typing import List, Dict, Any, Optional

from db.pool import get_connection
from db._error import _db_error_handler

logger = logging.getLogger(__name__)

# 库存流水类型标准值（数据层唯一英文标识）
STOCK_IN = "in"
STOCK_OUT = "out"
# 类型 → 中文显示（兼容早期中文残留值 '入库'/'出库'）
STOCK_TYPE_DISPLAY = {"in": "入库", "out": "出库", "入库": "入库", "出库": "出库"}


@_db_error_handler(default_return=[])
def get_transactions(time_start: str = "", time_end: str = "",
                     material_code: str = "") -> List[Dict[str, Any]]:
    """按时间区间与物料编码查询库存变动流水（按时间降序返回）。

    Args:
        time_start:    起始时间 (yyyy-MM-dd)，空表示不限
        time_end:      结束时间 (yyyy-MM-dd)，空表示不限
        material_code: 物料编码过滤，空表示全部
    """
    query = (
        "SELECT time, material_code as code, type, qty, operator, "
        "project_id, remark, unit_price FROM stock_transactions"
    )
    params: List[Any] = []
    conditions: List[str] = []
    if time_start:
        conditions.append("time >= ?")
        params.append(time_start)
    if time_end:
        conditions.append("time <= ?")
        params.append(time_end)
    if material_code:
        conditions.append("material_code = ?")
        params.append(material_code)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY time DESC"
    with get_connection() as conn:
        return [dict(r) for r in conn.execute(query, params).fetchall()]


@_db_error_handler(default_return=[])
def get_project_usage_summary(project_id: str = "", limit: Optional[int] = None) -> List[Dict[str, Any]]:
    """按项目 + 物料聚合统计出库用量与金额。

    出库类型统一以数据层标准值 ``'out'`` 记录；同时兼容历史遗留的
    中文值 ``'出库'``（早期 UI 直写），避免统计漏计。

    Args:
        project_id: 仅统计该项目（空字符串表示全部项目）
        limit:      返回聚合行数上限（None 表示不限制），用于保护 UI 渲染
    """
    query = (
        "SELECT project_id as project, material_code as code, SUM(qty) as total_qty, "
        "ROUND(SUM(qty * unit_price), 2) as total_price "
        "FROM stock_transactions WHERE type IN ('out', '出库') AND project_id != ''"
    )
    params: List[Any] = []
    if project_id:
        query += " AND project_id = ?"
        params.append(project_id)
    query += " GROUP BY project_id, material_code ORDER BY project_id, material_code"
    if limit:
        query += " LIMIT ?"
        params.append(limit)
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def record_stock_transaction(
    conn,
    *,
    material_code: str,
    ttype: str,
    qty: float,
    stock_before: float,
    stock_after: float,
    operator: str = "",
    project_id: str = "",
    remark: str = "",
    unit_price: float = 0.0,
    time: Optional[str] = None,
) -> None:
    """写入一条库存变动流水（不提交事务，由调用方统一 commit）。

    用命名参数 + 字典映射写入，代替分散在各模块的手写位置参数 INSERT，
    避免历史上 materials 与 project_materials 两套列顺序错位导致的隐性 bug。

    Args:
        conn:          已打开的数据库连接（调用方事务上下文内）
        material_code: 物料编码
        ttype:         'in' / 'out'（数据层标准英文值）
        qty:           变动数量（正数）
        stock_before:  变动前库存
        stock_after:   变动后库存
        operator:      操作人
        project_id:    关联项目（出库到项目时填写）
        remark:        备注
        unit_price:    单价
        time:          时间戳（isoformat），缺省取当前时间
    """
    if time is None:
        time = datetime.now().isoformat()
    conn.execute(
        """
        INSERT INTO stock_transactions
            (material_code, type, qty, stock_before, stock_after,
             operator, project_id, remark, unit_price, time)
        VALUES (:material_code, :type, :qty, :stock_before, :stock_after,
                :operator, :project_id, :remark, :unit_price, :time)
        """,
        {
            "material_code": material_code,
            "type": ttype,
            "qty": qty,
            "stock_before": stock_before,
            "stock_after": stock_after,
            "operator": operator,
            "project_id": project_id,
            "remark": remark,
            "unit_price": unit_price,
            "time": time,
        },
    )
