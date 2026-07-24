import os
from dataclasses import dataclass

# __file__ 是 config/__init__.py，上两级是项目根目录
_PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(_PROJECT_DIR)
ROOT_PATH = os.path.join(PROJECT_ROOT, "光伏项目库")
DATA_FILE = "projects.json"
BACKUP_PATH = os.path.join(PROJECT_ROOT, "备份")
DB_NAME = "pv_data.db"
INVENTORY_DB_NAME = "inventory.db"


def get_style_sheet():
    """从styles目录读取样式表"""
    style_file = os.path.join(PROJECT_ROOT, "styles", "style.qss")
    try:
        with open(style_file, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        from logging_config import Logger
        Logger().warning(f"读取样式表失败: {e}")
        return ""


STYLE_SHEET = get_style_sheet()

# 暗色主题已移除（不需要）


# 项目阶段已统一到看板 7 阶段（services/kanban_engine.STAGES），
# 此处不再单独定义，避免双来源漂移。project_tab 直接
# `from services.kanban_engine import STAGES`，与看板/概览共用单一事实来源。


TANKAN_PHOTO_TIPS = """
• 房屋整体照片：在院中，使用全景相机拍摄，将拟安装光伏的房屋立面拍摄完整
• 房屋内部照片：在院中，使用今日水印相机拍摄，上屋内墙体、屋顶、家具
• 房屋方位角：在屋顶，手机长边与东或西山墙对齐，房脊在北侧，指南针截图
• 屋面俯视整体照片：无人机至房屋正上方，向下拍摄屋面俯视图1张
• 屋面正面照片：无人机至房屋正前方，拍摄屋面正面照1张
• 屋面左侧照片：无人机至房屋左侧，拍摄屋面左侧照1张
• 屋面右侧照片：无人机至房屋右侧，拍摄屋面右侧照1张
• 屋面后面照片：无人机至房屋后方，拍摄屋面后面照1张
• 周边情况照片：在屋顶，使用全景相机拍摄，站在屋顶北侧中间位置，从屋顶西北角开始到东北角结束
• 现场勘察记录表：只能上传图片文件，最多上传9张
"""


class WindowConfig:
    """窗口配置常量"""
    X = 80
    Y = 80
    WIDTH = 1600
    HEIGHT = 900


class PanelConfig:
    """面板尺寸配置"""
    LEFT_PANEL_MIN_WIDTH = 200
    TAB_WIDGET_MIN_WIDTH = 400
    SPLITTER_SIZES = [260, 900]
    PROGRESS_BAR_MAX_WIDTH = 200
    PROGRESS_BAR_MAX_HEIGHT = 18


class ValidationConfig:
    """数据验证配置"""
    PHONE_LENGTH = 11
    ID_CARD_LENGTH = 18
    ID_CARD_SHORT_LENGTH = 17


class CacheConfig:
    """缓存配置"""
    TTL_SECONDS = 10
    STATUS_MESSAGE_DURATION = 2000
    ALERT_CHECK_DELAY = 500


class ComponentConfig:
    """光伏组件默认配置"""
    DEFAULT_PANEL_LENGTH = 2.384
    DEFAULT_PANEL_WIDTH = 1.303
    DEFAULT_PANEL_POWER = 700
    POWER_MIN = 100
    POWER_MAX = 1000
    RESERVE_RATIO_DEFAULT = 10
    RESERVE_RATIO_MAX = 100


class RangeConfig:
    """输入范围配置"""
    ANNUAL_RENT_MAX = 999999
    AGE_MAX = 120
    POWER_KW_MAX = 99999
    AREA_MAX = 9999
    DISTANCE_MAX = 9999
    LENGTH_WIDTH_MAX = 999
    INSTALL_AREA_MAX = 9999
    PANEL_COUNT_MAX = 9999
    INSTALL_POWER_MAX = 99999
    SITE_DIMENSION_MAX = 9999
    SITE_GAP_MAX = 10
    CUSTOM_AREA_MAX = 999999
