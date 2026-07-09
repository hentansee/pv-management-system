"""
光伏踏勘计算工具 — 纯函数模块

包含：最佳倾角计算、年发电量估算。
"""
import math


def calculate_optimal_tilt(latitude: float) -> float:
    """根据纬度计算最佳倾角（基于经验公式）

    Args:
        latitude: 纬度（度），-90~90

    Returns:
        最佳倾角（度），0~90
    """
    return max(0.0, min(90.0, abs(latitude) * 0.87 + 3.8))


def calculate_energy_production(total_power_kw: float,
                                shading_factor: float = 0.70) -> float:
    """估算年发电量（kWh）

    基于：容量(kW) × 年利用小时数 × 系统效率 × 遮挡系数

    Args:
        total_power_kw: 系统总装机容量（kW）
        shading_factor: 遮挡系数，良好=0.85，一般=0.70，较差=0.50

    Returns:
        预计年发电量（kWh）
    """
    # 中国大部分地区等效年利用小时数约 1000~1500h，取中间值 1200h
    ANNUAL_HOURS = 1200
    # 综合系统效率（逆变器效率+线损+温度损耗等）
    SYSTEM_EFFICIENCY = 0.80
    return total_power_kw * ANNUAL_HOURS * SYSTEM_EFFICIENCY * shading_factor


def site_area_from_shape(shape: str, length: float = 0, width: float = 0,
                         top_width: float = 0, points: list = None) -> float:
    """根据屋顶形状计算面积（平方米）

    Args:
        shape: 形状，矩形/梯形/四边形/自定义面积
        length: 长度（m）
        width: 宽度（m）
        top_width: 梯形顶宽（m）
        points: 四边形顶点坐标列表

    Returns:
        面积（平方米）
    """
    if shape == "矩形":
        return length * width
    elif shape == "梯形":
        return (length + top_width) * width / 2
    elif shape == "自定义面积":
        return length  # 直接用 length 作为面积值
    elif shape == "四边形" and points:
        # 四边形面积：用 shoelace formula
        n = len(points)
        if n < 3:
            return 0.0
        # 简单实现：假设 4 个点 (x1,y1),(x2,y2),(x3,y3),(x4,y4)
        # shoelace: 0.5 * |sum(xi*yi+1 - xi+1*yi)|
        area = 0.0
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            area += x1 * y2 - x2 * y1
        return abs(area) / 2.0
    return 0.0
