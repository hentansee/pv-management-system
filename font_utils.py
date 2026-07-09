# -*- coding: utf-8 -*-
"""
字体注册与颜色常量模块
从 drawing_gen.py 拆分 — 字体管理、颜色定义
"""

import os
import glob as _glob
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


# ============ 字体注册 ============
_FONT_REGISTERED = False
_REGISTERED_FONTS: dict = {}  # name -> font object


def register_fonts() -> bool:
    """注册中文字体，返回是否成功注册了至少一个字体"""
    global _FONT_REGISTERED, _REGISTERED_FONTS
    if _FONT_REGISTERED:
        return True

    font_candidates = {
        "SimSun": ["simsun.ttc", "simsun.ttf", "simsunb.ttf"],
        "SimHei": ["simhei.ttf", "simhei.ttc"],
        "Microsoft YaHei": ["msyh.ttc", "msyh.ttf", "msyhl.ttc"],
        "FangSong": ["simfang.ttf", "fangsong.ttf"],
        "KaiTi": ["simkai.ttf", "kaiti.ttf", "kt.ttf"],
    }

    font_dir = "C:/Windows/Fonts"
    registered_any = False

    for font_name, filenames in font_candidates.items():
        if font_name in _REGISTERED_FONTS:
            continue
        for fn in filenames:
            fp = os.path.join(font_dir, fn)
            if os.path.exists(fp):
                try:
                    pdfmetrics.registerFont(TTFont(font_name, fp))
                    _REGISTERED_FONTS[font_name] = True
                    registered_any = True
                    break
                except Exception:
                    continue

    if not registered_any and os.path.exists(font_dir):
        try:
            all_fonts = _glob.glob(os.path.join(font_dir, "*.ttf")) + \
                        _glob.glob(os.path.join(font_dir, "*.ttc"))
            for fp in all_fonts:
                name_key = os.path.splitext(os.path.basename(fp).lower())[0]
                try:
                    pdfmetrics.registerFont(TTFont(name_key, fp))
                    _REGISTERED_FONTS[name_key] = True
                    registered_any = True
                except Exception:
                    continue
        except Exception:
            import logging
            logging.getLogger(__name__).warning(f"批量注册字体失败: {font_dir}")

    _FONT_REGISTERED = registered_any
    return registered_any


def get_font() -> str:
    """获取可用中文字体名，回退到 Helvetica"""
    if register_fonts():
        for name in ["SimSun", "Microsoft YaHei", "FangSong", "KaiTi"]:
            if name in _REGISTERED_FONTS:
                return name
        if _REGISTERED_FONTS:
            return next(iter(_REGISTERED_FONTS.keys()))
    return "Helvetica"


def get_font_bold() -> str:
    """获取可用粗体字体名"""
    if register_fonts():
        for name in ["SimHei", "Microsoft YaHei"]:
            if name in _REGISTERED_FONTS:
                return name
        if _REGISTERED_FONTS:
            return next(iter(_REGISTERED_FONTS.keys()))
    return "Helvetica-Bold"


# ============ 颜色常量 ============
COLOR_TITLE_BG = HexColor("#4472C4")       # 深蓝色标题背景
COLOR_HEADER_BG = HexColor("#D6E4F0")      # 表头浅蓝
COLOR_ALT_ROW = HexColor("#F2F7FB")        # 交替行浅蓝
COLOR_BORDER = HexColor("#333333")         # 深灰边框
COLOR_TEXT = HexColor("#222222")           # 正文黑色
COLOR_TEXT_LIGHT = HexColor("#666666")     # 次要文字
COLOR_RED = HexColor("#CC0000")            # 红色标注
COLOR_GREEN = HexColor("#2E7D32")          # 绿色标注
COLOR_TABLE_HEADER = HexColor("#E8EFF7")   # 表格表头
COLOR_SUB_HEADER = HexColor("#F0F5FA")     # 子表头
COLOR_STAMP_BG = HexColor("#FFFDE7")       # 图章背景
COLOR_GRID = HexColor("#E0E0E0")          # 网格线
COLOR_ACCENT = HexColor("#1A5276")         # 强调色
