"""
项目核心模型 — 统一管理所有数据
"""
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, List

from models.domain import CustomerInfo, CompanyInfo, BankInfo, ProjectProgress
from models.tankan import TankanData, _make_default_site, SiteData
from models.device import DeviceData


@dataclass
class Project:
    """项目核心模型（统一管理所有数据）

    设计说明：
    - 旧版使用大量扁平字段直接映射到 UI 控件
    - 已引入领域 dataclass（customer/company/bank/progress_info）作为组合
    - 保留全部原有扁平字段以实现向后兼容，新代码应优先使用领域对象
    - to_dict() 输出包含两种格式，from_dict() 兼容读入两种格式
    """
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
    # ── 扁平字段（向后兼容，新代码推荐使用下方领域对象）──
    # 农户信息（户用模式）
    id_number: str = ""
    user_name: str = ""
    gender: str = "男"
    marriage: str = "已婚"
    birth_date: str = ""
    age: int = 0
    id_valid_start: str = ""
    id_card: str = ""
    id_valid_end: str = ""
    id_addr: str = ""
    # 工商业单位信息
    company_name: str = ""
    business_license: str = ""
    legal_person: str = ""
    legal_phone: str = ""
    company_addr: str = ""
    # 收益卡信息
    bank_card: str = ""
    bank_branch: str = ""
    # 进度
    is_completed: bool = False
    is_progress: bool = False
    progress: List = field(default_factory=lambda: [""] * 6)
    # ── 领域对象（新代码优先使用） ──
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
    # 工程付款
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

    def __post_init__(self):
        """初始化后将扁平字段同步到领域对象（如领域对象仍为默认值）"""
        self._sync_flat_to_domain()

    def _sync_flat_to_domain(self):
        """(已废弃) 将扁平字段同步到领域 dataclass

        仅在旧 JSON 数据无领域对象字段时执行，新保存的数据已包含领域对象。
        """
        if self.customer == CustomerInfo():
            self.customer = CustomerInfo(
                name=self.user_name,
                gender=self.gender,
                marriage=self.marriage,
                birth_date=self.birth_date,
                age=self.age,
                id_card=self.id_card,
                id_number=self.id_number,
                id_valid_start=self.id_valid_start,
                id_valid_end=self.id_valid_end,
                id_addr=self.id_addr,
            )
        if self.company == CompanyInfo():
            self.company = CompanyInfo(
                company_name=self.company_name,
                business_license=self.business_license,
                legal_person=self.legal_person,
                legal_phone=self.legal_phone,
                company_addr=self.company_addr,
            )
        if self.bank == BankInfo():
            self.bank = BankInfo(
                bank_card=self.bank_card,
                bank_branch=self.bank_branch,
            )
        if self.progress_info == ProjectProgress():
            self.progress_info = ProjectProgress(
                is_completed=self.is_completed,
                is_progress=self.is_progress,
                stages=self.progress[:],
            )

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典（支持JSON保存）"""
        data = asdict(self)
        data["tankan"] = asdict(self.tankan)
        data["device"] = asdict(self.device)
        data["customer"] = asdict(self.customer)
        data["company"] = asdict(self.company)
        data["bank"] = asdict(self.bank)
        data["progress_info"] = asdict(self.progress_info)
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Project":
        """从字典反序列化，兼容旧版扁平字段和新版领域对象两种格式"""
        # 提取并反序列化 tankan
        tankan_dict = data.pop("tankan", {})
        valid_tankan_fields = {f.name for f in TankanData.__dataclass_fields__.values()}
        tankan_filtered = {k: v for k, v in tankan_dict.items() if k in valid_tankan_fields}
        if tankan_dict.get("commercial") and "sites" not in tankan_filtered:
            old_commercial = tankan_dict["commercial"]
            if isinstance(old_commercial, dict) and old_commercial.get("site_shape"):
                old_commercial["name"] = "场地1"
                tankan_filtered["sites"] = [old_commercial]
            else:
                tankan_filtered["sites"] = [_make_default_site("场地1")]
        elif "sites" not in tankan_filtered:
            tankan_filtered["sites"] = [_make_default_site("场地1")]
        tankan_data = TankanData(**tankan_filtered)

        # 提取并反序列化 device
        device_dict = data.pop("device", {})
        valid_device_fields = {f.name for f in DeviceData.__dataclass_fields__.values()}
        device_filtered = {k: v for k, v in device_dict.items() if k in valid_device_fields}
        device_data = DeviceData(**device_filtered)

        # 兼容旧数据（无 pay_info / payments 字段）
        data.setdefault("payments", [])
        data.setdefault("pay_info", {
            "proj_name": "", "panel_count": 0, "unit_price": 0.0,
            "company": "", "tax_no": "", "bank": "", "bank_no": ""
        })
        data.setdefault("inter_payments", [])
        data.setdefault("inter_pay_info", {
            "name": "", "phone": "", "idcard": "", "bank": "", "bank_no": "",
            "unit_price": 0.0, "capacity": 0.0
        })
        data.setdefault("misc_payments", [])

        # 尝试从领域对象恢复（新版存储格式）
        if "customer" in data and isinstance(data["customer"], dict):
            c = data.pop("customer")
            data.setdefault("user_name", c.get("name", ""))
            for k, v in c.items():
                if k != "name":
                    data.setdefault(k, v)
        if "company" in data and isinstance(data["company"], dict):
            c = data.pop("company")
            for k, v in c.items():
                data.setdefault(k, v)
        if "bank" in data and isinstance(data["bank"], dict):
            b = data.pop("bank")
            for k, v in b.items():
                data.setdefault(k, v)
        if "progress_info" in data and isinstance(data["progress_info"], dict):
            p = data.pop("progress_info")
            if "stages" in p:
                data.setdefault("progress", p["stages"])
            data.setdefault("is_completed", p.get("is_completed", False))
            data.setdefault("is_progress", p.get("is_progress", False))

        # 过滤 Project 本身不存在的多余字段
        valid_project_fields = {f.name for f in cls.__dataclass_fields__.values()}
        filtered_data = {k: v for k, v in data.items() if k in valid_project_fields}
        return cls(**filtered_data, tankan=tankan_data, device=device_data)
