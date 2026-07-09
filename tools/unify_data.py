#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
数据统一迁移脚本 v1.0
- 合并 inventory.db 和 pv_data.db 的库存数据
- 新建 materials / project_materials / stock_transactions 三张统一表
- 自动分类 + 自动关联 pv_specs
"""

import os
import sys
import sqlite3
import shutil
import json
from datetime import datetime
from collections import Counter

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

PV_DATA_PATH = os.path.join(PROJECT_ROOT, "pv_data.db")
INVENTORY_PATH = os.path.join(PROJECT_ROOT, "inventory.db")

# ====================== 分类规则 ======================

CATEGORY_RULES = [
    ("光伏组件", ["光伏板", "光伏组件", "组件", r"\d+w$", r"\d+W$", "通威", "正泰", "天合", "隆基", "晶科", "晶澳"]),
    ("逆变器", ["逆变器", "固德威", "华为", "阳光", "锦浪", "正泰", "爱士惟", "禾望", "古瑞瓦特", "三菱"]),
    ("直流线缆", ["铜线", "铜缆", "直流", "光伏线缆", "PV1-F"]),
    ("交流线缆", ["铝线", "铝缆", "交流", r"\d+\*\d+\+\d+\*\d+"]),
    ("钢材类", ["方管", "支架", "角铁", "C型钢", "导轨", "压块", "螺栓", "连接件", "柱底钢板", "圆钢管", "立柱"]),
    ("并网箱", ["并网箱", "并网柜"]),
    ("防逆流", ["防逆流", "防雷", "浪涌"]),
]


def classify_material(name, spec_str=""):
    """根据名称自动分类"""
    text = f"{name} {spec_str}".lower()
    for cat, keywords in CATEGORY_RULES:
        for kw in keywords:
            if kw.lower() in text:
                return cat
    return ""


# ====================== pv_specs 关联 ======================

def build_spec_index(conn):
    """从 pv_specs 构建 {品牌+型号→id} 的索引，用于模糊匹配"""
    index = {}
    rows = conn.execute("SELECT id, category, brand, model FROM pv_specs").fetchall()
    for r in rows:
        key = f"{r['brand']} {r['model']} {r['id']}".lower()
        index[key] = r['id']
    return index


def match_spec(name, spec_str, category, spec_index):
    """尝试将物料匹配到 pv_specs"""
    text = f"{name} {spec_str}".lower()
    candidates = []

    # 根据分类缩小范围
    cat_map = {
        "光伏组件": "pv_module", "逆变器": "inverter",
        "直流线缆": "dc_cable", "交流线缆": "ac_cable",
        "钢材类": "steel", "并网箱": "box", "防逆流": "anti",
    }
    target_cat = cat_map.get(category, "")

    for key, spec_id in spec_index.items():
        if target_cat and target_cat not in key:
            continue
        # 简单交集匹配：物料名中的每个词在 spec 中能找到
        score = 0
        for word in text.split():
            if len(word) >= 2 and word in key:
                score += 1
        if score >= 2:
            candidates.append((score, spec_id))

    if candidates:
        candidates.sort(reverse=True)
        return candidates[0][1]
    return None


# ====================== 主迁移逻辑 ======================

def run_migration():
    print("=" * 60)
    print("  数据统一迁移开始")
    print("=" * 60)

    # 连接两个数据库
    conn_inv = sqlite3.connect(INVENTORY_PATH)
    conn_inv.row_factory = sqlite3.Row
    conn_main = sqlite3.connect(PV_DATA_PATH)
    conn_main.row_factory = sqlite3.Row
    conn_main.execute("PRAGMA foreign_keys = OFF")
    now = datetime.now().isoformat()

    # 构建 spec 索引
    spec_index = build_spec_index(conn_main)
    print(f"\n📦 pv_specs 索引: {len(spec_index)} 条")

    # ── 1. 创建新表 ──
    print("\n── 第一步：创建新表 ──")

    conn_main.executescript("""
        CREATE TABLE IF NOT EXISTS materials (
            code          TEXT PRIMARY KEY,
            name          TEXT NOT NULL,
            spec          TEXT DEFAULT '',
            unit          TEXT DEFAULT '',
            stock         REAL DEFAULT 0,
            warning       REAL DEFAULT 0,
            category      TEXT DEFAULT '',
            unit_price    REAL DEFAULT 0,
            supplier      TEXT DEFAULT '',
            spec_code     TEXT DEFAULT NULL,
            updated_at    TEXT DEFAULT '',
            FOREIGN KEY (spec_code) REFERENCES pv_specs(id)
        );

        CREATE TABLE IF NOT EXISTS project_materials (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id    TEXT NOT NULL,
            material_code TEXT NOT NULL,
            name          TEXT DEFAULT '',
            spec          TEXT DEFAULT '',
            qty           REAL DEFAULT 0,
            unit          TEXT DEFAULT '',
            unit_price    REAL DEFAULT 0,
            total_price   REAL DEFAULT 0,
            location      TEXT DEFAULT '',
            created_at    TEXT DEFAULT '',
            FOREIGN KEY (material_code) REFERENCES materials(code)
        );

        CREATE TABLE IF NOT EXISTS stock_transactions (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            material_code TEXT NOT NULL,
            type          TEXT NOT NULL CHECK(type IN ('in', 'out', 'adjust')),
            qty           REAL NOT NULL,
            stock_before  REAL DEFAULT 0,
            stock_after   REAL DEFAULT 0,
            operator      TEXT DEFAULT '',
            project_id    TEXT DEFAULT '',
            remark        TEXT DEFAULT '',
            time          TEXT DEFAULT '',
            FOREIGN KEY (material_code) REFERENCES materials(code)
        );
    """)
    conn_main.commit()
    print("  ✅ materials 表创建完成")
    print("  ✅ project_materials 表创建完成")
    print("  ✅ stock_transactions 表创建完成")

    # ── 2. 迁移物料主数据 ──
    print("\n── 第二步：迁移物料主数据 ──")

    inv_rows = conn_inv.execute("SELECT * FROM inv_materials ORDER BY code").fetchall()
    stats = Counter()
    matched = 0
    unmatched_names = []

    for r in inv_rows:
        code = str(r['code']) if r['code'] is not None else f"auto_{r['code']}"
        name = r['name'] or ""
        spec = r['spec'] or ""
        unit = r['unit'] or ""
        stock = float(r['stock'] or 0)
        warning = float(r['warning'] or 0)
        old_cat = r['category'] or ""

        # 自动分类
        category = classify_material(name, spec)
        if not category and old_cat:
            # 直接用旧分类映射
            cat_map = {"线缆": "直流线缆", "主材": "钢材类"}
            category = cat_map.get(old_cat, old_cat)

        # 尝试关联 pv_specs
        spec_code = match_spec(name, spec, category, spec_index)
        if spec_code:
            matched += 1

        conn_main.execute("""
            INSERT OR REPLACE INTO materials
            (code, name, spec, unit, stock, warning, category, unit_price, supplier, spec_code, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 0, '', ?, ?)
        """, (code, name, spec, unit, stock, warning, category, spec_code, now))

        stats[category or "(未分类)"] += 1
        if not category:
            unmatched_names.append(f"{name} {spec}")

    conn_main.commit()
    print(f"  ✅ 迁移 {len(inv_rows)} 条物料")
    print(f"  🔗 成功关联 pv_specs: {matched} 条")
    print(f"\n  分类统计:")
    for cat, cnt in stats.most_common():
        print(f"    {cat:12s}  {cnt:>3d} 种")
    print(f"    {'合计':12s}  {sum(stats.values()):>3d} 种")

    if unmatched_names:
        print(f"\n  ⚠️ 未分类物料 ({len(unmatched_names)} 种):")
        for n in unmatched_names[:10]:
            print(f"    - {n}")
        if len(unmatched_names) > 10:
            print(f"    ... 还有 {len(unmatched_names)-10} 种")

    # ── 3. 迁移项目用料 ──
    print("\n── 第三步：迁移项目用料 ──")

    # 旧的 inventory 表字段错位: category=spec, quantity=unit, unit=stock, supplier=category
    old_inv = conn_main.execute(
        "SELECT id, project_id, name, category, quantity, unit, unit_price, supplier FROM inventory"
    ).fetchall()
    migrated_pm = 0

    for r in old_inv:
        name = r['name'] or ""
        spec = r['category'] or ""          # 旧表的 category 存的是规格
        qty_str = r['quantity'] or "0"       # 旧表的 quantity 存的是单位字符串
        unit = r['unit'] or "0"              # 旧表的 unit 存的是数量字符串
        unit_price = float(r['unit_price'] or 0)
        supplier = r['supplier'] or ""       # 旧表的 supplier 存的是分类

        # 解析数量和单位
        try:
            qty = float(unit)
        except ValueError:
            qty = 0.0
        real_unit = qty_str if qty_str.replace('.', '', 1).isdigit() == False else "个"

        # 尝试匹配到 materials
        material_code = None
        inv_code = conn_main.execute(
            "SELECT code FROM materials WHERE name=? AND spec=? LIMIT 1",
            (name, spec)
        ).fetchone()
        if inv_code:
            material_code = inv_code['code']

        project_id = r['project_id'] or ""
        total_price = round(qty * unit_price, 2)

        conn_main.execute("""
            INSERT INTO project_materials
            (project_id, material_code, name, spec, qty, unit, unit_price, total_price, location, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, '', ?)
        """, (project_id, material_code, name, spec, qty, real_unit, unit_price, total_price, now))
        migrated_pm += 1

    conn_main.commit()
    print(f"  ✅ 迁移 {migrated_pm} 条项目用料")

    # ── 4. 清理旧表 ──
    print("\n── 第四步：清理 ──")

    # 删除旧 inventory 表（数据已迁移），保留 projects/pv_specs
    conn_main.execute("DROP TABLE IF EXISTS inventory")
    conn_main.execute("DROP TABLE IF EXISTS inv_materials")
    conn_main.execute("DROP TABLE IF EXISTS inv_history")
    conn_main.commit()
    print("  ✅ 旧表 inventory/inv_materials/inv_history 已删除")
    print("  ✅ projects/pv_specs 保持不变")

    conn_inv.close()
    conn_main.close()

    # ── 5. 移除旧 inventory.db ──
    backup_path = INVENTORY_PATH + ".bak"
    shutil.move(INVENTORY_PATH, backup_path)
    print(f"\n  ✅ inventory.db 已移至 {backup_path}")

    print("\n" + "=" * 60)
    print("  🎉 数据统一迁移完成！")
    print("=" * 60)


if __name__ == "__main__":
    run_migration()
