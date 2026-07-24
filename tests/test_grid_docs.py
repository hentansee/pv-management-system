"""并网报批文档套打引擎测试 — 验证从光伏管理系统移植的 grid_docs 模块"""
import os
import tempfile

import openpyxl
import docx
import pytest

from models.project import Project
from models.device import DeviceData
from models.domain import CustomerInfo, BankInfo
from services import grid_docs


def _make_project() -> Project:
    p = Project(name="测试光伏项目")
    p.kw = 120.0
    p.station_addr = "河南省项城市某街道"
    p.station_code = "XM2026-001"
    p.proj_company = "项城市华江元新能源有限公司"
    p.customer = CustomerInfo(
        name="张三", id_card="412702199001010011", id_number="13800000000")
    p.bank = BankInfo(bank_card="6228480000000000000")
    p.device = DeviceData(pv_model="", pv_num=200, inv_model="", inv_num=1)
    return p


def test_build_project_doc_info_mapping():
    p = _make_project()
    info = grid_docs.build_project_doc_info(p)
    assert info["project_name"] == "测试光伏项目"
    assert info["capacity_kw"] == 120.0
    assert info["id_card"] == "412702199001010011"
    assert info["contact_person"] == "张三"
    assert info["contact_phone"] == "13800000000"
    assert info["bank_card"] == "6228480000000000000"
    assert info["address"] == "河南省项城市某街道"
    assert info["project_code"] == "XM2026-001"
    assert info["agent_name"] == "项城市华江元新能源有限公司"
    # 本系统暂未采集的字段应为空字符串（不崩溃）
    assert info["meter_no"] == ""
    assert info["generation_meter_no"] == ""


def test_generate_grid_docs_creates_three_files():
    p = _make_project()
    grid_docs.reset_spec_cache()
    with tempfile.TemporaryDirectory() as d:
        results = grid_docs.generate_grid_docs(p, d)
        assert set(results.keys()) == {"设备清单", "电网登记表", "调试交接"}
        for name, path in results.items():
            assert not str(path).startswith("[失败]"), f"{name} 失败: {path}"
            assert os.path.exists(path)

        # 验证 xlsx 结构有效
        wb1 = openpyxl.load_workbook(results["设备清单"])
        assert wb1.sheetnames[0] == "设备清单"
        wb2 = openpyxl.load_workbook(results["电网登记表"])
        assert wb2.sheetnames[0] == "电网登记表"

        # 验证 docx 结构有效（含参数表）
        doc = docx.Document(results["调试交接"])
        assert len(doc.tables) >= 1
        assert len(doc.tables[0].rows) > 1


def test_generate_grid_docs_partial():
    p = _make_project()
    grid_docs.reset_spec_cache()
    with tempfile.TemporaryDirectory() as d:
        results = grid_docs.generate_grid_docs(p, d, templates=["设备清单"])
        assert set(results.keys()) == {"设备清单"}
        assert os.path.exists(results["设备清单"])


def test_generate_grid_docs_with_device_models():
    """带设备型号时，应能从设备库查到参数并填充（不出现崩溃）"""
    p = _make_project()
    p.device.pv_model = "通威TWMND-660"
    p.device.inv_model = "固德威GW50K"
    grid_docs.reset_spec_cache()
    with tempfile.TemporaryDirectory() as d:
        results = grid_docs.generate_grid_docs(p, d)
        for name, path in results.items():
            assert not str(path).startswith("[失败]"), f"{name} 失败: {path}"
            assert os.path.exists(path)
