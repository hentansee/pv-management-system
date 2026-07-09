# -*- coding: utf-8 -*-
"""
ProjectService 单元测试
"""
import pytest
from services.project_service import ProjectService
from models import Project


class TestProjectService:
    """ProjectService 基础操作"""

    def test_init_with_real_db(self):
        """初始化时连接到现有数据库"""
        svc = ProjectService()
        assert hasattr(svc, 'projects')
        assert hasattr(svc, '_project_index')

    def test_add_project(self):
        """添加项目"""
        svc = ProjectService()
        old_count = len(svc.projects)

        project = svc.add_project("测试项目_临时")
        # 如果项目已存在（之前的测试运行），add_project 返回 None
        if project is None:
            # 清理后重试
            existing = svc.get_project_by_name("测试项目_临时")
            if existing:
                svc.delete_project(existing)
            project = svc.add_project("测试项目_临时")

        assert project is not None
        assert project.name == "测试项目_临时"
        assert isinstance(project, Project)

        # 清理
        svc.delete_project(project)

    def test_add_duplicate_project(self):
        """添加重复名称项目应返回 None"""
        svc = ProjectService()
        # 找一个已有项目名
        if svc.projects:
            name = svc.projects[0].name
            result = svc.add_project(name)
            assert result is None

    def test_find_projects(self):
        """按关键词搜索"""
        svc = ProjectService()
        # 创建一个测试项目
        project = svc.add_project("__TestSearch__")
        if project is None:
            project = svc.get_project_by_name("__TestSearch__")
            if project:
                svc.delete_project(project)
            project = svc.add_project("__TestSearch__")

        if project:
            results = svc.find_projects("TestSearch")
            assert len(results) >= 1
            assert any(p.name == "__TestSearch__" for p in results)
            svc.delete_project(project)

    def test_get_project_by_name(self):
        """按名称精确查找"""
        svc = ProjectService()
        project = svc.get_project_by_name("测试项目_临时")
        # 可能不存在，返回 None 也是有效行为
        if project:
            assert isinstance(project, Project)
            assert project.name == "测试项目_临时"

    def test_delete_nonexistent(self):
        """删除不存在的项目"""
        svc = ProjectService()
        fake_project = Project(name="__不存在__")
        result = svc.delete_project(fake_project)
        assert result is False

    def test_project_has_all_expected_fields(self):
        """新建项目应包含所有必需字段"""
        svc = ProjectService()
        project = svc.add_project("__测试字段__")
        if project is None:
            project = svc.get_project_by_name("__测试字段__")
            if project:
                svc.delete_project(project)
            project = svc.add_project("__测试字段__")

        if project:
            # 核心字段验证
            assert hasattr(project, 'name')
            assert hasattr(project, 'type')
            assert hasattr(project, 'mode')
            assert hasattr(project, 'is_completed')
            assert hasattr(project, 'is_progress')
            assert hasattr(project, 'tankan')
            assert hasattr(project, 'device')
            assert hasattr(project, 'payments')
            assert hasattr(project, 'inter_payments')

            to_dict = project.to_dict()
            assert isinstance(to_dict, dict)
            assert 'name' in to_dict

            # 从 dict 恢复
            restored = Project.from_dict(to_dict)
            assert restored.name == project.name

            svc.delete_project(project)

    def test_to_dict_contains_domain_objects(self):
        """to_dict() 应包含领域对象字段"""
        from models import CustomerInfo, CompanyInfo, BankInfo, ProjectProgress
        project = Project(name="__领域测试__")
        d = project.to_dict()
        assert 'customer' in d
        assert 'company' in d
        assert 'bank' in d
        assert 'progress_info' in d
        assert isinstance(d['customer'], dict)
        assert isinstance(d['company'], dict)
        assert isinstance(d['bank'], dict)
        assert isinstance(d['progress_info'], dict)

    def test_from_dict_with_domain_objects(self):
        """from_dict 应能读取领域对象格式的数据"""
        data = {
            "name": "__领域格式__",
            "customer": {"name": "张三", "gender": "男"},
            "company": {"company_name": "测试公司"},
            "bank": {"bank_card": "123456"},
            "progress_info": {"is_completed": False, "is_progress": True, "stages": ["已踏勘", "", "", "", "", ""]},
            "tankan": {"survey_type": "户用"},
            "device": {},
        }
        p = Project.from_dict(data)
        assert p.name == "__领域格式__"
        assert p.customer.name == "张三", f"expected 张三, got '{p.customer.name}'"
        assert p.customer.gender == "男"
        assert p.company.company_name == "测试公司"
        assert p.bank.bank_card == "123456"
        assert p.progress_info.is_progress is True
        assert p.progress_info.stages[0] == "已踏勘"

    def test_from_dict_with_flat_fields(self):
        """from_dict 应兼容旧版扁平字段格式"""
        data = {
            "name": "__扁平格式__",
            "user_name": "李四",
            "gender": "女",
            "company_name": "旧公司",
            "bank_card": "654321",
            "is_completed": True,
            "tankan": {},
            "device": {},
        }
        p = Project.from_dict(data)
        assert p.name == "__扁平格式__"
        assert p.customer.name == "李四"
        assert p.company.company_name == "旧公司"
        assert p.bank.bank_card == "654321"
        assert p.progress_info.is_completed is True

    def test_from_dict_empty_tankan_default_device(self):
        """空的 tankan/device 应生成默认实例"""
        data = {"name": "__空子模型__"}
        p = Project.from_dict(data)
        assert p.tankan.survey_type == "户用"
        assert p.device.pv_brand == "通威"

    # ──── 新增：静态数据查询方法 ────

    def test_get_materials_stats(self):
        """get_materials_stats 返回统计字典"""
        stats = ProjectService.get_materials_stats()
        assert isinstance(stats, dict)
        assert 'total_stock' in stats
        assert 'warn_count' in stats

    def test_get_project_path(self):
        """get_project_path 返回合法路径"""
        project = Project(name="测试项目路径")
        path = ProjectService().get_project_path(project)
        assert path.startswith("D:") or path.startswith("/")
        assert "测试项目路径" in path
