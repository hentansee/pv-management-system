"""回归测试：文件改分类后「移动目录」必须真正生效。

根因：旧 _scan_project_files 只用文件名 classify_file 识别分类，
而 _edit_file_category 改分类是把文件 os.rename 到新目录（文件名不变）。
重扫后分类又回到默认识别值，导致「变更分类不生效」。

修复：扫描时优先用父目录名作为分类，文件名仅兜底。
"""

from services.file_classifier import category_for_file, classify_file
from services.package_checker import ALL_CATEGORIES


def test_dir_name_preferred_over_filename():
    """父目录名（已知分类）优先于文件名识别 —— 这是修复的核心。"""
    assert "租赁合同" in ALL_CATEGORIES
    # 文件名按关键词会被识别成别的分类（"发票"），证明优先级而非巧合
    fname = "发票_001.jpg"
    assert classify_file(fname) != "租赁合同"
    assert category_for_file(fname, "租赁合同") == "租赁合同"


def test_fallback_to_filename_when_dir_not_category():
    """父目录名不是已知分类时，回退到文件名识别（保持历史散放文件行为）。"""
    fname = "发票_001.jpg"
    assert category_for_file(fname, "随机项目根目录XYZ") == classify_file(fname)


def test_other_dir_classified_as_other():
    """手动归入「其他」目录后，扫描应识别为「其他」。"""
    assert category_for_file("随手拍的照片.jpg", "其他") == "其他"


def test_unclassified_when_no_hint():
    """目录非分类且文件名无任何关键词 -> 未分类。"""
    assert category_for_file("readme_notmatch_xyz.txt", "随机项目根目录XYZ") == "未分类"


def test_move_then_rescan_changes_category():
    """模拟主人场景：文件从默认识别位置移动到新分类目录后，重扫分类变更。

    文件名 '合同扫描件.jpg' 会被 classify_file 识别为 '光伏确认单'（含'合同'），
    但若用户把它改归类到 '荷载报告' 目录，扫描应得到 '荷载报告'。
    """
    assert "荷载报告" in ALL_CATEGORIES
    fname = "合同扫描件.jpg"
    # 修复前：只看文件名 -> '光伏确认单'
    assert classify_file(fname) == "光伏确认单"
    # 修复后：位于 '荷载报告' 目录 -> 用目录名
    assert category_for_file(fname, "荷载报告") == "荷载报告"
