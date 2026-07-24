"""
pytest 共享配置 — conftest.py

为所有测试提供：
1. 项目根目录自动加入 sys.path
2. 共享 fixture：临时数据库、模拟项目对象
3. pytest 自定义 marker 注册
4. 慢测试标记（--runslow 控制）
"""

import sys
import os
import pytest

# 将项目根目录加入 sys.path，避免每个测试文件重复写 sys.path.insert
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)


def pytest_configure(config):
    """注册自定义 markers"""
    config.addinivalue_line(
        "markers",
        "slow: 标记慢测试（>1秒），默认跳过，用 --runslow 运行"
    )
    config.addinivalue_line(
        "markers",
        "pv_designer: 依赖已剥离的 pv_designer 模块的测试，默认跳过"
    )


def pytest_addoption(parser):
    """添加自定义命令行选项"""
    parser.addoption(
        "--runslow", action="store_true", default=False,
        help="运行标记为 slow 的测试"
    )


def pytest_collection_modifyitems(config, items):
    """根据命令行选项过滤测试"""
    run_slow = config.getoption("--runslow")
    skip_slow = pytest.mark.skip(reason="需要 --runslow 选项来运行")
    for item in items:
        if "slow" in item.keywords and not run_slow:
            item.add_marker(skip_slow)


# ====================== 共享 Fixtures ======================


@pytest.fixture
def project_root():
    """返回项目根目录路径"""
    return _PROJECT_ROOT


@pytest.fixture
def temp_db(tmp_path):
    """创建临时 SQLite 数据库，测试结束后自动清理"""
    import db.pool as _pool_module

    db_path = str(tmp_path / "test_pv_data.db")

    # 保存原始路径并覆盖
    orig_db_path = _pool_module.DB_PATH
    _pool_module.DB_PATH = db_path

    # 重置全局连接状态
    _pool_module._conn = None
    _pool_module._db_initialized = False

    # 同步清空会话级缓存（如 @cache 的 ProjectService.get_project_cost_data），
    # 避免上一测试以同名项目缓存的结果污染本测试的临时库
    from cache_manager import CacheManager
    CacheManager().clear()

    from db.pool import init_database
    init_database()

    yield db_path

    # 清理
    _pool_module.close_all()
    _pool_module._conn = None
    _pool_module._db_initialized = False
    _pool_module.DB_PATH = orig_db_path


@pytest.fixture
def sample_project():
    """创建一个示例 Project 对象"""
    from models import Project
    p = Project(
        name="测试项目",
        type="户用光伏",
        mode="全额上网",
        kw=50.0,
        area=100.0,
        station_name="测试电站",
        station_addr="测试地址",
    )
    return p


@pytest.fixture
def sample_commercial_project():
    """创建一个工商业项目，含多场地"""
    from models import Project, _make_default_site
    p = Project(
        name="工商业测试项目",
        type="工商业光伏",
        mode="自发自用+余电上网",
        kw=200.0,
        area=800.0,
        company_name="澄观新能源科技有限公司",
        business_license="91440101MA5XXXXXX",
        legal_person="李四",
    )
    p.tankan.survey_type = "工商业"
    p.tankan.sites = [
        _make_default_site("主厂房"),
        _make_default_site("仓库"),
    ]
    return p


@pytest.fixture
def mock_event_bus():
    """Mock EventBus 以避免 Qt 依赖"""
    from unittest.mock import MagicMock, patch
    with patch("event_bus.EventBus") as mock:
        mock_instance = MagicMock()
        mock.instance.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def sample_projects_list():
    """创建多个项目用于列表测试"""
    from models import Project
    return [
        Project(name="户用项目A", type="户用光伏", kw=30.0),
        Project(name="工商业项目B", type="工商业光伏", kw=200.0),
        Project(name="户用项目C", type="户用光伏", kw=50.0),
    ]


# ====================== QApplication Fixture ======================


@pytest.fixture(scope="function")
def qapp():
    """创建 QApplication 实例供 Qt 依赖测试使用，function scope 避免状态泄漏"""
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


@pytest.fixture
def no_message_box(monkeypatch):
    """Mock 消息弹窗，避免无 QApp 环境下弹框阻塞测试。
    需要此 fixture 的测试请显式标记：@pytest.mark.usefixtures("no_message_box")"""
    """全局 mock show_error_message / show_warning_message，
    避免无 QApp 环境下弹消息框阻塞测试。"""
    import utils
    monkeypatch.setattr(utils, "show_error_message", lambda *a, **kw: None)
    monkeypatch.setattr(utils, "show_warning_message", lambda *a, **kw: None)
    monkeypatch.setattr(utils, "show_success_message", lambda *a, **kw: None)
    monkeypatch.setattr(utils, "confirm_action", lambda *a, **kw: True)
