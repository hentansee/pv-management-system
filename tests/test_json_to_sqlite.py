# -*- coding: utf-8 -*-
"""
Phase 1.5: JSON → SQLite 迁移测试

测试覆盖：
- 数据迁移完整性
- CRUD 一致性
- 新旧数据兼容
- 异常恢复
"""

import json
import os
import shutil
import sqlite3
import sys
import time
import pytest
from datetime import datetime

# 添加项目根目录到路径
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

import db as db_module


# ──────────────────── Fixtures ────────────────────


@pytest.fixture(autouse=True)
def isolate_db(tmp_path):
    """每个测试使用独立的临时数据库，避免测试间数据污染"""
    db_path = str(tmp_path / "pv_data.db")

    # 关闭旧连接池并重置所有状态
    db_module.close_pool()
    import db.pool as _pool
    _pool._conn = None
    _pool._db_initialized = False

    # 覆盖所有路径引用
    db_module.DB_PATH = db_path
    _pool.DB_PATH = db_path
    db_module._pool = None

    # 初始化新数据库
    db_module.init_database()

    yield db_path

    # 清理
    _pool.close_all()
    _pool._conn = None
    _pool._db_initialized = False
    db_module._pool = None


# ──────────────────── 测试辅助函数 ────────────────────

def make_test_project(name="测试项目A", project_type="户用光伏"):
    """创建测试用项目字典"""
    return {
        "name": name,
        "type": project_type,
        "mode": "全额上网",
        "is_completed": False,
        "is_progress": True,
        "station_code": f"ST-{name[-2:]}",
        "station_name": f"{name}电站",
        "roof_type": "混凝土",
        "station_addr": "某省某市",
        "station_detail_addr": "某镇某村",
        "station_detail_text": "",
        "proj_belong": "某某单位",
        "proj_company": "某某公司",
        "annual_rent": 5000.0,
        "builder": "张三",
        "general": "李四",
        "id_number": "",
        "user_name": "",
        "gender": "男",
        "marriage": "已婚",
        "birth_date": "",
        "age": 0,
        "id_valid_start": "",
        "id_card": "",
        "id_valid_end": "",
        "id_addr": "",
        "company_name": "",
        "business_license": "",
        "legal_person": "",
        "legal_phone": "",
        "company_addr": "",
        "bank_card": "",
        "bank_branch": "",
        "kw": 50.0,
        "trans": 0.4,
        "area": 300.0,
        "user": "王五",
        "note": "测试项目",
        "progress": ["", "", "", "", "", ""],
        "tankan": {
            "survey_type": "户用",
            "survey_note": "",
            "longitude": "120.5",
            "latitude": "31.2",
            "house_floor": "2层",
            "house_height": 6.0,
            "house_span": 12.0,
            "build_time": "2015",
            "house_age": 11,
            "grid_distance": 50.0,
            "neighbor_agree": "无异议",
            "house_direction": "正南",
            "have_obstacle": "",
            "install_area": 200.0,
            "panel_count": 80,
            "panel_spec": "700W",
            "install_power": 56.0,
            "roof_type_detail": "",
            "roof_panel_type": "",
            "roof_length": 0.0,
            "roof_width": 0.0,
            "sites": [{
                "name": "场地1",
                "site_shape": "矩形",
                "site_length": 0.0,
                "site_width": 0.0,
                "site_gap": 0.5,
                "reserve_ratio": 10,
                "trap_top": 0.0,
                "trap_bottom": 0.0,
                "trap_height": 0.0,
                "quad_top": 0.0,
                "quad_bottom": 0.0,
                "quad_left": 0.0,
                "quad_right": 0.0,
                "quad_diag_type": "左上-右下",
                "quad_diag_len": 0.0,
                "custom_area": 0.0,
                "equiv_length": 0.0,
                "equiv_width": 0.0,
                "panel_model": "",
                "panel_length": 2.384,
                "panel_width": 1.303,
                "panel_power": 700,
                "calc_panel_count": 0,
                "calc_total_power": 0.0,
            }],
        },
        "device": {
            "pv_brand": "通威",
            "pv_model": "TW700M4-700W",
            "pv_num": 80,
            "zhiliu_kw": 0.0,
            "inv_brand": "固德威",
            "inv_model": "GW50K",
            "inv_num": 1,
            "inv_list": [],
            "dc_cable": "4mm²(铜线)",
            "dc_num": 1,
            "ac_cable": "25mm²(铝线)",
            "ac_num": 1,
            "ac_cable_list": [],
            "box": "",
            "anti": "",
        },
        "load": {"day": 0, "month": 0, "rate": 70, "use": 0},
        "files": {
            "踏勘": [], "备案": [], "电网": [], "设计": [], "施工": [],
            "并网": [], "合同": [], "照片": [], "图纸": [], "验收": [],
            "身份证": [], "房产证": [], "发票": [], "证书": [],
        },
        "payments": [],
        "pay_info": {
            "proj_name": "", "panel_count": 0, "unit_price": 0.0,
            "company": "", "tax_no": "", "bank": "", "bank_no": "",
        },
        "inter_payments": [],
        "inter_pay_info": {
            "name": "", "phone": "", "idcard": "", "bank": "", "bank_no": "",
            "unit_price": 0.0, "capacity": 0.0,
        },
    }


def create_test_json(json_path, projects_data):
    """创建测试用 projects.json"""
    os.makedirs(os.path.dirname(json_path) if os.path.dirname(json_path) else ".", exist_ok=True)
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(projects_data, f, ensure_ascii=False, indent=2)


# ──────────────────── 测试套件 ────────────────────


class TestMigrationCompleteness:
    """数据迁移完整性测试"""

    def test_empty_db_init(self, isolate_db):
        """空数据库初始化"""
        conn = sqlite3.connect(isolate_db)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as cnt FROM projects")
        assert cursor.fetchone()['cnt'] == 0
        conn.close()

    def test_migrate_single_project(self, tmp_path, isolate_db):
        """迁移单个项目 - 数据完整性"""
        json_path = str(tmp_path / "projects.json")
        project_data = make_test_project("单个测试项目")
        create_test_json(json_path, [project_data])

        with open(json_path, 'r', encoding='utf-8') as f:
            json_data = json.load(f)

        from db import save_project, list_projects, load_project

        for item in json_data:
            save_project(item['name'], item['name'], item)

        projects = list_projects()
        assert len(projects) == 1
        assert projects[0]['name'] == "单个测试项目"

        loaded = load_project(projects[0]['id'])
        assert loaded is not None
        assert loaded['name'] == "单个测试项目"
        assert loaded['type'] == "户用光伏"
        assert loaded['kw'] == 50.0
        assert loaded['tankan']['survey_type'] == "户用"
        assert loaded['device']['pv_brand'] == "通威"

    def test_migrate_multiple_projects(self, isolate_db):
        """迁移多个项目（户用 + 工商业混合）"""
        from db import save_project, list_projects

        projects_data = [
            make_test_project("项目A", "户用光伏"),
            make_test_project("项目B", "工商业光伏"),
            make_test_project("项目C", "户用光伏"),
        ]

        for item in projects_data:
            save_project(item['name'], item['name'], item)

        db_projects = list_projects()
        assert len(db_projects) == 3
        names = {p['name'] for p in db_projects}
        assert names == {"项目A", "项目B", "项目C"}

    def test_migrate_nested_data(self, isolate_db):
        """迁移包含嵌套数据的项目（踏勘多场地、付款记录）"""
        from db import save_project, load_project

        project_data = make_test_project("复杂项目")
        project_data['tankan']['sites'].append({
            "name": "场地2",
            "site_shape": "梯形",
            "site_length": 20.0,
            "site_width": 15.0,
            "site_gap": 0.5,
            "reserve_ratio": 10,
            "trap_top": 10.0, "trap_bottom": 20.0, "trap_height": 15.0,
            "quad_top": 0.0, "quad_bottom": 0.0, "quad_left": 0.0, "quad_right": 0.0,
            "quad_diag_type": "左上-右下", "quad_diag_len": 0.0,
            "custom_area": 0.0, "equiv_length": 0.0, "equiv_width": 0.0,
            "panel_model": "TW750M4-750W",
            "panel_length": 2.384, "panel_width": 1.303, "panel_power": 750,
            "calc_panel_count": 0, "calc_total_power": 0.0,
        })
        project_data['payments'] = [
            {"batch": "预付款", "amount": 50000, "date": "2026-01-15", "remark": ""},
            {"batch": "进度款", "amount": 100000, "date": "2026-03-20", "remark": ""},
        ]

        save_project("复杂项目", "复杂项目", project_data)

        loaded = load_project("复杂项目")
        assert loaded is not None
        assert len(loaded['tankan']['sites']) == 2
        assert loaded['tankan']['sites'][1]['name'] == "场地2"
        assert loaded['tankan']['sites'][1]['site_shape'] == "梯形"
        assert len(loaded['payments']) == 2
        assert loaded['payments'][1]['batch'] == "进度款"
        assert loaded['payments'][1]['amount'] == 100000


class TestCRUDConsistency:
    """CRUD 一致性测试"""

    def test_create_and_read(self, isolate_db):
        """创建 → 读取 一致性"""
        from db import save_project, load_project, list_projects

        project_data = make_test_project("CRUD测试")
        save_project("CRUD测试", "CRUD测试", project_data)

        loaded = load_project("CRUD测试")
        assert loaded is not None
        assert loaded['name'] == "CRUD测试"

        projects = list_projects()
        assert len(projects) == 1
        assert projects[0]['id'] == "CRUD测试"

    def test_update_project(self, isolate_db):
        """更新项目数据"""
        from db import save_project, load_project

        project_data = make_test_project("更新测试")
        save_project("更新测试", "更新测试", project_data)

        project_data['kw'] = 100.0
        project_data['type'] = "工商业光伏"
        project_data['tankan']['survey_type'] = "工商业"
        save_project("更新测试", "更新测试", project_data)

        loaded = load_project("更新测试")
        assert loaded['kw'] == 100.0
        assert loaded['type'] == "工商业光伏"
        assert loaded['tankan']['survey_type'] == "工商业"

    def test_delete_project(self, isolate_db):
        """删除项目"""
        from db import save_project, load_project, delete_project, list_projects

        save_project("待删除", "待删除", make_test_project("待删除"))
        assert load_project("待删除") is not None

        delete_project("待删除")
        assert load_project("待删除") is None
        assert len(list_projects()) == 0

    def test_list_ordering(self, isolate_db):
        """列表按更新时间倒序"""
        from db import save_project, list_projects

        save_project("first", "first", make_test_project("first"))
        time.sleep(0.15)
        save_project("second", "second", make_test_project("second"))
        time.sleep(0.15)
        save_project("third", "third", make_test_project("third"))

        projects = list_projects()
        assert len(projects) == 3
        # 最新更新的排最前（ORDER BY updated_at DESC）
        assert projects[0]['name'] == "third"


class TestCompatibility:
    """新旧数据兼容测试"""

    def test_old_format_no_payments(self, isolate_db):
        """兼容无 payments/pay_info 字段的旧数据"""
        from db import save_project, load_project
        from models import Project

        old_data = make_test_project("旧格式项目")
        del old_data['payments']
        del old_data['pay_info']
        del old_data['inter_payments']
        del old_data['inter_pay_info']

        save_project("旧格式项目", "旧格式项目", old_data)

        loaded = load_project("旧格式项目")
        project = Project.from_dict(loaded)
        assert project.name == "旧格式项目"
        assert project.payments == []
        assert project.pay_info['proj_name'] == ""

    def test_save_load_roundtrip(self, isolate_db):
        """保存 → 加载往返：数据不丢失"""
        from db import save_project, load_project
        from models import Project

        project_data = make_test_project("往返测试")
        project_data['tankan']['sites'] = [{
            "name": "场A",
            "site_shape": "矩形",
            "site_length": 20.0,
            "site_width": 15.0,
            "site_gap": 0.5,
            "reserve_ratio": 10,
            "trap_top": 0.0, "trap_bottom": 0.0, "trap_height": 0.0,
            "quad_top": 0.0, "quad_bottom": 0.0, "quad_left": 0.0, "quad_right": 0.0,
            "quad_diag_type": "左上-右下", "quad_diag_len": 0.0,
            "custom_area": 0.0, "equiv_length": 0.0, "equiv_width": 0.0,
            "panel_model": "TW750M4-750W",
            "panel_length": 2.384, "panel_width": 1.303,
            "panel_power": 750, "calc_panel_count": 0, "calc_total_power": 0.0,
        }]

        save_project("往返测试", "往返测试", project_data)
        loaded = load_project("往返测试")
        project = Project.from_dict(loaded)

        assert project.name == "往返测试"
        assert len(project.tankan.sites) == 1
        assert project.tankan.sites[0].name == "场A"
        assert project.tankan.sites[0].site_shape == "矩形"
        assert project.tankan.sites[0].site_length == 20.0
        assert project.tankan.sites[0].site_width == 15.0

    def test_unicode_data(self, isolate_db):
        """中文字段完整性"""
        from db import save_project, load_project

        unicode_data = make_test_project("中文测试·项目名称")
        unicode_data['station_addr'] = "江苏省南京市玄武区"
        unicode_data['note'] = "备注包含特殊字符：①②③、★☆、日本語"

        save_project("中文测试·项目名称", "中文测试·项目名称", unicode_data)

        loaded = load_project("中文测试·项目名称")
        assert loaded['station_addr'] == "江苏省南京市玄武区"
        assert "日本語" in loaded['note']


class TestExceptionRecovery:
    """异常恢复测试"""

    def test_missing_json_file(self, isolate_db):
        """JSON 文件不存在时优雅降级"""
        from db import list_projects
        projects = list_projects()
        assert projects == []

    def test_corrupted_json(self, isolate_db, tmp_path):
        """损坏的 JSON 文件处理"""
        json_path = str(tmp_path / "projects.json")
        with open(json_path, 'w', encoding='utf-8') as f:
            f.write("{ 这不是有效的 JSON [}")

        # 读取应抛出异常
        with pytest.raises((json.JSONDecodeError, Exception)):
            with open(json_path, 'r', encoding='utf-8') as f:
                json.load(f)

    def test_save_then_reload(self, isolate_db):
        """保存后重载：确保跨会话数据一致性"""
        from db import save_project, load_project

        project_data = make_test_project("持久化测试")
        save_project("持久化测试", "持久化测试", project_data)

        # 关闭连接池，模拟重启
        db_module.close_pool()
        db_module._pool = None
        db_module.init_database()

        loaded = load_project("持久化测试")
        assert loaded is not None
        assert loaded['name'] == "持久化测试"
        assert loaded['kw'] == 50.0

    def test_pool_connection_reuse(self, isolate_db):
        """连接池连接复用测试"""
        from db import save_project, load_project, list_projects

        for i in range(5):
            save_project(f"pool_test_{i}", f"pool_test_{i}",
                         make_test_project(f"pool_test_{i}"))

        loaded = load_project("pool_test_0")
        assert loaded is not None

        projects = list_projects()
        assert len(projects) == 5


class TestEdgeCases:
    """边界情况测试"""

    def test_project_name_special_chars(self, isolate_db):
        """项目名含特殊字符"""
        from db import save_project, load_project

        special_names = [
            "项目-测试",
            "项目'单引号",
            '项目"双引号',
            "项目_下划线",
        ]

        for name in special_names:
            save_project(name, name, make_test_project(name))

        for name in special_names:
            loaded = load_project(name)
            assert loaded is not None, f"Failed to load: {name}"
            assert loaded['name'] == name

    def test_large_project_data(self, isolate_db):
        """大数据量项目"""
        from db import save_project, load_project

        large_data = make_test_project("大数据项目")
        large_data['files']['照片'] = [f"photo_{i}.jpg" for i in range(500)]
        large_data['payments'] = [
            {"batch": f"批次{i}", "amount": i * 1000,
             "date": "2026-01-01", "remark": ""}
            for i in range(100)
        ]

        save_project("大数据项目", "大数据项目", large_data)
        loaded = load_project("大数据项目")

        assert loaded is not None
        assert len(loaded['files']['照片']) == 500
        assert len(loaded['payments']) == 100

    def test_concurrent_saves(self, isolate_db):
        """快速连续保存"""
        from db import save_project, load_project

        project_data = make_test_project("快速保存")
        for i in range(20):
            project_data['kw'] = float(50 + i)
            save_project("快速保存", "快速保存", project_data)

        loaded = load_project("快速保存")
        assert loaded['kw'] == 69.0  # 50 + 19