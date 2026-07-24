"""
数据模型测试 — test_models.py

测试覆盖：
1. Project 创建与默认值
2. to_dict / from_dict 序列化/反序列化
3. TankanData 户用/工商业模式
4. DeviceData 设备配置
5. ProfitResult 收益结果模型
6. 旧数据向后兼容性
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import Project, TankanData, DeviceData, _make_default_site


# ====================== 1. Project 创建与默认值 ======================

class TestProjectCreation:
    """项目创建与默认值测试"""

    def test_create_minimal(self):
        """最简创建"""
        p = Project(name="测试项目")
        assert p.name == "测试项目"
        assert p.type == "户用光伏"
        assert p.mode == "全额上网"
        assert p.progress_info.is_completed is False
        assert p.kw == 0.0

    def test_create_with_all_fields(self):
        """完整字段创建"""
        p = Project(
            name="完整项目",
            type="工商业光伏",
            mode="自发自用+余电上网",
            kw=100.5,
            area=500.0,
            station_name="测试电站",
            station_addr="北京市朝阳区",
        )
        p.customer.name = "张三"
        assert p.name == "完整项目"
        assert p.type == "工商业光伏"
        assert p.kw == 100.5
        assert p.area == 500.0
        assert p.station_name == "测试电站"

    def test_default_progress_six_empty(self):
        """默认进度应为6个空字符串"""
        p = Project(name="测试")
        assert len(p.progress_info.stages) == 6
        assert p.progress_info.stages == [""] * 6

    def test_default_files_has_categories(self):
        """默认文件字典包含14个分类"""
        p = Project(name="测试")
        expected_categories = [
            "踏勘", "备案", "电网", "设计", "施工",
            "并网", "合同", "照片", "图纸", "验收",
            "身份证", "房产证", "发票", "证书"
        ]
        for cat in expected_categories:
            assert cat in p.files, f"缺少文件分类: {cat}"
        assert len(p.files) == 14


# ====================== 2. 序列化/反序列化 ======================

class TestProjectSerialization:
    """项目序列化测试"""

    def test_to_dict_roundtrip(self):
        """to_dict → from_dict 往返一致"""
        original = Project(
            name="往返测试",
            type="工商业光伏",
            kw=50.0,
            area=200.0,
            station_name="测试站",
        )
        # 修改子模型字段
        original.tankan.roof_type_detail = "彩钢瓦"
        original.device.pv_brand = "隆基"
        original.device.inv_list = [{"brand": "固德威", "model": "GW50K", "num": 2}]

        data = original.to_dict()
        restored = Project.from_dict(data)

        assert restored.name == original.name
        assert restored.type == original.type
        assert restored.kw == original.kw
        assert restored.tankan.roof_type_detail == "彩钢瓦"
        # 反序列化后 tankan 应仍是 TankanData 实例
        assert isinstance(restored.tankan, TankanData)
        assert isinstance(restored.device, DeviceData)

    def test_to_dict_includes_submodels(self):
        """to_dict 应包含嵌套子模型"""
        p = Project(name="子模型测试")
        p.tankan.survey_type = "工商业"
        p.tankan.sites = [_make_default_site("场地A"), _make_default_site("场地B")]
        p.device.pv_brand = "通威"
        p.device.inv_brand = "华为"

        data = p.to_dict()
        assert "tankan" in data
        assert "device" in data
        assert data["tankan"]["survey_type"] == "工商业"
        assert len(data["tankan"]["sites"]) == 2
        assert data["device"]["pv_brand"] == "通威"

    def test_from_dict_with_extra_fields(self):
        """反序列化时自动忽略多余字段"""
        data = {
            "name": "兼容测试",
            "type": "户用光伏",
            "extra_field_1": "忽略我",
            "extra_field_2": 12345,
        }
        p = Project.from_dict(data)
        assert p.name == "兼容测试"
        assert not hasattr(p, "extra_field_1")

    def test_from_dict_empty(self):
        """空字典反序列化应使用默认值"""
        data = {"name": "默认项目"}
        p = Project.from_dict(data)
        assert p.type == "户用光伏"
        assert p.mode == "全额上网"


# ====================== 3. 旧数据兼容性 ======================

class TestBackwardCompatibility:
    """旧数据向后兼容测试"""

    def test_from_dict_without_tankan(self):
        """无 tankan 字段的旧数据"""
        data = {"name": "旧项目"}
        p = Project.from_dict(data)
        assert isinstance(p.tankan, TankanData)
        assert p.tankan.survey_type == "户用"

    def test_from_dict_without_device(self):
        """无 device 字段的旧数据"""
        data = {"name": "旧设备项目"}
        p = Project.from_dict(data)
        assert isinstance(p.device, DeviceData)
        assert p.device.pv_brand == "通威"

    def test_from_dict_old_commercial_field(self):
        """旧的 commercial 字段 → 新的 sites 列表"""
        data = {
            "name": "旧工商业项目",
            "tankan": {
                "survey_type": "工商业",
                "commercial": {
                    "site_shape": "矩形",
                    "site_length": 20.0,
                    "site_width": 15.0,
                }
            }
        }
        p = Project.from_dict(data)
        assert len(p.tankan.sites) == 1
        assert p.tankan.sites[0].site_shape == "矩形"
        # 注意：site_length 是 sites[0] 中的字段，不是 TankanData 字段
        assert p.tankan.sites[0].site_length == 20.0
        assert p.tankan.sites[0].name == "场地1"

    def test_from_dict_old_empty_commercial(self):
        """旧的空 commercial 字段应生成默认场地"""
        data = {
            "name": "旧空工商业",
            "tankan": {
                "survey_type": "工商业",
                "commercial": {}
            }
        }
        p = Project.from_dict(data)
        assert len(p.tankan.sites) == 1
        assert p.tankan.sites[0].name == "场地1"

    def test_from_dict_missing_pay_fields(self):
        """旧数据缺少 pay_info / payments 字段"""
        data = {"name": "旧付款项目"}
        p = Project.from_dict(data)
        assert p.payments == []
        assert p.pay_info["proj_name"] == ""
        assert p.pay_info["panel_count"] == 0

    def test_from_dict_missing_inter_pay_fields(self):
        """旧数据缺少居间人付款字段"""
        data = {"name": "旧居间项目"}
        p = Project.from_dict(data)
        assert p.inter_payments == []
        assert p.inter_pay_info["name"] == ""
        assert p.inter_pay_info["unit_price"] == 0.0


# ====================== 4. TankanData 测试 ======================

class TestTankanData:
    """踏勘数据测试"""

    def test_default_is_residential(self):
        """默认为户用模式"""
        t = TankanData()
        assert t.survey_type == "户用"

    def test_default_sites_single(self):
        """默认1个场地"""
        t = TankanData()
        assert len(t.sites) == 1
        assert t.sites[0].name == "场地1"

    def test_commercial_with_multiple_sites(self):
        """工商业多场地"""
        t = TankanData(
            survey_type="工商业",
            sites=[_make_default_site("屋顶1"), _make_default_site("屋顶2"), _make_default_site("空地")]
        )
        assert len(t.sites) == 3
        assert t.sites[0].name == "屋顶1"
        assert t.sites[2].name == "空地"

    def test_site_default_values(self):
        """场地默认参数"""
        site = _make_default_site()
        assert site.site_shape == "矩形"
        assert site.site_length == 0.0
        assert site.site_gap == 0.5
        assert site.reserve_ratio == 10
        assert site.panel_power == 700


# ====================== 5. DeviceData 测试 ======================

class TestDeviceData:
    """设备配置测试"""

    def test_default_values(self):
        """默认值"""
        d = DeviceData()
        assert d.pv_brand == "通威"
        assert d.pv_num == 1
        assert d.inv_brand == "固德威"
        assert d.inv_num == 1
        assert d.inv_list == []

    def test_with_inverter_list(self):
        """多型号逆变器"""
        d = DeviceData(
            pv_brand="隆基",
            pv_num=20,
            inv_list=[
                {"brand": "华为", "model": "SUN2000", "num": 2},
                {"brand": "固德威", "model": "GW25K", "num": 1},
            ]
        )
        assert len(d.inv_list) == 2
        assert d.inv_list[0].brand == "华为"

    def test_with_ac_cable_list(self):
        """多型号交流线"""
        d = DeviceData(
            ac_cable_list=[
                {"spec": "YJV-3×25", "num": 100},
                {"spec": "YJV-3×16", "num": 50},
            ]
        )
        assert len(d.ac_cable_list) == 2


# ====================== 6. _make_default_site 测试 ======================

class TestMakeDefaultSite:
    """默认场地工厂函数测试"""

    def test_default_name(self):
        site = _make_default_site()
        assert site.name == "场地1"

    def test_custom_name(self):
        site = _make_default_site("南坡")
        assert site.name == "南坡"

    def test_contains_all_fields(self):
        """确保所有关键字段存在（dataclass 保证所有字段存在）"""
        site = _make_default_site()
        assert hasattr(site, 'name')
        assert hasattr(site, 'site_shape')
        assert hasattr(site, 'site_length')
        assert hasattr(site, 'site_width')
        assert hasattr(site, 'panel_model')
        assert hasattr(site, 'panel_length')
        assert hasattr(site, 'panel_width')
        assert hasattr(site, 'panel_power')
        assert hasattr(site, 'calc_panel_count')
        assert hasattr(site, 'calc_total_power')


# ====================== 7. 综合测试 ======================

class TestProjectFullCycle:
    """项目全生命周期测试"""

    def test_full_cycle(self):
        """创建 → 序列化 → 反序列化 → 修改 → 再序列化"""
        # 创建
        p = Project(name="全周期项目", type="户用光伏", kw=30.0)
        p.tankan.roof_type_detail = "混凝土"
        p.tankan.install_area = 150.0
        p.device.pv_brand = "天合光能"
        p.device.pv_num = 48
        p.progress_info.stages[0] = "已完成"

        # 序列化
        data = p.to_dict()
        assert data["tankan"]["roof_type_detail"] == "混凝土"

        # 反序列化
        restored = Project.from_dict(data)
        assert restored.name == "全周期项目"
        assert restored.tankan.roof_type_detail == "混凝土"
        assert restored.device.pv_brand == "天合光能"
        assert restored.device.pv_num == 48
        assert restored.progress_info.stages[0] == "已完成"

        # 修改
        restored.kw = 35.0
        restored.tankan.install_area = 180.0

        # 再序列化
        data2 = restored.to_dict()
        assert data2["kw"] == 35.0
        assert data2["tankan"]["install_area"] == 180.0

    def test_project_immutable_after_serialization(self):
        """反序列化得到的新对象不影响原始对象"""
        p1 = Project(name="原始", kw=10.0)
        data = p1.to_dict()
        p2 = Project.from_dict(data)
        p2.name = "副本"
        p2.kw = 20.0
        assert p1.name == "原始"
        assert p1.kw == 10.0
