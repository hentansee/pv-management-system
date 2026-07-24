"""
踏勘数据模型 — 户用/工商业双模式支持
"""
from dataclasses import dataclass, field
from typing import Dict, Any, List


@dataclass
class SiteData:
    """工商业场地数据（每个场地的参数与测算结果）"""
    name: str = "场地1"
    # 场地参数
    site_shape: str = "矩形"
    site_length: float = 0.0
    site_width: float = 0.0
    site_gap: float = 0.5
    reserve_ratio: int = 10
    # 梯形参数
    trap_top: float = 0.0
    trap_bottom: float = 0.0
    trap_height: float = 0.0
    # 四边形参数
    quad_top: float = 0.0
    quad_bottom: float = 0.0
    quad_left: float = 0.0
    quad_right: float = 0.0
    quad_diag_type: str = "左上-右下"
    quad_diag_len: float = 0.0
    # 自定义面积
    custom_area: float = 0.0
    equiv_length: float = 0.0
    equiv_width: float = 0.0
    # 组件参数
    panel_model: str = ""
    panel_length: float = 2.384
    panel_width: float = 1.303
    panel_power: int = 700
    # 逆变器参数（Phase 2：从光伏管理系统提取「选型联动」能力，目标此前 UI 无逆变器选择器）
    inverter_model: str = ""
    inverter_power: float = 0.0
    inverter_max_dc_voltage: float = 0.0
    inverter_mppt_count: int = 0
    inverter_efficiency: float = 0.0
    # 测算结果（自动计算）
    calc_panel_count: int = 0
    calc_total_power: float = 0.0
    # 排布图缓存字段（须是 dataclass 字段，否则 asdict 不序列化）
    _layout_rows: int = 0
    _layout_cols: int = 0
    _layout_actual_count: int = 0


def _make_default_site(name="场地1"):
    """创建默认场地数据"""
    return SiteData(name=name)


@dataclass
class TankanData:
    """踏勘数据模型（支持户用/工商业双模式，工商业支持多场地）"""
    # 通用字段
    survey_type: str = "户用"  # "户用" 或 "工商业"
    survey_note: str = ""

    # 户用字段（精简版）
    longitude: str = ""
    latitude: str = ""
    house_floor: str = ""
    house_height: float = 0.0
    house_span: float = 0.0
    build_time: str = ""
    house_age: int = 0
    grid_distance: float = 0.0
    neighbor_agree: str = "无异议"
    house_direction: str = "正南"
    have_obstacle: str = ""
    install_area: float = 0.0
    panel_count: int = 0
    panel_spec: str = ""
    install_power: float = 0.0
    # 户用组件/逆变器选型（接设备参数库，与工商模式一致）
    panel_model: str = ""
    panel_length: float = 0.0
    panel_width: float = 0.0
    panel_power: int = 0
    inverter_model: str = ""
    inverter_power: float = 0.0
    inverter_max_dc_voltage: float = 0.0
    inverter_mppt_count: int = 0
    inverter_efficiency: float = 0.0
    roof_type_detail: str = ""
    roof_panel_type: str = ""
    roof_length: float = 0.0
    roof_width: float = 0.0

    # 工商业字段（列表：支持多个场地）
    sites: List["SiteData"] = field(default_factory=lambda: [_make_default_site("场地1")])

    def __post_init__(self):
        """将 dict 类型的 site 转换为 SiteData（兼容旧 JSON 反序列化）"""
        converted = []
        for s in self.sites:
            if isinstance(s, dict):
                converted.append(SiteData(**{k: v for k, v in s.items()
                                              if k in SiteData.__dataclass_fields__}))
            elif isinstance(s, SiteData):
                converted.append(s)
            else:
                converted.append(_make_default_site("场地1"))
        self.sites = converted
