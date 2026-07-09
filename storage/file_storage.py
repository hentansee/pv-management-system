"""
文件存储管理 — 安全层

提供带扩展名校验和大小限制的文件操作封装，防止路径遍历和恶意文件上传。
所有函数在失败时抛出具体的异常子类，调用方可通过 try/except 区分错误类型。
"""
import os
import shutil
from typing import List, Optional

# 白名单：允许上传的文件扩展名
ALLOWED_EXTENSIONS = {
    # 图片
    'jpg', 'jpeg', 'png', 'gif', 'bmp', 'tif', 'tiff', 'webp', 'svg',
    # 文档
    'pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx',
    # 图纸
    'dwg', 'dxf',
    # 文本
    'txt', 'csv', 'json', 'xml',
    # 其他常见格式
    'zip', 'rar', '7z',
}

# 最大上传大小：50MB
MAX_UPLOAD_SIZE = 50 * 1024 * 1024


# ──── 异常类型 ────

class FileStorageError(Exception):
    """文件存储操作异常基类"""
    pass


class FileTypeError(FileStorageError):
    """文件类型不被允许（扩展名白名单拒绝）"""
    pass


class FileSizeError(FileStorageError):
    """文件大小超过限制"""
    pass


class PathTraversalError(FileStorageError):
    """路径遍历攻击检测"""
    pass


class SourceFileNotFoundError(FileStorageError):
    """源文件不存在"""
    pass


# ──── 公共函数 ────

def allowed_file(filename: str) -> bool:
    """检查文件扩展名是否在白名单中"""
    return (
        '.' in filename
        and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def safe_join(base_dir: str, *paths: str) -> Optional[str]:
    """安全拼接路径，防止路径遍历攻击"""
    joined = os.path.normpath(os.path.join(base_dir, *paths))
    if not joined.startswith(os.path.normpath(base_dir)):
        return None  # 路径遍历攻击
    return joined


def save_file(source_path: str, dest_dir: str, filename: str) -> str:
    """保存文件到目标目录（带校验）

    Args:
        source_path: 源文件路径
        dest_dir: 目标目录
        filename: 目标文件名

    Returns:
        保存后的完整路径

    Raises:
        SourceFileNotFoundError: 源文件不存在
        FileTypeError: 文件扩展名不被允许
        FileSizeError: 文件超过最大大小限制
        PathTraversalError: 检测到路径遍历攻击
        FileStorageError: 其他文件操作失败
    """
    try:
        if not os.path.isfile(source_path):
            raise SourceFileNotFoundError(f"源文件不存在: {source_path}")

        # 扩展名校验
        if not allowed_file(filename):
            raise FileTypeError(f"文件类型不被允许: {filename}")

        # 文件大小校验
        file_size = os.path.getsize(source_path)
        if file_size > MAX_UPLOAD_SIZE:
            raise FileSizeError(
                f"文件过大: {file_size} 字节 (最大允许 {MAX_UPLOAD_SIZE} 字节)")

        # 安全路径校验
        dest_path = safe_join(dest_dir, filename)
        if not dest_path:
            raise PathTraversalError(
                f"路径遍历检测: {os.path.join(dest_dir, filename)}")

        os.makedirs(dest_dir, exist_ok=True)
        shutil.copy2(source_path, dest_path)

        return dest_path
    except (FileStorageError):
        raise
    except (OSError, PermissionError) as e:
        import logging
        logging.getLogger(__name__).warning(f"保存文件失败 {filename}: {e}")
        raise FileStorageError(f"文件操作失败: {e}")


def delete_file(file_path: str) -> bool:
    """安全删除文件"""
    try:
        if os.path.isfile(file_path):
            os.remove(file_path)
            return True
        return False
    except (OSError, PermissionError) as e:
        import logging
        logging.getLogger(__name__).warning(f"删除文件失败 {file_path}: {e}")
        return False


def list_files(directory: str) -> List[str]:
    """列出目录下的所有文件名"""
    files = []
    try:
        if os.path.isdir(directory):
            for f in os.listdir(directory):
                full_path = os.path.join(directory, f)
                if os.path.isfile(full_path):
                    files.append(f)
    except (OSError, PermissionError) as e:
        import logging
        logging.getLogger(__name__).warning(f"列出文件失败 {directory}: {e}")
    return files


def get_file_size(file_path: str) -> Optional[int]:
    """获取文件大小（字节）"""
    try:
        if os.path.isfile(file_path):
            return os.path.getsize(file_path)
        return None
    except (OSError, PermissionError):
        return None
