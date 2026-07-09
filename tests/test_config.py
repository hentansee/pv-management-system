# -*- coding: utf-8 -*-
"""
配置模块单元测试 — config.py
"""
import os
import pytest


class TestConfig:
    """配置常量测试"""

    def test_project_root_exists(self):
        """PROJECT_ROOT 应为合法目录"""
        from config import PROJECT_ROOT
        assert os.path.isdir(PROJECT_ROOT)

    def test_root_path_exists(self):
        """ROOT_PATH 为存在或可通过 PROJECT_ROOT 构建"""
        from config import ROOT_PATH, PROJECT_ROOT
        assert ROOT_PATH == os.path.join(PROJECT_ROOT, "光伏项目库")

    def test_backup_path_exists(self):
        """BACKUP_PATH 可通过 PROJECT_ROOT 构建"""
        from config import BACKUP_PATH, PROJECT_ROOT
        assert BACKUP_PATH == os.path.join(PROJECT_ROOT, "备份")

    def test_style_sheet_is_string(self):
        """STYLE_SHEET 应该是字符串（可能为空）"""
        from config import STYLE_SHEET
        assert isinstance(STYLE_SHEET, str)

    def test_progress_stages(self):
        """PROGRESS_STAGES 包含 6 个阶段"""
        from config import PROGRESS_STAGES
        assert len(PROGRESS_STAGES) == 6
        assert "现场踏勘" in PROGRESS_STAGES
        assert "并网验收" in PROGRESS_STAGES

    def test_tankan_photo_tips(self):
        """TANKAN_PHOTO_TIPS 包含踏勘拍照提示"""
        from config import TANKAN_PHOTO_TIPS
        assert isinstance(TANKAN_PHOTO_TIPS, str)
        assert "房屋整体照片" in TANKAN_PHOTO_TIPS

    # ──── 配置类 ────

    def test_window_config(self):
        """WindowConfig 包含窗口尺寸"""
        from config import WindowConfig
        assert WindowConfig.WIDTH >= 800
        assert WindowConfig.HEIGHT >= 600

    def test_panel_config(self):
        """PanelConfig 包含面板尺寸"""
        from config import PanelConfig
        assert PanelConfig.LEFT_PANEL_MIN_WIDTH > 0
        assert PanelConfig.SPLITTER_SIZES == [260, 900]

    def test_cache_config(self):
        """CacheConfig 包含缓存设置"""
        from config import CacheConfig
        assert CacheConfig.TTL_SECONDS > 0
        assert CacheConfig.ALERT_CHECK_DELAY > 0

    def test_component_config(self):
        """ComponentConfig 包含组件默认值"""
        from config import ComponentConfig
        assert ComponentConfig.DEFAULT_PANEL_POWER == 700
        assert ComponentConfig.POWER_MIN >= 100
        assert ComponentConfig.RESERVE_RATIO_DEFAULT == 10

    def test_range_config(self):
        """RangeConfig 包含输入范围限制"""
        from config import RangeConfig
        assert RangeConfig.AGE_MAX == 120
        assert RangeConfig.PANEL_COUNT_MAX == 9999

    def test_validation_config(self):
        """ValidationConfig 包含验证常量"""
        from config import ValidationConfig
        assert ValidationConfig.PHONE_LENGTH == 11
        assert ValidationConfig.ID_CARD_LENGTH == 18
