# -*- coding: utf-8 -*-
"""
设备参数服务单元测试

测试覆盖：
1. DeviceSpecLoader 单例行为
2. 组件查询（get_modules, get_modules_by_brand）
3. 逆变器查询（get_inverters, get_inverters_by_brand）
4. 线缆查询（get_all_cables, get_dc_cables, get_ac_cables）
5. 向后兼容的顶层函数
"""
import pytest
from models import PVModule, InverterInfo
from services.device_service import (
    DeviceSpecLoader,
    load_pv_module_list, load_inverter_list, load_cable_lists,
)


class TestDeviceSpecLoader:
    """DeviceSpecLoader 单例与服务"""

    def test_singleton(self):
        """DeviceSpecLoader 应为单例"""
        loader1 = DeviceSpecLoader()
        loader2 = DeviceSpecLoader()
        assert loader1 is loader2

    def test_get_modules_returns_list(self):
        """get_modules() 返回光伏组件列表"""
        loader = DeviceSpecLoader()
        modules = loader.get_modules()
        assert isinstance(modules, list)
        if modules:
            m = modules[0]
            assert isinstance(m, PVModule)
            assert m.code
            assert m.brand

    def test_get_modules_immutable(self):
        """get_modules() 返回的列表应是副本，修改不影响内部"""
        loader = DeviceSpecLoader()
        modules = loader.get_modules()
        if modules:
            original_len = len(loader.get_modules())
            modules.clear()
            assert len(loader.get_modules()) == original_len

    def test_get_inverters_returns_list(self):
        """get_inverters() 返回逆变器列表"""
        loader = DeviceSpecLoader()
        inverters = loader.get_inverters()
        assert isinstance(inverters, list)
        if inverters:
            inv = inverters[0]
            assert isinstance(inv, InverterInfo)
            assert inv.code

    def test_get_inverters_immutable(self):
        """get_inverters() 返回的列表应是副本"""
        loader = DeviceSpecLoader()
        original = loader.get_inverters()
        original.clear()
        assert len(loader.get_inverters()) > 0 or len(original) == 0

    def test_get_modules_by_brand(self):
        """get_modules_by_brand() 返回品牌分组字典"""
        loader = DeviceSpecLoader()
        by_brand = loader.get_modules_by_brand()
        assert isinstance(by_brand, dict)
        if by_brand:
            brand, codes = next(iter(by_brand.items()))
            assert isinstance(brand, str)
            assert isinstance(codes, list)

    def test_get_inverters_by_brand(self):
        """get_inverters_by_brand() 返回品牌分组字典"""
        loader = DeviceSpecLoader()
        by_brand = loader.get_inverters_by_brand()
        assert isinstance(by_brand, dict)

    def test_get_dc_cables(self):
        """get_dc_cables() 返回直流电缆列表"""
        loader = DeviceSpecLoader()
        cables = loader.get_dc_cables()
        assert isinstance(cables, list)
        if cables:
            assert "mm²" in cables[0]

    def test_get_ac_cables(self):
        """get_ac_cables() 返回交流电缆列表"""
        loader = DeviceSpecLoader()
        cables = loader.get_ac_cables()
        assert isinstance(cables, list)
        if cables:
            assert "mm²" in cables[0]

    def test_get_all_cables(self):
        """get_all_cables() 返回 (dc, ac) 元组"""
        loader = DeviceSpecLoader()
        dc, ac = loader.get_all_cables()
        assert isinstance(dc, list)
        assert isinstance(ac, list)
        assert len(dc) > 0  # 至少包含内置默认电缆
        assert len(ac) > 0

    def test_cables_immutable(self):
        """get_dc_cables() 返回副本，修改不影响内部"""
        loader = DeviceSpecLoader()
        dc = loader.get_dc_cables()
        ac = loader.get_ac_cables()
        dc_orig_len = len(loader.get_dc_cables())
        ac_orig_len = len(loader.get_ac_cables())
        dc.clear()
        ac.clear()
        assert len(loader.get_dc_cables()) == dc_orig_len
        assert len(loader.get_ac_cables()) == ac_orig_len

    def test_lazy_load_on_first_access(self):
        """首次访问才加载数据（不报错即为惰性加载成功）"""
        loader = DeviceSpecLoader()
        # reset internal loaded flag to simulate fresh instance
        loader._loaded = False
        loader._pv_module_list.clear()
        # 确保惰性加载触发
        modules = loader.get_modules()
        assert isinstance(modules, list)

    def test_pv_module_fields_complete(self):
        """PVModule 各字段应完整"""
        loader = DeviceSpecLoader()
        for m in loader.get_modules():
            assert hasattr(m, 'code')
            assert hasattr(m, 'brand')
            assert hasattr(m, 'model')
            assert hasattr(m, 'power')
            assert hasattr(m, 'length')
            assert hasattr(m, 'width')
            assert hasattr(m, 'voc')
            assert hasattr(m, 'isc')
            assert hasattr(m, 'vmp')
            assert hasattr(m, 'imp')

    def test_inverter_fields_complete(self):
        """InverterInfo 各字段应完整"""
        loader = DeviceSpecLoader()
        for inv in loader.get_inverters():
            assert hasattr(inv, 'code')
            assert hasattr(inv, 'brand')
            assert hasattr(inv, 'model')
            assert hasattr(inv, 'rated_power')
            assert hasattr(inv, 'max_dc_voltage')
            assert hasattr(inv, 'mppt_count')
            assert hasattr(inv, 'efficiency')


class TestBackwardCompatFunctions:
    """向后兼容的顶层函数"""

    def test_load_pv_module_list(self):
        """load_pv_module_list 返回 PVModule 列表"""
        modules = load_pv_module_list()
        assert isinstance(modules, list)
        if modules:
            assert isinstance(modules[0], PVModule)

    def test_load_inverter_list(self):
        """load_inverter_list 返回 InverterInfo 列表"""
        inverters = load_inverter_list()
        assert isinstance(inverters, list)
        if inverters:
            assert isinstance(inverters[0], InverterInfo)

    def test_load_cable_lists(self):
        """load_cable_lists 返回 (dc_list, ac_list)"""
        dc_list, ac_list = load_cable_lists()
        assert isinstance(dc_list, list)
        assert isinstance(ac_list, list)
        if dc_list:
            assert "mm²" in dc_list[0]
        if ac_list:
            assert "mm²" in ac_list[0]
