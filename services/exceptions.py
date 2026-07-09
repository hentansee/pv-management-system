"""
异常层次定义 — 按业务领域分类的系统异常

用法：
    from services.exceptions import ProjectError, DatabaseError
    raise ProjectError("项目不存在")

    try:
        ...
    except DatabaseError as e:
        logger.error(f"数据库操作失败: {e}")
"""


class PVSystemError(Exception):
    """系统基类异常"""
    def __init__(self, message: str, code: str = None):
        self.code = code
        super().__init__(message)


class ProjectError(PVSystemError):
    """项目相关异常"""
    pass


class TankanError(PVSystemError):
    """踏勘相关异常"""
    pass


class DeviceError(PVSystemError):
    """设备配置异常"""
    pass


class ProfitError(PVSystemError):
    """收益测算异常"""
    pass


class InventoryError(PVSystemError):
    """库存管理异常"""
    pass


class DatabaseError(PVSystemError):
    """数据库操作异常"""
    pass


class ExportError(PVSystemError):
    """导出报告异常"""
    pass


class ValidationError(PVSystemError):
    """数据验证异常"""
    pass


class FileError(PVSystemError):
    """文件操作异常"""
    pass


class BackupError(ProjectError):
    """备份恢复异常"""
    def __init__(self, message: str, cause: Exception = None):
        self.cause = cause
        super().__init__(message)
