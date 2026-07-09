import logging
import os
import sys
from datetime import datetime
from typing import Optional

LOG_LEVEL = logging.INFO
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

class Logger:
    """统一日志记录器"""
    
    _instance = None
    
    def __new__(cls, name: str = "pv_system"):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init_logger(name)
        return cls._instance
    
    def _init_logger(self, name: str):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(LOG_LEVEL)
        
        if self.logger.handlers:
            return
        
        os.makedirs("logs", exist_ok=True)
        
        file_handler = logging.FileHandler(
            f"logs/pv_system_{datetime.now().strftime('%Y%m%d')}.log",
            encoding="utf-8"
        )
        file_handler.setLevel(LOG_LEVEL)
        file_formatter = logging.Formatter(LOG_FORMAT, LOG_DATE_FORMAT)
        file_handler.setFormatter(file_formatter)
        
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.WARNING)
        console_formatter = logging.Formatter("%(levelname)s - %(message)s")
        console_handler.setFormatter(console_formatter)
        
        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)
    
    def debug(self, message: str, *args, **kwargs):
        self.logger.debug(message, *args, **kwargs)
    
    def info(self, message: str, *args, **kwargs):
        self.logger.info(message, *args, **kwargs)
    
    def warning(self, message: str, *args, **kwargs):
        self.logger.warning(message, *args, **kwargs)
    
    def error(self, message: str, *args, **kwargs):
        self.logger.error(message, *args, **kwargs)
    
    def critical(self, message: str, *args, **kwargs):
        self.logger.critical(message, *args, **kwargs)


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
    """初始化日志系统"""
    Logger()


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