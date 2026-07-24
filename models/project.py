"""
项目核心模型 — 统一管理所有数据
"""
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, List

from models.domain import CustomerInfo, CompanyInfo, BankInfo, ProjectProgress
from models.tankan import TankanData, SiteData
from models.device import DeviceData
from models._migration import migrate_commercial_to_sites


@dataclass
class Project:
    """项目核心模型 — 领域 dataclass 组合"""

    name: str
    type: str = "户用光伏"
    mode: str = "全额上网"
    # 核心参数
    kw: float = 0.0
    trans: float = 0.0
    area: float = 0.0
    user: str = ""
    note: str = ""
    # 基础信息
    station_code: str = ""
    station_name: str = ""
    roof_type: str = ""
    station_addr: str = ""
    station_detail_addr: str = ""
    station_detail_text: str = ""
    # 项目信息
    proj_belong: str = ""
    proj_company: str = ""
    annual_rent: float = 0.0
    builder: str = ""
    general: str = ""
    # ── 领域对象 ──
    customer: CustomerInfo = field(default_factory=CustomerInfo)
    company: CompanyInfo = field(default_factory=CompanyInfo)
    bank: BankInfo = field(default_factory=BankInfo)
    progress_info: ProjectProgress = field(default_factory=ProjectProgress)
    # 子模型
    tankan: TankanData = field(default_factory=TankanData)
    device: DeviceData = field(default_factory=DeviceData)
    load: Dict[str, float] = field(default_factory=lambda: {"day": 0, "month": 0, "rate": 70, "use": 0})
    files: Dict[str, list] = field(default_factory=lambda: {
        "踏勘": [], "备案": [], "电网": [], "设计": [], "施工": [],
        "并网": [], "合同": [], "照片": [], "图纸": [], "验收": [],
        "身份证": [], "房产证": [], "发票": [], "证书": []
    })
    # ── DEPRECATED: 付款数据已迁移到 project_payments 独立表 ──
    # payments / inter_payments / misc_payments 只保留向前兼容，
    # 所有新代码应查询 db.project_payments.get_payments()。
    # 这三个字段在 to_dict 输出中将被跳过（始终为空列表）。
    payments: List[Dict] = field(default_factory=list)
    pay_info: Dict[str, Any] = field(default_factory=lambda: {
        "proj_name": "", "panel_count": 0, "unit_price": 0.0,
        "company": "", "tax_no": "", "bank": "", "bank_no": ""
    })
    # 居间人付款
    inter_payments: List[Dict] = field(default_factory=list)
    inter_pay_info: Dict[str, Any] = field(default_factory=lambda: {
        "name": "", "phone": "", "idcard": "", "bank": "", "bank_no": "",
        "unit_price": 0.0, "capacity": 0.0,
        "fee_mode": "按W计费", "panel_price": 0.0, "panel_count": 0,
    })
    # 杂项付款
    misc_payments: List[Dict] = field(default_factory=list)
    # 收益测算参数（profit_tab 填写：sun_hours/invest/maintain/project_years）
    # 声明为正式字段，to_dict/asdict 才能序列化，否则保存即丢失
    profit_data: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典（排除已迁移到独立表的付款 blob 字段）"""
        data = asdict(self)
        # 付款数据已迁移到 project_payments 独立表，跳过已废弃的 blob 字段
        data.pop("payments", None)
        data.pop("inter_payments", None)
        data.pop("misc_payments", None)
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Project":
        """从字典反序列化，兼容旧版扁平字段和领域对象两种格式"""
        # 提取并反序列化 tankan
        tankan_dict = data.pop("tankan", {})
        valid_tankan_fields = {f.name for f in TankanData.__dataclass_fields__.values()}
        tankan_filtered = {k: v for k, v in tankan_dict.items() if k in valid_tankan_fields}
        # 旧版 commercial → sites 迁移（遗留兼容）
        migrate_commercial_to_sites(tankan_dict, tankan_filtered)
        tankan_data = TankanData(**tankan_filtered)

        # 提取并反序列化 device
        device_dict = data.pop("device", {})
        valid_device_fields = {f.name for f in DeviceData.__dataclass_fields__.values()}
        device_filtered = {k: v for k, v in device_dict.items() if k in valid_device_fields}
        device_data = DeviceData(**device_filtered)

        # 兼容旧数据（无 payments 字段）—— 保留 pay_info/inter_pay_info meta 字段
        data.setdefault("pay_info", {
            "proj_name": "", "panel_count": 0, "unit_price": 0.0,
            "company": "", "tax_no": "", "bank": "", "bank_no": ""
        })
        data.setdefault("inter_pay_info", {
            "name": "", "phone": "", "idcard": "", "bank": "", "bank_no": "",
            "unit_price": 0.0, "capacity": 0.0
        })
        # payments/inter_payments/misc_payments 已迁移到 project_payments 独立表，
        # dataclass 默认值（空列表）会安全覆盖旧 JSON 中残留的值

        # 旧 JSON 中混合了扁平字段（user_name/gender/is_completed 等），
        # 新 Project 已删除这些字段，通过领域对象直接反序列化。
        # 如果只有扁平字段没有领域对象，手动构建领域对象。
        if "customer" not in data or not isinstance(data.get("customer"), dict):
            data["customer"] = {
                "name": data.pop("user_name", ""),
                "gender": data.pop("gender", "男"),
                "marriage": data.pop("marriage", "已婚"),
                "birth_date": data.pop("birth_date", ""),
                "age": data.pop("age", 0),
                "id_card": data.pop("id_card", ""),
                "id_number": data.pop("id_number", ""),
                "id_valid_start": data.pop("id_valid_start", ""),
                "id_valid_end": data.pop("id_valid_end", ""),
                "id_addr": data.pop("id_addr", ""),
            }
        if "company" not in data or not isinstance(data.get("company"), dict):
            data["company"] = {
                "company_name": data.pop("company_name", ""),
                "business_license": data.pop("business_license", ""),
                "legal_person": data.pop("legal_person", ""),
                "legal_phone": data.pop("legal_phone", ""),
                "company_addr": data.pop("company_addr", ""),
            }
        if "bank" not in data or not isinstance(data.get("bank"), dict):
            data["bank"] = {
                "bank_card": data.pop("bank_card", ""),
                "bank_branch": data.pop("bank_branch", ""),
            }
        if "progress_info" not in data or not isinstance(data.get("progress_info"), dict):
            data["progress_info"] = {
                "is_completed": data.pop("is_completed", False),
                "is_progress": data.pop("is_progress", False),
                "stages": data.pop("progress", [""] * 6),
            }

        # 将领域对象 dict 转为 dataclass 实例
        data["customer"] = CustomerInfo(**data.get("customer", {}))
        data["company"] = CompanyInfo(**data.get("company", {}))
        data["bank"] = BankInfo(**data.get("bank", {}))
        data["progress_info"] = ProjectProgress(**data.get("progress_info", {}))

        # 过滤 Project 本身不存在的多余字段
        valid_project_fields = {f.name for f in cls.__dataclass_fields__.values()}
        filtered_data = {k: v for k, v in data.items() if k in valid_project_fields}
        return cls(**filtered_data, tankan=tankan_data, device=device_data)
