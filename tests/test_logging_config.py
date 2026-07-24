"""
logging_config 测试 — 覆盖此前 0% 的模块。

重点：
- Logger 现在是工厂函数（返回 logging.getLogger(name)），不同 name 必须
  返回不同 logger，修复旧版单例静默忽略首个调用之后 name 的 bug。
- setup_logging 为 pv_system logger 挂载 handler，且幂等（不重复挂载）。
- log_exception 装饰器：默认重抛、suppress 时返回默认值。
"""

import logging
from unittest import mock

import logging_config


def test_logger_factory_returns_stdlib_logger():
    assert isinstance(logging_config.Logger("x"), logging.Logger)


def test_logger_factory_respects_name():
    """不同 name 返回不同底层 logger，且 name 真实生效（核心 bug 修复）。"""
    a = logging_config.Logger("module_a")
    b = logging_config.Logger("module_b")
    assert a is not b
    assert a.name == "module_a"
    assert b.name == "module_b"


def test_logger_factory_default_name_is_pv_system():
    """Logger() 无参保持历史行为：返回名为 pv_system 的 logger。"""
    assert logging_config.Logger().name == "pv_system"


def test_logger_factory_caches_by_name():
    """同名调用返回标准库缓存的同一实例。"""
    assert logging_config.Logger("same") is logging_config.Logger("same")


def test_setup_logging_attaches_handlers_idempotently(tmp_path):
    log_file = tmp_path / "pv_system_test.log"
    real_fh = logging.FileHandler

    def fake_fh(*_a, **_k):
        return real_fh(str(log_file), encoding="utf-8")

    with mock.patch.object(logging_config.logging, "FileHandler", fake_fh):
        with mock.patch.object(logging_config.os, "makedirs", lambda *_a, **_k: None):
            logging_config.setup_logging()
            after_first = len(logging.getLogger("pv_system").handlers)
            logging_config.setup_logging()  # 第二次必须幂等
            after_second = len(logging.getLogger("pv_system").handlers)

    # 清理，避免 handler 泄漏到其它测试
    for h in list(logging.getLogger("pv_system").handlers):
        logging.getLogger("pv_system").removeHandler(h)

    assert after_first >= 1
    assert after_first == after_second  # 幂等：不重复挂载


def test_log_exception_reraises_by_default():
    @logging_config.log_exception
    def boom():
        raise ValueError("boom")

    with __import__("pytest").raises(ValueError):
        boom()


def test_log_exception_suppress_returns_default():
    @logging_config.log_exception(suppress=True, default_return="fallback")
    def boom():
        raise ValueError("boom")

    assert boom() == "fallback"
