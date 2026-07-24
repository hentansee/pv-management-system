"""file_classifier 文件名分类引擎单元测试（从光伏管理系统移植）"""

from services.file_classifier import classify_file, FILENAME_RULES


def test_classify_identity_card():
    assert classify_file("张三_身份证.jpg") == "农户身份证"
    assert classify_file("李四_经办人身份证.png") == "经办人身份证"


def test_classify_property_cert():
    assert classify_file("房产证扫描件.pdf") == "房屋产权证明"
    assert classify_file("不动产权证书.pdf") == "房屋产权证明"


def test_classify_design_drawing():
    # 不含"屋顶"的文件名才命中设计图规则（见 test_classify_roof_precedence）
    assert classify_file("光伏设计图_v2.dwg") == "设计图纸"
    assert classify_file("电气主接线图.pdf") == "设计图纸"
    assert classify_file("阵列布置图纸.pdf") == "设计图纸"


def test_classify_roof_precedence():
    # 规则中"屋顶"排在"设计图"之前，含"屋顶"的文件名优先命中无人机照片
    # （忠实保留源项目规则优先级；若需设计图优先可调整 FILENAME_RULES 顺序）
    assert classify_file("屋顶光伏设计图_v2.dwg") == "无人机照片+房屋照"


def test_classify_filing_cert():
    assert classify_file("项目备案证.pdf") == "备案证"


def test_classify_inverter_debug():
    assert classify_file("逆变器调试报告.pdf") == "调试报告"
    assert classify_file("电气设备交接试验记录.xlsx") == "电气设备交接试验记录"


def test_classify_meter_photo():
    assert classify_file("电表表号照片.jpg") == "电表照片"
    assert classify_file("现场验收全景.png") == "现场验收照片"


def test_classify_equipment_list():
    assert classify_file("设备清单.xlsx") == "设备清单"
    assert classify_file("电网登记表.xlsx") == "电网登记表"
    assert classify_file("光伏确认单.pdf") == "光伏确认单"


def test_classify_unknown_returns_none():
    assert classify_file("随便一个文件.txt") is None
    assert classify_file("") is None


def test_classify_case_insensitive():
    assert classify_file("ZHANG_SAN_IDENTITY_身份证.PNG") == "农户身份证"


def test_rules_count_is_40():
    assert len(FILENAME_RULES) == 40
