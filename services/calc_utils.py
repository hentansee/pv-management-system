"""
跨子系统复用的纯计算工具（不依赖 GUI / 存储 IO）。

从光伏管理系统 pv_solar_manager 移植。把「板子功率(W) × 板子数量 → 总容量(kW)」
这类业务公式集中到单一事实来源，避免各 UI 各自重写同一段算术而将来漂移。

设计原则：纯函数、无副作用、不触碰 UI 或文件，便于单测。
"""

from __future__ import annotations


def compute_capacity_kw(power, count) -> float:
    """按板子功率(W)与数量计算总容量(kW) = power * count / 1000。

    power / count 可为数字或可解析字符串；任一无效（空 / 非数字 / ≤0）
    均返回 0.0。调用点如需「无效即提示用户」，应自行做解析校验，
    本函数只在数值合法时返回真实容量。
    """
    try:
        pwr = float(power) if power not in (None, "") else 0.0
        cnt = float(count) if count not in (None, "") else 0.0
    except (ValueError, TypeError):
        return 0.0
    if pwr > 0 and cnt > 0:
        return pwr * cnt / 1000
    return 0.0
