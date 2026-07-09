"""
领域边界 dataclass — 客户/公司/银行/进度等
"""
from dataclasses import dataclass, field
from typing import List


@dataclass
class CustomerInfo:
    """农户/个人客户信息（户用模式）"""
    name: str = ""
    gender: str = "男"
    marriage: str = "已婚"
    birth_date: str = ""
    age: int = 0
    id_card: str = ""       # 身份证号
    id_number: str = ""     # 折号/手机号
    id_valid_start: str = ""
    id_valid_end: str = ""
    id_addr: str = ""       # 身份证地址


@dataclass
class CompanyInfo:
    """工商业单位信息"""
    company_name: str = ""
    business_license: str = ""
    legal_person: str = ""
    legal_phone: str = ""
    company_addr: str = ""


@dataclass
class BankInfo:
    """银行收益卡信息"""
    bank_card: str = ""
    bank_branch: str = ""


@dataclass
class ProjectProgress:
    """项目进度状态"""
    is_completed: bool = False
    is_progress: bool = False
    stages: List[str] = field(default_factory=lambda: [""] * 6)


@dataclass
class LoadConfig:
    """荷载参数"""
    day: float = 0
    month: float = 0
    rate: float = 70
    use: float = 0


@dataclass
class FileCategory:
    """文件分类"""
    name: str = ""
    paths: List[str] = field(default_factory=list)
