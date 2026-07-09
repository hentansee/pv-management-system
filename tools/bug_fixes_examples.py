"""
光伏智云管理系统 BUG 修复示例代码

本文件提供了针对主要BUG的修复代码示例
"""

import ast
import json
import subprocess
import shutil
import sqlite3
import logging
from typing import Any, Dict, List
from PySide6.QtWidgets import QMessageBox

logger = logging.getLogger(__name__)

# ============================================================================
# 1. 安全漏洞修复 - eval/exec使用
# ============================================================================

def safe_eval_fix_example():
    """
    修复eval使用的安全漏洞
    原始代码可能使用eval解析用户输入，存在安全风险
    """
    
    # ❌ 危险用法 - 已替换为安全版本
    def dangerous_eval_usage(user_input: str) -> Any:
        """已修复：使用 ast.literal_eval 替代 eval"""
        # 原始代码使用 eval(user_input)，存在安全风险，已替换
        result = ast.literal_eval(user_input)
        return result
    
    # ✅ 安全用法 - 修复后
    def safe_eval_usage(user_input: str) -> Any:
        """安全：使用ast.literal_eval或json.loads"""
        try:
            # 方法1: 使用ast.literal_eval（只支持字面量）
            result = ast.literal_eval(user_input)
            return result
        except (ValueError, SyntaxError):
            try:
                # 方法2: 使用json.loads（只支持JSON格式）
                result = json.loads(user_input)
                return result
            except json.JSONDecodeError:
                # 方法3: 自定义解析逻辑
                return parse_safe_string(user_input)
    
    def parse_safe_string(s: str) -> Any:
        """安全解析字符串"""
        # 根据实际需求实现安全的解析逻辑
        if s.isdigit():
            return int(s)
        elif s.replace('.', '', 1).isdigit() and s.count('.') <= 1:
            return float(s)
        elif s.lower() in ['true', 'false']:
            return s.lower() == 'true'
        elif s.lower() == 'none':
            return None
        else:
            return s  # 保持为字符串

# ============================================================================
# 2. 命令注入修复 - os.system使用
# ============================================================================

def safe_command_execution_fix():
    """
    修复命令注入风险
    使用subprocess替代os.system
    """
    
    # ❌ 危险用法 - 修复前
    def dangerous_system_call(command: str):
        """危险：直接使用os.system"""
        import os
        os.system(command)  # 危险！命令可能被注入
        
    # ✅ 安全用法 - 修复后
    def safe_subprocess_call(command: str, *args):
        """安全：使用subprocess.run"""
        try:
            # 将命令和参数分开
            cmd_list = [command]
            if args:
                cmd_list.extend(args)
            
            # 使用shell=False（默认）防止命令注入
            result = subprocess.run(
                cmd_list,
                capture_output=True,
                text=True,
                timeout=30,  # 设置超时
                check=False  # 不自动抛出异常
            )
            
            if result.returncode == 0:
                return result.stdout
            else:
                logger.error(f"命令执行失败: {result.stderr}")
                return None
                
        except subprocess.TimeoutExpired:
            logger.error("命令执行超时")
            return None
        except FileNotFoundError:
            logger.error("命令不存在")
            return None
        except Exception as e:
            logger.error(f"命令执行异常: {e}")
            return None

# ============================================================================
# 3. 数据丢失风险修复 - 文件删除操作
# ============================================================================

def safe_file_deletion_fix():
    """
    修复文件删除操作的数据丢失风险
    添加确认机制和安全检查
    """
    
    # ❌ 危险用法 - 修复前
    def dangerous_delete_directory(path: str):
        """危险：直接删除目录"""
        import os
        if os.path.exists(path):
            shutil.rmtree(path)  # 危险！无确认机制
    
    # ✅ 安全用法 - 修复后
    def safe_delete_directory(path: str, parent_widget=None) -> bool:
        """安全：带确认的目录删除"""
        import os
        
        if not os.path.exists(path):
            logger.warning(f"目录不存在: {path}")
            return False
        
        # 1. 安全检查
        if is_system_path(path):
            logger.error(f"尝试删除系统路径: {path}")
            show_error_message(parent_widget, "安全错误", "不能删除系统路径")
            return False
        
        # 2. 计算目录大小
        try:
            dir_size = calculate_directory_size(path)
            file_count = count_files_in_directory(path)
        except Exception as e:
            logger.warning(f"无法计算目录信息: {e}")
            dir_size = 0
            file_count = 0
        
        # 3. 用户确认
        confirm_message = (
            f"确定要删除目录吗？\n\n"
            f"目录: {path}\n"
            f"文件数: {file_count} 个\n"
            f"大小: {format_file_size(dir_size)}\n\n"
            f"此操作不可恢复！"
        )
        
        from PySide6.QtWidgets import QMessageBox
        reply = QMessageBox.question(
            parent_widget,
            "确认删除",
            confirm_message,
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            try:
                # 4. 执行删除
                shutil.rmtree(path)
                logger.info(f"成功删除目录: {path}")
                show_success_message(parent_widget, "删除成功", f"已删除目录: {path}")
                return True
            except Exception as e:
                logger.error(f"删除目录失败: {e}")
                show_error_message(parent_widget, "删除失败", str(e))
                return False
        else:
            logger.info("用户取消删除操作")
            return False
    
    def is_system_path(path: str) -> bool:
        """检查是否为系统关键路径"""
        system_paths = [
            "C:\\Windows",
            "C:\\Program Files",
            "C:\\Program Files (x86)",
            "C:\\ProgramData",
            "C:\\Users\\Default"
        ]
        path_lower = os.path.abspath(path).lower()
        for sys_path in system_paths:
            if path_lower.startswith(sys_path.lower()):
                return True
        return False
    
    def calculate_directory_size(path: str) -> int:
        """计算目录大小（字节）"""
        total_size = 0
        for dirpath, dirnames, filenames in os.walk(path):
            for filename in filenames:
                filepath = os.path.join(dirpath, filename)
                if os.path.isfile(filepath):
                    total_size += os.path.getsize(filepath)
        return total_size
    
    def count_files_in_directory(path: str) -> int:
        """计算目录中的文件数量"""
        file_count = 0
        for _, _, filenames in os.walk(path):
            file_count += len(filenames)
        return file_count
    
    def format_file_size(size_bytes: int) -> str:
        """格式化文件大小"""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.2f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.2f} TB"

# ============================================================================
# 4. 数据库连接泄漏修复
# ============================================================================

def safe_database_connection_fix():
    """
    修复数据库连接泄漏问题
    使用上下文管理器确保连接正确关闭
    """
    
    # ❌ 危险用法 - 修复前
    def dangerous_db_query():
        """危险：连接可能未关闭"""
        conn = sqlite3.connect("inventory.db")
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM projects")
        results = cursor.fetchall()
        # ❌ 可能忘记关闭连接
        # conn.close()  # 容易被忘记
    
    # ✅ 安全用法 - 修复后
    def safe_db_query_1():
        """安全：使用with语句"""
        with sqlite3.connect("inventory.db") as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM projects")
            results = cursor.fetchall()
            # 连接自动关闭
    
    def safe_db_query_2() -> List[Dict]:
        """安全：使用上下文管理器类"""
        class DatabaseConnection:
            def __init__(self, db_path: str):
                self.db_path = db_path
                self.conn = None
                self.cursor = None
            
            def __enter__(self):
                self.conn = sqlite3.connect(self.db_path)
                self.conn.row_factory = sqlite3.Row
                self.cursor = self.conn.cursor()
                return self
            
            def __exit__(self, exc_type, exc_val, exc_tb):
                if self.cursor:
                    self.cursor.close()
                if self.conn:
                    if exc_type:
                        self.conn.rollback()
                    else:
                        self.conn.commit()
                    self.conn.close()
            
            def execute(self, query: str, params: tuple = ()) -> List[Dict]:
                """执行查询并返回结果"""
                self.cursor.execute(query, params)
                return [dict(row) for row in self.cursor.fetchall()]
        
        # 使用示例
        with DatabaseConnection("inventory.db") as db:
            projects = db.execute("SELECT * FROM projects WHERE status = ?", ("active",))
            return projects

# ============================================================================
# 5. SQL注入修复
# ============================================================================

def safe_sql_query_fix():
    """
    修复SQL注入风险
    使用参数化查询
    """
    
    # ❌ 危险用法 - 修复前
    def dangerous_sql_query(user_id: str):
        """危险：字符串拼接SQL"""
        conn = sqlite3.connect("inventory.db")
        cursor = conn.cursor()
        query = f"SELECT * FROM users WHERE id = '{user_id}'"  # 危险！
        cursor.execute(query)
        return cursor.fetchall()
    
    # ✅ 安全用法 - 修复后
    def safe_sql_query(user_id: str):
        """安全：参数化查询"""
        with sqlite3.connect("inventory.db") as conn:
            cursor = conn.cursor()
            # 使用?占位符
            query = "SELECT * FROM users WHERE id = ?"
            cursor.execute(query, (user_id,))  # 参数化查询
            return cursor.fetchall()
    
    def safe_sql_query_multiple(params: Dict[str, Any]):
        """安全：多个参数的查询"""
        with sqlite3.connect("inventory.db") as conn:
            cursor = conn.cursor()
            query = """
                SELECT * FROM projects 
                WHERE status = ? 
                AND created_at >= ?
                AND power_kw >= ?
            """
            cursor.execute(query, (
                params.get('status', 'active'),
                params.get('start_date', '2024-01-01'),
                params.get('min_power', 0)
            ))
            return [dict(row) for row in cursor.fetchall()]

# ============================================================================
# 6. 硬编码路径修复
# ============================================================================

def fix_hardcoded_paths():
    """
    修复硬编码路径问题
    使用相对路径和配置文件
    """
    
    # ❌ 危险用法 - 修复前
    HARDCODED_PATHS = {
        "data_dir": "D:\\代码项目库\\光伏智云管理系统\\data",
        "backup_dir": "C:\\Backup\\光伏项目",
        "config_file": "C:\\ProgramData\\光伏智云\\config.ini"
    }
    
    # ✅ 安全用法 - 修复后
    import os
    from pathlib import Path
    
    class Config:
        """配置管理类"""
        def __init__(self):
            self.project_root = Path(__file__).parent.parent
            self.data_dir = self.project_root / "data"
            self.backup_dir = self.project_root / "backups"
            self.config_file = self.project_root / "config" / "settings.ini"
            self.log_dir = self.project_root / "logs"
            
            # 确保目录存在
            self._ensure_directories()
        
        def _ensure_directories(self):
            """确保所有需要的目录都存在"""
            directories = [
                self.data_dir,
                self.backup_dir,
                self.config_file.parent,
                self.log_dir
            ]
            for directory in directories:
                directory.mkdir(parents=True, exist_ok=True)
        
        def get_relative_path(self, relative_path: str) -> Path:
            """获取相对路径"""
            return self.project_root / relative_path
        
        def get_user_data_path(self, username: str) -> Path:
            """获取用户数据路径"""
            return self.data_dir / "users" / username

# ============================================================================
# 7. 异常处理修复
# ============================================================================

def fix_exception_handling():
    """
    修复异常处理问题
    避免空的except语句
    """
    
    # ❌ 危险用法 - 修复前
    def bad_exception_handling():
        """危险：空的except语句"""
        try:
            result = risky_operation()
        except:  # 危险！捕获所有异常并静默忽略
            pass
    
    # ✅ 安全用法 - 修复后
    def good_exception_handling():
        """安全：具体的异常处理"""
        try:
            result = risky_operation()
            return result
        except ValueError as e:
            # 处理值错误
            logger.error(f"值错误: {e}")
            show_error_message("操作失败", f"输入值无效: {e}")
            return None
        except FileNotFoundError as e:
            # 处理文件不存在错误
            logger.error(f"文件不存在: {e}")
            show_error_message("文件错误", f"文件不存在: {e.filename}")
            return None
        except sqlite3.Error as e:
            # 处理数据库错误
            logger.error(f"数据库错误: {e}")
            show_error_message("数据库错误", f"数据库操作失败: {e}")
            return None
        except Exception as e:
            # 捕获其他异常，但记录日志
            logger.error(f"未知错误: {e}", exc_info=True)
            show_error_message("系统错误", f"发生未知错误: {e}")
            return None
        finally:
            # 清理资源
            cleanup_resources()

# ============================================================================
# 8. 魔法数字修复
# ============================================================================

def fix_magic_numbers():
    """
    修复魔法数字问题
    将数字常量定义为有意义的常量
    """
    
    # ❌ 危险用法 - 修复前
    def calculate_with_magic_numbers(power: float):
        """危险：使用魔法数字"""
        efficiency = power * 0.85  # 魔法数字0.85
        annual_hours = 1200  # 魔法数字1200
        return power * annual_hours * efficiency
    
    # ✅ 安全用法 - 修复后
    class SolarConstants:
        """光伏系统常量"""
        # 效率相关
        SYSTEM_EFFICIENCY = 0.85  # 系统效率
        INVERTER_EFFICIENCY = 0.98  # 逆变器效率
        DC_AC_RATIO = 1.2  # 容配比
        
        # 时间相关
        ANNUAL_SUN_HOURS = 1200  # 年等效利用小时数
        DAYS_PER_YEAR = 365
        HOURS_PER_DAY = 24
        
        # 财务相关
        ELECTRICITY_PRICE = 0.45  # 电价（元/kWh）
        MAINTENANCE_RATE = 0.01  # 运维费率
        DEGRADATION_RATE = 0.005  # 年衰减率
    
    def calculate_with_constants(power_kw: float) -> Dict[str, float]:
        """安全：使用常量"""
        constants = SolarConstants()
        
        # 年发电量计算
        annual_generation = (
            power_kw * 
            constants.ANNUAL_SUN_HOURS * 
            constants.SYSTEM_EFFICIENCY
        )
        
        # 年收益计算
        annual_income = annual_generation * constants.ELECTRICITY_PRICE
        
        return {
            "annual_generation_kwh": round(annual_generation, 2),
            "annual_income_yuan": round(annual_income, 2),
            "system_efficiency": constants.SYSTEM_EFFICIENCY
        }

# ============================================================================
# 辅助函数
# ============================================================================

def show_error_message(parent, title: str, message: str):
    """显示错误消息"""
    from PySide6.QtWidgets import QMessageBox
    QMessageBox.critical(parent, f"❌ {title}", message)

def show_success_message(parent, title: str, message: str):
    """显示成功消息"""
    from PySide6.QtWidgets import QMessageBox
    QMessageBox.information(parent, f"✅ {title}", message)

def show_warning_message(parent, title: str, message: str):
    """显示警告消息"""
    from PySide6.QtWidgets import QMessageBox
    QMessageBox.warning(parent, f"⚠️ {title}", message)

def risky_operation():
    """模拟有风险的操作"""
    import random
    if random.random() < 0.3:
        raise ValueError("随机值错误")
    return "操作成功"

def cleanup_resources():
    """清理资源"""
    pass

# ============================================================================
# 主函数 - 演示修复效果
# ============================================================================

def demonstrate_fixes():
    """演示所有修复"""
    print("=" * 60)
    print("光伏智云管理系统 BUG 修复演示")
    print("=" * 60)
    
    # 1. 演示安全eval修复
    print("\n1. 安全eval修复演示:")
    print("   原始: eval('1 + 1') -> 危险")
    print("   修复: ast.literal_eval('1 + 1') -> 安全")
    
    # 2. 演示安全命令执行
    print("\n2. 安全命令执行演示:")
    print("   原始: os.system('dir') -> 危险")
    print("   修复: subprocess.run(['dir'], shell=False) -> 安全")
    
    # 3. 演示安全文件删除
    print("\n3. 安全文件删除演示:")
    print("   原始: shutil.rmtree(path) -> 危险")
    print("   修复: safe_delete_directory(path) -> 带确认")
    
    # 4. 演示安全数据库操作
    print("\n4. 安全数据库操作演示:")
    print("   原始: conn = sqlite3.connect(); cursor = conn.cursor()")
    print("   修复: with sqlite3.connect() as conn: -> 自动关闭")
    
    # 5. 演示安全SQL查询
    print("\n5. 安全SQL查询演示:")
    print("   原始: f\"SELECT * FROM users WHERE id = '{user_id}'\"")
    print("   修复: \"SELECT * FROM users WHERE id = ?\" + (user_id,)")
    
    print("\n" + "=" * 60)
    print("所有修复演示完成")
    print("=" * 60)

if __name__ == "__main__":
    demonstrate_fixes()