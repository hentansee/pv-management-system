# -*- coding: utf-8 -*-
"""
设备参数管理（pv_specs 表操作）
"""
import os
import json
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any

from db.pool import get_connection

logger = logging.getLogger(__name__)


def import_pv_specs_from_json() -> int:
    """从 JSON 文件导入设备参数到 pv_specs 表"""
    from config import PROJECT_ROOT
    json_dir = os.path.join(PROJECT_ROOT, 'config', 'data')
    total = 0
    now = datetime.now().isoformat()
    mappings = [
        ('pv_modules.json', 'pv_module'),
        ('inverters.json', 'inverter'),
    ]
    for filename, category in mappings:
        filepath = os.path.join(json_dir, filename)
        if not os.path.exists(filepath):
            continue
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                items = json.load(f)
        except Exception as e:
            logger.error(f"读取 {filename} 失败: {e}")
            continue
        with get_connection() as conn:
            for item in items:
                spec_id = item.get('code', '')
                if not spec_id:
                    continue
                brand = item.get('brand', '')
                model = item.get('model', '')
                params = {k: v for k, v in item.items() if k not in ('code', 'brand', 'model')}
                conn.execute('''
                    INSERT OR REPLACE INTO pv_specs (id, category, brand, model, params, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (spec_id, category, brand, model, json.dumps(params, ensure_ascii=False), now))
            conn.commit()
        total += len(items)
        logger.info(f"已导入 {len(items)} 条 {category} 数据到 pv_specs")
    return total


def _ensure_standard_specs():
    """确保标准设备规格存在（线缆/并网箱/防逆流等）"""
    now = datetime.now().isoformat()
    standard_specs = [
        ("DC-2.5mm2-CU", "dc_cable", "通用", "2.5mm²铜线直流电缆", '{"type":"直流电缆","material":"铜","section":"2.5mm²","ampacity":25,"voltage":1000}'),
        ("DC-4mm2-CU", "dc_cable", "通用", "4mm²铜线直流电缆", '{"type":"直流电缆","material":"铜","section":"4mm²","ampacity":35,"voltage":1000}'),
        ("DC-6mm2-CU", "dc_cable", "通用", "6mm²铜线直流电缆", '{"type":"直流电缆","material":"铜","section":"6mm²","ampacity":45,"voltage":1000}'),
        ("DC-10mm2-CU", "dc_cable", "通用", "10mm²铜线直流电缆", '{"type":"直流电缆","material":"铜","section":"10mm²","ampacity":60,"voltage":1000}'),
        ("DC-16mm2-CU", "dc_cable", "通用", "16mm²铜线直流电缆", '{"type":"直流电缆","material":"铜","section":"16mm²","ampacity":80,"voltage":1000}'),
        ("DC-25mm2-CU", "dc_cable", "通用", "25mm²铜线直流电缆", '{"type":"直流电缆","material":"铜","section":"25mm²","ampacity":105,"voltage":1000}'),
        ("DC-35mm2-CU", "dc_cable", "通用", "35mm²铜线直流电缆", '{"type":"直流电缆","material":"铜","section":"35mm²","ampacity":130,"voltage":1000}'),
        ("DC-50mm2-CU", "dc_cable", "通用", "50mm²铜线直流电缆", '{"type":"直流电缆","material":"铜","section":"50mm²","ampacity":160,"voltage":1000}'),
        ("AC-16mm2-AL", "ac_cable", "通用", "16mm²铝线交流电缆", '{"type":"交流电缆","material":"铝","section":"16mm²","ampacity":65,"voltage":800}'),
        ("AC-25mm2-AL", "ac_cable", "通用", "25mm²铝线交流电缆", '{"type":"交流电缆","material":"铝","section":"25mm²","ampacity":85,"voltage":800}'),
        ("AC-35mm2-AL", "ac_cable", "通用", "35mm²铝线交流电缆", '{"type":"交流电缆","material":"铝","section":"35mm²","ampacity":105,"voltage":800}'),
        ("AC-50mm2-AL", "ac_cable", "通用", "50mm²铝线交流电缆", '{"type":"交流电缆","material":"铝","section":"50mm²","ampacity":130,"voltage":800}'),
        ("AC-70mm2-AL", "ac_cable", "通用", "70mm²铝线交流电缆", '{"type":"交流电缆","material":"铝","section":"70mm²","ampacity":160,"voltage":800}'),
        ("AC-95mm2-AL", "ac_cable", "通用", "95mm²铝线交流电缆", '{"type":"交流电缆","material":"铝","section":"95mm²","ampacity":195,"voltage":800}'),
        ("AC-120mm2-AL", "ac_cable", "通用", "120mm²铝线交流电缆", '{"type":"交流电缆","material":"铝","section":"120mm²","ampacity":225,"voltage":800}'),
        ("AC-150mm2-AL", "ac_cable", "通用", "150mm²铝线交流电缆", '{"type":"交流电缆","material":"铝","section":"150mm²","ampacity":260,"voltage":800}'),
        ("AC-185mm2-AL", "ac_cable", "通用", "185mm²铝线交流电缆", '{"type":"交流电缆","material":"铝","section":"185mm²","ampacity":295,"voltage":800}'),
        ("AC-240mm2-AL", "ac_cable", "通用", "240mm²铝线交流电缆", '{"type":"交流电缆","material":"铝","section":"240mm²","ampacity":345,"voltage":800}'),
        ("AC-300mm2-AL", "ac_cable", "通用", "300mm²铝线交流电缆", '{"type":"交流电缆","material":"铝","section":"300mm²","ampacity":395,"voltage":800}'),
        ("AC-400mm2-AL", "ac_cable", "通用", "400mm²铝线交流电缆", '{"type":"交流电缆","material":"铝","section":"400mm²","ampacity":450,"voltage":800}'),
        ("BOX-16A", "box", "通用", "16A并网箱", '{"type":"并网箱","rated_current":"16A","rated_voltage":"220V","enclosure":"IP65"}'),
        ("BOX-32A", "box", "通用", "32A并网箱", '{"type":"并网箱","rated_current":"32A","rated_voltage":"220V","enclosure":"IP65"}'),
        ("BOX-63A", "box", "通用", "63A并网箱", '{"type":"并网箱","rated_current":"63A","rated_voltage":"380V","enclosure":"IP65"}'),
        ("BOX-100A", "box", "通用", "100A并网箱", '{"type":"并网箱","rated_current":"100A","rated_voltage":"380V","enclosure":"IP65"}'),
        ("BOX-160A", "box", "通用", "160A并网箱", '{"type":"并网箱","rated_current":"160A","rated_voltage":"380V","enclosure":"IP65"}'),
        ("BOX-200A", "box", "通用", "200A并网箱", '{"type":"并网箱","rated_current":"200A","rated_voltage":"380V","enclosure":"IP65"}'),
        ("ANTI-30kW", "anti", "通用", "30kW防逆流装置", '{"type":"防逆流装置","rated_power":"30kW","voltage":"380V","protection":"反孤岛保护"}'),
        ("ANTI-50kW", "anti", "通用", "50kW防逆流装置", '{"type":"防逆流装置","rated_power":"50kW","voltage":"380V","protection":"反孤岛保护"}'),
        ("ANTI-100kW", "anti", "通用", "100kW防逆流装置", '{"type":"防逆流装置","rated_power":"100kW","voltage":"380V","protection":"反孤岛保护"}'),
        ("STEEL-C80-1.5", "steel", "通用", "C型钢 80×40×1.5mm", '{"type":"C型钢","spec":"80×40×1.5mm","material":"热镀锌","length":"6m","unit_weight":"3.2kg/m"}'),
        ("STEEL-C80-2.0", "steel", "通用", "C型钢 80×40×2.0mm", '{"type":"C型钢","spec":"80×40×2.0mm","material":"热镀锌","length":"6m","unit_weight":"4.3kg/m"}'),
        ("STEEL-C100-2.0", "steel", "通用", "C型钢 100×50×2.0mm", '{"type":"C型钢","spec":"100×50×2.0mm","material":"热镀锌","length":"6m","unit_weight":"5.2kg/m"}'),
        ("STEEL-C100-2.5", "steel", "通用", "C型钢 100×50×2.5mm", '{"type":"C型钢","spec":"100×50×2.5mm","material":"热镀锌","length":"6m","unit_weight":"6.5kg/m"}'),
        ("STEEL-C120-2.5", "steel", "通用", "C型钢 120×60×2.5mm", '{"type":"C型钢","spec":"120×60×2.5mm","material":"热镀锌","length":"6m","unit_weight":"7.8kg/m"}'),
        ("STEEL-RAIL-40", "steel", "通用", "光伏导轨 40×40mm", '{"type":"光伏导轨","spec":"40×40mm","material":"铝合金6063-T5","length":"6m"}'),
        ("STEEL-RAIL-50", "steel", "通用", "光伏导轨 50×50mm", '{"type":"光伏导轨","spec":"50×50mm","material":"铝合金6063-T5","length":"6m"}'),
        ("STEEL-CLAMP-MID", "steel", "通用", "中压块 30-50mm", '{"type":"压块","spec":"适用30-50mm边框","material":"铝合金","package":"100套/箱"}'),
        ("STEEL-CLAMP-END", "steel", "通用", "边压块 30-50mm", '{"type":"压块","spec":"适用30-50mm边框","material":"铝合金","package":"100套/箱"}'),
        ("STEEL-BOLT-M10", "steel", "通用", "螺栓 M10×40 不锈钢", '{"type":"螺栓","spec":"M10×40","material":"304不锈钢","package":"100套/包"}'),
        ("STEEL-BOLT-M12", "steel", "通用", "螺栓 M12×50 不锈钢", '{"type":"螺栓","spec":"M12×50","material":"304不锈钢","package":"100套/包"}'),
        ("STEEL-CONNECTOR", "steel", "通用", "连接件 80型", '{"type":"连接件","spec":"适用80系列C型钢","material":"热镀锌"}'),
    ]
    try:
        with get_connection() as conn:
            for spec_id, category, brand, model, params_json in standard_specs:
                conn.execute('''
                    INSERT OR REPLACE INTO pv_specs (id, category, brand, model, params, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (spec_id, category, brand, model, params_json, now))
            conn.commit()
    except Exception as e:
        logger.warning(f"确保标准设备规格存在时出错: {e}")


def ensure_pv_specs_loaded():
    """确保设备参数表有数据"""
    with get_connection() as conn:
        count = conn.execute("SELECT COUNT(*) FROM pv_specs").fetchone()[0]
    if count == 0:
        n = import_pv_specs_from_json()
        logger.info(f"设备参数库初始化完成，共导入 {n} 条记录")
    else:
        logger.debug(f"设备参数库已就绪，现有 {count} 条记录")
    _ensure_standard_specs()


def get_pv_specs(category: str = "", brand: str = "",
                 min_power: int = 0, max_power: int = 9999,
                 keyword: str = "") -> List[Dict[str, Any]]:
    """查询设备参数"""
    ensure_pv_specs_loaded()
    conditions, params_list = [], []
    if category:
        conditions.append("category = ?")
        params_list.append(category)
    if brand:
        conditions.append("brand = ?")
        params_list.append(brand)
    if keyword:
        conditions.append("(id LIKE ? OR brand LIKE ? OR model LIKE ?)")
        kw = f"%{keyword}%"
        params_list.extend([kw, kw, kw])
    # 功率过滤直接写在 SQL 中，避免 Python 层全量拉取
    if min_power > 0 or max_power < 9999:
        # params 列存储 JSON，用 json_extract 提取 power 字段
        conditions.append(
            "CAST(json_extract(params, '$.power') AS INTEGER) BETWEEN ? AND ?"
        )
        params_list.extend([min_power, max_power])
    sql = "SELECT * FROM pv_specs"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY brand, model"
    try:
        with get_connection() as conn:
            rows = conn.execute(sql, params_list).fetchall()
            results = []
            for row in rows:
                item = {'id': row['id'], 'category': row['category'],
                        'brand': row['brand'], 'model': row['model'],
                        **json.loads(row['params'])}
                results.append(item)
            return results
    except Exception as e:
        logger.error(f"查询设备参数失败: {e}")
        return []


def get_pv_spec(spec_id: str) -> Optional[Dict[str, Any]]:
    """查询单个设备参数"""
    ensure_pv_specs_loaded()
    try:
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM pv_specs WHERE id = ?", (spec_id,)).fetchone()
            if row:
                return {'id': row['id'], 'category': row['category'],
                        'brand': row['brand'], 'model': row['model'],
                        **json.loads(row['params'])}
            return None
    except Exception as e:
        logger.error(f"查询设备参数失败: {e}")
        return None


def get_pv_brands(category: str = "pv_module") -> List[str]:
    """获取指定类别的品牌列表"""
    ensure_pv_specs_loaded()
    try:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT DISTINCT brand FROM pv_specs WHERE category = ? ORDER BY brand",
                (category,)
            ).fetchall()
            return [r['brand'] for r in rows]
    except Exception as e:
        logger.error(f"查询品牌列表失败: {e}")
        return []


def get_pv_models(category: str = "pv_module", brand: str = "") -> List[Dict[str, Any]]:
    """获取指定品牌和类别的型号列表"""
    ensure_pv_specs_loaded()
    try:
        with get_connection() as conn:
            if brand:
                rows = conn.execute(
                    "SELECT id, params FROM pv_specs WHERE category = ? AND brand = ? ORDER BY id",
                    (category, brand)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id, params FROM pv_specs WHERE category = ? ORDER BY id",
                    (category,)
                ).fetchall()
            return [{'id': r['id'], **json.loads(r['params'])} for r in rows]
    except Exception as e:
        logger.error(f"查询型号列表失败: {e}")
        return []
