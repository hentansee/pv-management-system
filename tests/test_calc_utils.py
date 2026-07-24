"""calc_utils 容量计算纯函数单元测试（从光伏管理系统移植）"""

from services.calc_utils import compute_capacity_kw


def test_basic_capacity():
    assert compute_capacity_kw(455, 20) == 455 * 20 / 1000


def test_returns_zero_on_missing():
    assert compute_capacity_kw(None, 20) == 0.0
    assert compute_capacity_kw(455, "") == 0.0
    assert compute_capacity_kw("", "") == 0.0


def test_returns_zero_on_non_numeric():
    assert compute_capacity_kw("abc", 20) == 0.0
    assert compute_capacity_kw(455, "xyz") == 0.0


def test_returns_zero_on_non_positive():
    assert compute_capacity_kw(0, 20) == 0.0
    assert compute_capacity_kw(455, 0) == 0.0
    assert compute_capacity_kw(-100, 20) == 0.0


def test_accepts_string_numbers():
    assert compute_capacity_kw("455", "20") == 455 * 20 / 1000


def test_float_precision():
    # 455 * 20 / 1000 = 9.1
    assert abs(compute_capacity_kw(455, 20) - 9.1) < 1e-9
