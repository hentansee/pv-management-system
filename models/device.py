"""
设备参数模型 — 光伏组件、逆变器、设备配置等
"""
from dataclasses import dataclass, field
from typing import List


@dataclass
class PVModule:
    """光伏组件参数"""
    code: str        # 完整型号代码
    brand: str       # 品牌
    model: str       # 型号
    power: int = 0   # 额定功率 W
    length: float = 0.0  # 长度 m
    width: float = 0.0   # 宽度 m
    voc: float = 0.0     # 开路电压 V
    isc: float = 0.0     # 短路电流 A
    vmp: float = 0.0     # 最大功率电压 V
    imp: float = 0.0     # 最大功率电流 A


@dataclass
class InverterInfo:
    """逆变器参数"""
    code: str
    brand: str
    model: str
    rated_power: float = 0.0     # KW
    max_dc_voltage: float = 0.0
    mppt_count: int = 0
    efficiency: float = 0.0


@dataclass
class InverterConfig:
    """逆变器型号配置"""
    brand: str = ""
    model: str = ""
    num: int = 1


@dataclass
class CableConfig:
    """线缆规格配置"""
    spec: str = ""
    num: int = 1


@dataclass
class DeviceItem:
    """统一设备清单条目（新版本主数据源）"""
    type: str = ""
    brand: str = ""
    model: str = ""
    qty: int = 1
    unit_price: float = 0.0
    total_price: float = 0.0
    location: str = ""


@dataclass
class DeviceData:
    """设备配置模型"""
    pv_brand: str = "通威"
    pv_model: str = ""
    pv_num: int = 1
    # 直流电缆
    zhiliu_kw: float = 0.0
    # 单逆变器字段（兼容旧数据）
    inv_brand: str = "固德威"
    inv_model: str = ""
    inv_num: int = 1
    # 多型号逆变器列表
    inv_list: List["InverterConfig"] = field(default_factory=list)
    dc_cable: str = ""
    dc_num: int = 1
    ac_cable: str = ""  # 单交流线字段（兼容旧数据）
    ac_num: int = 1
    # 多型号交流线列表
    ac_cable_list: List["CableConfig"] = field(default_factory=list)
    box: str = ""
    anti: str = ""
    # 统一设备列表（新版本主数据源）
    device_list: List["DeviceItem"] = field(default_factory=list)

    def __post_init__(self):
        """将 dict 类型的列表项转换为对应 dataclass（兼容旧 JSON 反序列化）"""
        self.inv_list = [_to_typed(item, InverterConfig) for item in self.inv_list]
        self.ac_cable_list = [_to_typed(item, CableConfig) for item in self.ac_cable_list]
        self.device_list = [_to_typed(item, DeviceItem) for item in self.device_list]


def _to_typed(item, cls):
    """将 dict 或 dataclass 转换为指定类型"""
    if isinstance(item, dict):
        valid = {k: v for k, v in item.items()
                 if k in cls.__dataclass_fields__}
        return cls(**valid)
    if isinstance(item, cls):
        return item
    return cls()
