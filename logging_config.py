import logging
import os
import sys
from datetime import datetime
from typing import Optional

LOG_LEVEL = logging.INFO
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

def Logger(name: str = "pv_system") -> "logging.Logger":
    """统一日志记录器工厂。

    返回按 *name* 缓存的标准 ``logging.Logger``（标准库单例语义）。
    不同 *name* 返回不同 logger，*name* 参数始终生效——修复旧版
    ``Logger`` 单例静默忽略首个调用之后的 *name* 的 bug。

    ``Logger()``（无参）等价于 ``logging.getLogger("pv_system")``，
    与历史行为一致；handler 由 :func:`setup_logging` 统一挂载。
    """
    return logging.getLogger(name)


def log_exception(func=None, *, default_return=None, suppress=False):
    """
    装饰器：捕获并记录函数中的异常。

    作为统一异常处理标准，所有可能抛出异常的模块方法都应使用此装饰器。

    用法:
        @log_exception                        # 记录 + 重新抛出
        @log_exception(suppress=True)         # 记录 + 返回 None 不抛
        @log_exception(default_return=[])     # 记录 + 返回 [] 不抛

    Args:
        func: 被装饰的函数
        default_return: 异常时的默认返回值（仅 suppress=True 时有效）
        suppress: True 时不重新抛出异常，而是返回 default_return
    """
    if func is None:
        return lambda f: log_exception(f, default_return=default_return, suppress=suppress)

    def wrapper(*args, **kwargs):
        logger = Logger()
        try:
            return func(*args, **kwargs)
        except Exception as e:
            import traceback
            error_msg = f"Exception in {func.__name__}: {str(e)}\n{traceback.format_exc()}"
            logger.error(error_msg)
            if suppress:
                return default_return
            raise
    return wrapper


def setup_logging():
    """初始化日志系统：为 pv_system 根 logger 挂载文件 + 控制台 handler（幂等）。

    原先 handler 在 Logger 单例首次实例化时挂载；改为工厂函数后，handler
    的挂载收口到此处（应用启动时由 launcher 调用一次），职责更清晰。
    """
    logger = logging.getLogger("pv_system")
    logger.setLevel(LOG_LEVEL)

    if logger.handlers:
        return

    os.makedirs("logs", exist_ok=True)

    file_handler = logging.FileHandler(
        f"logs/pv_system_{datetime.now().strftime('%Y%m%d')}.log",
        encoding="utf-8"
    )
    file_handler.setLevel(LOG_LEVEL)
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT, LOG_DATE_FORMAT))

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.WARNING)
    console_handler.setFormatter(logging.Formatter("%(levelname)s - %(message)s"))

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)


def log_operation(operation: str, details: Optional[str] = None):
    """记录操作日志"""
    logger = Logger()
    if details:
        logger.info(f"[{operation}] {details}")
    else:
        logger.info(f"[{operation}]")


def log_error(error_type: str, message: str, details: Optional[str] = None):
    """记录错误日志"""
    logger = Logger()
    if details:
        logger.error(f"[{error_type}] {message}\nDetails: {details}")
    else:
        logger.error(f"[{error_type}] {message}")