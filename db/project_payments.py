"""
付款记录独立存储模块 — 将 payments/inter_payments/misc_payments
从 projects.data JSON blob 抽离到独立表 project_payments，
支持按项目+类型独立 CRUD。
"""
import json
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional

from db.pool import get_connection
from db._error import _db_error_handler

logger = logging.getLogger(__name__)

# ── payment_type 常量 ──────────────────────────────────────────────
PAY_TYPE_ENGINEERING = "engineering"
PAY_TYPE_INTERMEDIARY = "intermediary"
PAY_TYPE_MISC = "misc"

# ── 列名映射：三种记录类型 → DB 列 ─────────────────────────────────
# engineering/intermediary 使用 batch_name/ratio/paid_amount
# misc 使用 expense_type/amount
_COMMON_COLS = ("pay_date", "remark")


def _now() -> str:
    return datetime.now().isoformat()


# ======================== 查询接口 ========================


@_db_error_handler(default_return=[])
def get_payments(project_id: str, payment_type: str) -> List[Dict[str, Any]]:
    """获取指定项目的某类付款记录，按 id 升序"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM project_payments "
            "WHERE project_id = ? AND payment_type = ? "
            "ORDER BY id ASC",
            (project_id, payment_type),
        )
        rows = cursor.fetchall()
        return [_row_to_dict(r) for r in rows]


@_db_error_handler(default_return=None)
def get_payment(payment_id: int) -> Optional[Dict[str, Any]]:
    """获取单条付款记录"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM project_payments WHERE id = ?", (payment_id,)
        )
        row = cursor.fetchone()
        return _row_to_dict(row) if row else None


def get_all_project_payments(project_id: str) -> Dict[str, List[Dict[str, Any]]]:
    """获取指定项目的所有类型付款记录（复用 get_payments 深模块）"""
    return {
        PAY_TYPE_ENGINEERING: get_payments(project_id, PAY_TYPE_ENGINEERING),
        PAY_TYPE_INTERMEDIARY: get_payments(project_id, PAY_TYPE_INTERMEDIARY),
        PAY_TYPE_MISC: get_payments(project_id, PAY_TYPE_MISC),
    }


# ======================== 写入接口 ========================


@_db_error_handler(default_return=None)
def add_payment(
    project_id: str,
    payment_type: str,
    record: Dict[str, Any],
) -> Optional[int]:
    """新增付款记录，返回新记录 id"""
    now = _now()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO project_payments
            (project_id, payment_type,
             batch_name, ratio, paid_amount,
             amount, expense_type,
             pay_date, remark, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                project_id,
                payment_type,
                record.get("batch_name", ""),
                record.get("ratio", 0),
                record.get("paid_amount", 0),
                record.get("amount", 0),
                record.get("expense_type", ""),
                record.get("pay_date", ""),
                record.get("remark", ""),
                now,
            ),
        )
        conn.commit()
        return cursor.lastrowid


@_db_error_handler(default_return=False)
def update_payment(payment_id: int, record: Dict[str, Any]) -> bool:
    """更新付款记录"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """UPDATE project_payments SET
            batch_name = ?, ratio = ?, paid_amount = ?,
            amount = ?, expense_type = ?,
            pay_date = ?, remark = ?
            WHERE id = ?""",
            (
                record.get("batch_name", ""),
                record.get("ratio", 0),
                record.get("paid_amount", 0),
                record.get("amount", 0),
                record.get("expense_type", ""),
                record.get("pay_date", ""),
                record.get("remark", ""),
                payment_id,
            ),
        )
        conn.commit()
        return cursor.rowcount > 0


@_db_error_handler(default_return=False)
def delete_payment(payment_id: int) -> bool:
    """删除单条付款记录"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM project_payments WHERE id = ?", (payment_id,)
        )
        conn.commit()
        return cursor.rowcount > 0


@_db_error_handler(default_return=False)
def delete_all_project_payments(project_id: str, payment_type: str) -> bool:
    """删除指定项目的某类全部付款记录"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM project_payments "
            "WHERE project_id = ? AND payment_type = ?",
            (project_id, payment_type),
        )
        conn.commit()
        return True


@_db_error_handler(default_return=False)
def save_payments_batch(
    project_id: str,
    payment_type: str,
    records: List[Dict[str, Any]],
) -> bool:
    """全量替换某类付款记录 — 删旧写新（原子事务）"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM project_payments "
            "WHERE project_id = ? AND payment_type = ?",
            (project_id, payment_type),
        )
        now = _now()
        for rec in records:
            cursor.execute(
                """INSERT INTO project_payments
                (project_id, payment_type,
                 batch_name, ratio, paid_amount,
                 amount, expense_type,
                 pay_date, remark, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    project_id,
                    payment_type,
                    rec.get("batch_name", ""),
                    rec.get("ratio", 0),
                    rec.get("paid_amount", 0),
                    rec.get("amount", 0),
                    rec.get("expense_type", ""),
                    rec.get("pay_date", ""),
                    rec.get("remark", ""),
                    now,
                ),
            )
        conn.commit()
        return True


# ======================== 数据迁移 ========================


def migrate_payments_from_project(
    project_id: str,
    project_data: Dict[str, Any],
) -> Dict[str, int]:
    """从旧 JSON blob 中提取付款记录写入独立表，返回 {type: count}"""
    counts: Dict[str, int] = {}
    mappings = [
        (PAY_TYPE_ENGINEERING, project_data.get("payments", [])),
        (PAY_TYPE_INTERMEDIARY, project_data.get("inter_payments", [])),
        (PAY_TYPE_MISC, project_data.get("misc_payments", [])),
    ]
    for ptype, records in mappings:
        if records:
            save_payments_batch(project_id, ptype, records)
            counts[ptype] = len(records)
    if counts:
        logger.info(
            f"迁移付款记录: project={project_id} "
            f"engineering={counts.get(PAY_TYPE_ENGINEERING, 0)} "
            f"intermediary={counts.get(PAY_TYPE_INTERMEDIARY, 0)} "
            f"misc={counts.get(PAY_TYPE_MISC, 0)}"
        )
    return counts


@_db_error_handler(default_return=False)
def has_migrated_payments(project_id: str) -> bool:
    """检查是否已迁移（任一类型有记录即视为已迁移）"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT 1 FROM project_payments WHERE project_id = ? LIMIT 1",
            (project_id,),
        )
        return cursor.fetchone() is not None


def migrate_all_project_payments() -> Dict[str, Dict[str, int]]:
    """一次性迁移所有历史项目的付款 blob 到独立表（按项目幂等）。

    在 db 初始化末尾调用，确保旧格式项目（含从 projects.json 导入的）
    付款记录在新 UI 中可见。

    幂等策略：已迁移（project_payments 中已有任一记录）的项目整体跳过，
    不会重复写入。返回 {project_id: {type: count}}，仅含本次实际迁移的项目。
    """
    from db.projects import list_projects, load_project

    results: Dict[str, Dict[str, int]] = {}
    for p in list_projects():
        pid = p["id"]
        if has_migrated_payments(pid):
            continue
        data = load_project(pid) or {}
        if any(
            data.get(k)
            for k in ("payments", "inter_payments", "misc_payments")
        ):
            counts = migrate_payments_from_project(pid, data)
            if counts:
                results[pid] = counts
    if results:
        logger.info(f"付款迁移完成: {len(results)} 个项目")
    return results


# ======================== 辅助函数 ========================


def _row_to_dict(row) -> Dict[str, Any]:
    """sqlite3.Row → dict（仅返回业务字段，不暴露 id/created_at）"""
    d = {
        "id": row["id"],
        "project_id": row["project_id"],
        "payment_type": row["payment_type"],
        "batch_name": row["batch_name"],
        "ratio": row["ratio"],
        "paid_amount": row["paid_amount"],
        "amount": row["amount"],
        "expense_type": row["expense_type"],
        "pay_date": row["pay_date"],
        "remark": row["remark"],
        "created_at": row["created_at"],
    }
    return d
