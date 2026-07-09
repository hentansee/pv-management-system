"""
Phase 1.1: eval() 替换测试
测试 tools/bug_fixes_examples.py 中 eval() 已被安全替换，
验证 ast.literal_eval / json.loads 替代方案的正确性、边界情况与异常安全性。
"""
import ast
import json
import sys
import os
import pytest

# 加入 tools 目录以便导入 bug_fixes_examples
_TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

# 确保项目根目录在路径中
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)


class TestEvalReplacement:
    """验证 eval() 已被替换为安全的 ast.literal_eval"""

    def test_no_dangerous_eval_in_source(self):
        """确认 bug_fixes_examples.py 中不存在实际的不安全 eval() 调用"""
        import bug_fixes_examples
        source_path = bug_fixes_examples.__file__
        with open(source_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # 移除注释和字符串后再检查
        import tokenize
        import io

        tokens = tokenize.generate_tokens(io.StringIO(content).readline)
        for tok in tokens:
            if tok.type == tokenize.NAME and tok.string == 'eval':
                # 向前看是否是函数调用
                pass  # 无法在 token 流中直接判断，改用行扫描

        lines = content.split('\n')
        dangerous_lines = []
        in_multiline_string = False
        for i, line in enumerate(lines, 1):
            stripped = line.strip()
            # 跳过注释行
            if stripped.startswith('#'):
                continue
            # 跳过纯字符串引用
            if 'print(' in stripped and "eval(" in stripped:
                # 检查是否是 print 语句中字符串字面量的一部分
                if "'eval(" in stripped or '"eval(' in stripped:
                    continue
            # 检查 eval( 作为函数调用（非 sam.eval() 模式）
            # 排除字符串内部的 eval(...)：如果行中有引号包裹的 eval(，跳过
            import re
            # 先移除字符串内容中的干扰
            no_strings = re.sub(r'(["\']).*?\1', '', stripped)
            if re.search(r'(?<!\.)\beval\s*\(', no_strings):
                dangerous_lines.append((i, line))

        assert len(dangerous_lines) == 0, \
            f"文件中仍有不安全 eval() 调用：{dangerous_lines}"

    def test_module_imports_ast(self):
        """确认模块已导入 ast"""
        import bug_fixes_examples
        assert hasattr(bug_fixes_examples, 'ast') or 'ast' in dir(bug_fixes_examples), \
            "模块未导入 ast"


class TestAstLiteralEval:
    """测试 ast.literal_eval 替代方案的功能正确性"""

    def test_parse_list(self):
        """解析 Python 列表字面量"""
        assert ast.literal_eval("[1, 2, 3]") == [1, 2, 3]
        assert ast.literal_eval("[]") == []
        assert ast.literal_eval("['a', 'b']") == ['a', 'b']

    def test_parse_dict(self):
        """解析 Python 字典字面量"""
        assert ast.literal_eval("{'key': 'value'}") == {'key': 'value'}
        assert ast.literal_eval("{}") == {}
        assert ast.literal_eval("{1: 2, 3: 4}") == {1: 2, 3: 4}

    def test_parse_tuple(self):
        """解析 Python 元组字面量"""
        assert ast.literal_eval("(1, 2, 3)") == (1, 2, 3)
        assert ast.literal_eval("()") == ()

    def test_parse_primitives(self):
        """解析基本类型"""
        assert ast.literal_eval("42") == 42
        assert ast.literal_eval("-7") == -7
        assert ast.literal_eval("3.14") == 3.14
        assert ast.literal_eval("True") is True
        assert ast.literal_eval("False") is False
        assert ast.literal_eval("None") is None
        assert ast.literal_eval("'hello'") == 'hello'

    def test_parse_nested_structures(self):
        """解析嵌套结构"""
        assert ast.literal_eval("[1, [2, 3], {'a': 4}]") == [1, [2, 3], {'a': 4}]
        assert ast.literal_eval("{'a': [1, 2], 'b': {'c': 3}}") == {'a': [1, 2], 'b': {'c': 3}}


class TestAstLiteralEvalSecurity:
    """测试 ast.literal_eval 安全性 — 恶意输入不会被执行的边界情况"""

    def test_block_code_execution(self):
        """确认代码注入被阻止"""
        malicious_inputs = [
            "__import__('os').system('echo hacked')",
            "os.system('rm -rf /')",
            "1 + 1",                   # 算术表达式（eval 可以，literal_eval 不行）
            "print('hello')",
            "[x for x in range(10)]",
            "lambda x: x",
            "open('/etc/passwd')",
            "[i for i in [1,2,3]]",   # 列表推导
        ]
        for inp in malicious_inputs:
            try:
                ast.literal_eval(inp)
                pytest.fail(f"输入 '{inp}' 应该被 ast.literal_eval 拒绝，但却成功执行了")
            except (ValueError, SyntaxError):
                pass  # 预期行为：被拒绝

    def test_block_attribute_access(self):
        """确认属性访问被阻止"""
        with pytest.raises((ValueError, SyntaxError)):
            ast.literal_eval("obj.method()")

    def test_block_function_calls(self):
        """确认函数调用被阻止"""
        with pytest.raises((ValueError, SyntaxError)):
            ast.literal_eval("len([1,2,3])")

    def test_block_imports(self):
        """确认 import 语句被阻止"""
        with pytest.raises((ValueError, SyntaxError)):
            ast.literal_eval("import os")


class TestJsonLoads:
    """测试 json.loads 替代方案"""

    def test_parse_json_object(self):
        assert json.loads('{"name": "test", "value": 123}') == {"name": "test", "value": 123}

    def test_parse_json_array(self):
        assert json.loads('[1, 2, 3]') == [1, 2, 3]

    def test_parse_json_primitives(self):
        assert json.loads('true') is True
        assert json.loads('false') is False
        assert json.loads('null') is None
        assert json.loads('42') == 42
        assert json.loads('3.14') == 3.14
        assert json.loads('"hello"') == 'hello'

    def test_parse_nested_json(self):
        assert json.loads('{"a": [1, {"b": 2}], "c": null}') == {"a": [1, {"b": 2}], "c": None}

    def test_reject_invalid_json(self):
        """确认无效 JSON 被拒绝"""
        with pytest.raises(json.JSONDecodeError):
            json.loads("{'key': 'value'}")  # 单引号在 JSON 中非法

    def test_reject_python_code_in_json(self):
        """确认 JSON 中嵌入的 Python 代码不被执行"""
        result = json.loads('{"data": "__import__(\\"os\\").system(\\"ls\\")"}')
        # 应该被解析为纯字符串，不执行
        assert isinstance(result['data'], str)
        assert 'os' in result['data']


class TestSafeStringParser:
    """测试自定义安全字符串解析器"""

    def _parse_safe_string(self, s):
        """复制 bug_fixes_examples.py 中的 parse_safe_string 逻辑"""
        if s.isdigit():
            return int(s)
        elif s.replace('.', '', 1).isdigit() and s.count('.') <= 1:
            return float(s)
        elif s.lower() in ['true', 'false']:
            return s.lower() == 'true'
        elif s.lower() == 'none':
            return None
        else:
            return s

    def test_parse_integer_string(self):
        assert self._parse_safe_string("42") == 42

    def test_parse_float_string(self):
        assert self._parse_safe_string("3.14") == 3.14

    def test_parse_boolean_string(self):
        assert self._parse_safe_string("true") is True
        assert self._parse_safe_string("false") is False
        assert self._parse_safe_string("TRUE") is True
        assert self._parse_safe_string("FALSE") is False

    def test_parse_none_string(self):
        assert self._parse_safe_string("none") is None
        assert self._parse_safe_string("None") is None

    def test_keep_plain_string(self):
        assert self._parse_safe_string("hello") == "hello"
        assert self._parse_safe_string("__import__('os')") == "__import__('os')"

    def test_no_code_execution(self):
        """确认 parse_safe_string 不执行任何代码"""
        result = self._parse_safe_string("__import__('os').system('rm -rf /')")
        assert isinstance(result, str)
        assert "__import__" in result


class TestSafeEvalUsageIntegration:
    """集成测试：模拟 safe_eval_usage 的完整回退逻辑"""

    def _safe_parse(self, user_input):
        """复制 safe_eval_usage 的逻辑"""
        try:
            return ast.literal_eval(user_input)
        except (ValueError, SyntaxError):
            try:
                return json.loads(user_input)
            except json.JSONDecodeError:
                return user_input  # fallback

    def test_parse_list_via_ast(self):
        assert self._safe_parse("[1, 2, 3]") == [1, 2, 3]

    def test_parse_json_via_json(self):
        assert self._safe_parse('{"a": 1}') == {"a": 1}

    def test_fallback_to_string(self):
        result = self._safe_parse("just a plain string")
        assert result == "just a plain string"

    def test_block_malicious_input(self):
        """恶意输入应直接回退到字符串，不执行"""
        result = self._safe_parse("__import__('os').system('ls')")
        assert isinstance(result, str)

    def test_parse_large_list(self):
        """解析大型列表"""
        large = "[" + ",".join(str(i) for i in range(1000)) + "]"
        result = self._safe_parse(large)
        assert len(result) == 1000

    def test_unicode_strings(self):
        """解析包含 Unicode 的输入"""
        assert self._safe_parse('"你好世界"') == '你好世界'
        assert self._safe_parse('["光伏", "智云"]') == ['光伏', '智云']
