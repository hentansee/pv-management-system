"""
ProjectService 单元测试（v2: 使用 temp_db fixture 避免污染生产数据库）
"""
import pytest
from services.project_service import ProjectService
from models import Project


@pytest.fixture
def project_service(temp_db):
    """每次测试使用隔离的临时数据库"""
    return ProjectService()


class TestProjectService:
    """ProjectService 基础操作"""

    def test_init_with_real_db(self, project_service):
        """初始化时连接到数据库"""
        svc = project_service
        assert hasattr(svc, 'projects')
        assert hasattr(svc, '_project_index')

    def test_load_data_captures_db_error_without_crashing(self, temp_db, monkeypatch):
        """R2-A：DB 加载失败时 load_data 不崩溃，且 _load_error 记录失败信息。

        用于区分「真无数据」vs「加载失败」——DB 层 _db_error_handler 吞掉异常
        并返回默认值，本测试验证该失败能被 load_data 捕获到 _load_error，
        而非静默变成空列表让上层误判为空库。
        """
        import db
        from db._error import _db_error_handler

        @_db_error_handler(default_return=[])
        def _boom():
            raise RuntimeError("simulated DB down")

        monkeypatch.setattr(db, "list_projects_full", _boom)
        svc = ProjectService()
        assert svc.projects == []
        assert svc._load_error is not None
        assert "simulated DB down" in svc._load_error

    def test_add_project(self, project_service):
        """添加项目"""
        svc = project_service
        old_count = len(svc.projects)

        project = svc.add_project("测试项目_临时")
        assert project is not None
        assert project.name == "测试项目_临时"
        assert isinstance(project, Project)

        # 验证索引已更新
        assert svc.get_project_by_name("测试项目_临时") is project
        assert len(svc.projects) == old_count + 1

        # 清理
        svc.delete_project(project)

    def test_add_duplicate_project(self, project_service):
        """添加重复名称项目应返回 None"""
        svc = project_service
        svc.add_project("__重复测试__")
        result = svc.add_project("__重复测试__")
        assert result is None

    def test_find_projects(self, project_service):
        """按关键词搜索"""
        svc = project_service
        project = svc.add_project("__TestSearch__")
        assert project is not None

        results = svc.find_projects("TestSearch")
        assert len(results) >= 1
        assert any(p.name == "__TestSearch__" for p in results)

        svc.delete_project(project)

    def test_get_project_by_name(self, project_service):
        """按名称精确查找"""
        svc = project_service
        svc.add_project("__精确查找测试__")

        project = svc.get_project_by_name("__精确查找测试__")
        assert project is not None
        assert isinstance(project, Project)
        assert project.name == "__精确查找测试__"

    def test_delete_nonexistent(self):
        """删除不存在的项目（不依赖 DB）"""
        svc = ProjectService()
        fake_project = Project(name="__不存在__")
        result = svc.delete_project(fake_project)
        assert result is False

    def test_project_has_all_expected_fields(self, project_service):
        """新建项目应包含所有必需字段"""
        svc = project_service
        project = svc.add_project("__测试字段__")
        assert project is not None

        # 核心字段验证
        assert hasattr(project, 'name')
        assert hasattr(project, 'type')
        assert hasattr(project, 'mode')
        assert hasattr(project, 'progress_info')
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
        assert p.customer.name == "张三"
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

    def test_get_project_path(self):
        """get_project_path 返回合法路径（不依赖 DB）"""
        project = Project(name="测试项目路径")
        path = ProjectService().get_project_path(project)
        assert "测试项目路径" in path

    # ──── 备份与恢复 ────

    def test_manual_backup_creates_directory(self, project_service, tmp_path):
        """manual_backup 创建备份目录并包含数据库文件"""
        from config import BACKUP_PATH as real_backup
        import os, shutil

        # 临时劫持 BACKUP_PATH
        import config as cfg
        orig = cfg.BACKUP_PATH
        cfg.BACKUP_PATH = str(tmp_path / "backup_test")
        try:
            backup_dir = project_service.manual_backup()
            assert backup_dir is not None
            assert os.path.exists(backup_dir)

            # 检查是否包含备份文件
            files = os.listdir(backup_dir)
            assert any("pv_data.db" in f for f in files)
        finally:
            cfg.BACKUP_PATH = orig
            if backup_dir and os.path.exists(backup_dir):
                shutil.rmtree(backup_dir, ignore_errors=True)

    def test_backup_database_creates_dir(self, project_service, tmp_path):
        """backup_database 创建备份"""
        import os, shutil
        import config as cfg

        orig = cfg.BACKUP_PATH
        cfg.BACKUP_PATH = str(tmp_path / "backup_db")
        try:
            backup_dir = project_service.backup_database()
            assert backup_dir is not None
            assert os.path.exists(backup_dir)
        finally:
            cfg.BACKUP_PATH = orig
            if backup_dir and os.path.exists(backup_dir):
                shutil.rmtree(backup_dir, ignore_errors=True)

    def test_check_database_integrity(self, project_service):
        """check_database_integrity 返回 True"""
        assert project_service.check_database_integrity() is True

    def test_batch_export_projects(self, project_service, tmp_path):
        """batch_export_projects 导出项目到文件夹"""
        p = project_service.add_project("__导出测试__")
        assert p is not None
        export_dir = str(tmp_path / "export_test")
        import os
        os.makedirs(export_dir, exist_ok=True)

        count = project_service.batch_export_projects([p], export_dir)
        assert count == 1

        project_dir = os.path.join(export_dir, "__导出测试__")
        assert os.path.exists(os.path.join(project_dir, "project.json"))

