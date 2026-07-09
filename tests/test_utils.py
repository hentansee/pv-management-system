# -*- coding: utf-8 -*-
"""
通用工具函数测试 — test_utils.py

测试覆盖：
1. 通用工具（generate_id, format_date, ensure_dir 等）
2. 校验工具（身份证号、银行卡号）
3. JSON 操作
4. 数字格式化与解析
5. Excel 样式工具
6. 组件预设函数
"""

import pytest
import sys
import os
import tempfile
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils import (
    generate_id, format_date, ensure_dir, format_number, format_currency,
    get_file_size, is_valid_file, safe_get, clamp, parse_float, parse_int,
    remove_invalid_chars, get_relative_path, merge_dicts, deep_merge_dicts,
    get_nested_value,
    is_id_card_valid, is_bank_card_valid,
    save_json_data, load_json_data,
    build_panel_presets, format_panel_display,
)


# ====================== 1. 通用工具 ======================

class TestGenerateId:
    """唯一 ID 生成测试"""

    def test_generates_string(self):
        result = generate_id("proj")
        assert isinstance(result, str)
        assert result.startswith("proj_")

    def test_contains_timestamp(self):
        result = generate_id("t")
        parts = result.split("_")
        assert len(parts) == 2
        assert parts[1].isdigit()

    def test_default_prefix(self):
        result = generate_id()
        assert result.startswith("id_")


class TestFormatDate:
    """日期格式化测试"""

    def test_valid_date(self):
        assert format_date("2026-06-17 10:30:00") == "2026年06月17日"

    def test_invalid_date_returns_original(self):
        assert format_date("not_a_date") == "not_a_date"

    def test_empty_string(self):
        assert format_date("") == ""


class TestFormatNumber:
    """数字格式化测试"""

    def test_default_decimals(self):
        assert format_number(3.14159) == "3.14"

    def test_custom_decimals(self):
        assert format_number(3.14159, 4) == "3.1416"

    def test_integer_input(self):
        assert format_number(42.0) == "42.00"

    def test_zero(self):
        assert format_number(0.0) == "0.00"


class TestFormatCurrency:
    """金额格式化测试"""

    def test_basic(self):
        assert "¥" in format_currency(1234.56)
        assert "1,234.56" in format_currency(1234.56)

    def test_zero(self):
        assert format_currency(0) == "¥ 0.00"

    def test_large_number(self):
        result = format_currency(1234567.89)
        assert "¥" in result
        assert "1,234,567.89" in result


class TestFileUtils:
    """文件工具测试"""

    def test_get_file_size(self):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(b"x" * 1024)
            path = f.name
        try:
            size_str = get_file_size(path)
            # 1KB ~= "1.00 KB"
            assert "KB" in size_str
        finally:
            os.unlink(path)

    def test_get_file_size_nonexistent(self):
        assert get_file_size("/nonexistent/path") == "0 B"

    def test_is_valid_file(self):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            path = f.name
        try:
            assert is_valid_file(path) is True
        finally:
            os.unlink(path)

    def test_is_valid_file_nonexistent(self):
        assert is_valid_file("/nonexistent") is False


class TestSafeGet:
    """安全字典读取测试"""

    def test_key_exists(self):
        assert safe_get({"a": 1, "b": 2}, "a") == 1

    def test_key_missing(self):
        assert safe_get({"a": 1}, "b") is None

    def test_custom_default(self):
        assert safe_get({"a": 1}, "b", "fallback") == "fallback"

    def test_empty_dict(self):
        assert safe_get({}, "anything", "default") == "default"


class TestClamp:
    """数值范围限制测试"""

    def test_within_range(self):
        assert clamp(5, 0, 10) == 5

    def test_below_min(self):
        assert clamp(-5, 0, 10) == 0

    def test_above_max(self):
        assert clamp(15, 0, 10) == 10

    def test_float_values(self):
        assert clamp(3.5, 0.0, 10.0) == 3.5


class TestParseFloat:
    """浮点数安全解析测试"""

    def test_valid_float(self):
        assert parse_float("3.14") == 3.14

    def test_integer_string(self):
        assert parse_float("42") == 42.0

    def test_invalid_string_returns_default(self):
        assert parse_float("abc") == 0.0

    def test_custom_default(self):
        assert parse_float("abc", -1.0) == -1.0

    def test_whitespace_handling(self):
        assert parse_float("  3.14  ") == 3.14

    def test_none_input(self):
        assert parse_float(None) == 0.0


class TestParseInt:
    """整数安全解析测试"""

    def test_valid_int(self):
        assert parse_int("42") == 42

    def test_invalid_string(self):
        assert parse_int("abc") == 0

    def test_custom_default(self):
        assert parse_int("abc", 1) == 1

    def test_float_string(self):
        assert parse_int("3.14") == 0  # int("3.14") 失败


class TestRemoveInvalidChars:
    """文件名非法字符处理测试"""

    def test_removes_invalid_chars(self):
        assert remove_invalid_chars("file:name*.txt") == "file_name_.txt"

    def test_valid_filename_unchanged(self):
        assert remove_invalid_chars("hello.txt") == "hello.txt"

    def test_all_invalid(self):
        assert remove_invalid_chars(r'\/:*?"<>|') == "_________"


class TestMergeDicts:
    """字典合并测试"""

    def test_merge_two_dicts(self):
        result = merge_dicts({"a": 1}, {"b": 2})
        assert result == {"a": 1, "b": 2}

    def test_later_overwrites_earlier(self):
        result = merge_dicts({"a": 1}, {"a": 2})
        assert result["a"] == 2

    def test_multiple_dicts(self):
        result = merge_dicts({"a": 1}, {"b": 2}, {"c": 3})
        assert result == {"a": 1, "b": 2, "c": 3}


class TestDeepMergeDicts:
    """深度合并测试"""

    def test_simple_merge(self):
        result = deep_merge_dicts({"a": 1}, {"b": 2})
        assert result == {"a": 1, "b": 2}

    def test_nested_merge(self):
        d1 = {"config": {"host": "localhost", "port": 8080}}
        d2 = {"config": {"port": 9090, "debug": True}}
        result = deep_merge_dicts(d1, d2)
        assert result["config"]["host"] == "localhost"
        assert result["config"]["port"] == 9090
        assert result["config"]["debug"] is True


class TestGetNestedValue:
    """嵌套字典取值测试"""

    def test_simple_path(self):
        data = {"a": {"b": {"c": 42}}}
        assert get_nested_value(data, "a.b.c") == 42

    def test_missing_key_returns_default(self):
        data = {"a": {"b": 1}}
        assert get_nested_value(data, "a.x.y") is None

    def test_custom_default(self):
        data = {"a": 1}
        assert get_nested_value(data, "x.y.z", "N/A") == "N/A"

    def test_direct_key(self):
        assert get_nested_value({"name": "test"}, "name") == "test"


# ====================== 2. 校验工具 ======================

class TestIdCardValidation:
    """身份证号校验测试"""

    def test_valid_18_digit(self):
        # 合法格式的身份证号（仅校验格式，非真实）
        assert is_id_card_valid("110101199001011234") is True

    def test_valid_with_x(self):
        assert is_id_card_valid("11010119900101123X") is True
        assert is_id_card_valid("11010119900101123x") is True

    def test_too_short(self):
        assert is_id_card_valid("12345") is False

    def test_too_long(self):
        assert is_id_card_valid("12345678901234567890") is False

    def test_invalid_chars(self):
        assert is_id_card_valid("11010119900101ABCD") is False

    def test_empty_string_passes(self):
        assert is_id_card_valid("") is True


class TestBankCardValidation:
    """银行卡号校验测试"""

    def test_valid_card(self):
        assert is_bank_card_valid("6228480012345678") is True

    def test_too_short(self):
        assert is_bank_card_valid("12345") is False

    def test_too_long(self):
        assert is_bank_card_valid("1234567890123456789012345678901") is False

    def test_contains_letters(self):
        assert is_bank_card_valid("62284800ABCD5678") is False

    def test_empty_string_passes(self):
        assert is_bank_card_valid("") is True


# ====================== 3. JSON 操作 ======================

class TestJsonOperations:
    """JSON 读写测试"""

    def test_save_and_load(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
            path = f.name
        try:
            data = {"name": "光伏项目", "kw": 50.0, "items": [1, 2, 3]}
            assert save_json_data(path, data) is True

            loaded = load_json_data(path)
            assert loaded["name"] == "光伏项目"
            assert loaded["kw"] == 50.0
            assert loaded["items"] == [1, 2, 3]
        finally:
            os.unlink(path)

    def test_load_nonexistent(self):
        assert load_json_data("/nonexistent/data.json") is None

    def test_save_invalid_path(self):
        assert save_json_data("/:/invalid_path.json", {}) is False


# ====================== 4. Excel 样式 ======================

class TestExcelStyles:
    """Excel 样式工具测试"""

    def test_get_excel_styles_returns_dict(self):
        from utils import get_excel_styles
        styles = get_excel_styles()
        assert isinstance(styles, dict)
        assert "header_font" in styles
        assert "header_fill" in styles
        assert "thin_border" in styles
        assert "center_align" in styles


# ====================== 5. 组件预设 ======================

class TestPanelPresets:
    """组件预设测试"""

    def test_build_panel_presets_returns_list(self):
        presets = build_panel_presets()
        assert isinstance(presets, list)
        if presets:
            panel = presets[0]
            assert "manufacturer" in panel
            assert "model" in panel
            assert "power" in panel
            assert "length" in panel
            assert "width" in panel

    def test_format_panel_display(self):
        panel = {"manufacturer": "隆基", "model": "LR7-72HGD", "power": 700}
        result = format_panel_display(panel)
        assert "隆基" in result
        assert "700W" in result

    def test_format_panel_display_invalid(self):
        result = format_panel_display("not_a_dict")
        assert result == "not_a_dict"


# ====================== 6. 辅助工具 ======================

class TestEnsureDir:
    """目录创建测试"""

    def test_create_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            new_dir = os.path.join(tmp, "new_subdir")
            ensure_dir(new_dir)
            assert os.path.isdir(new_dir)

    def test_existing_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            ensure_dir(tmp)  # 不应报错
            assert os.path.isdir(tmp)
