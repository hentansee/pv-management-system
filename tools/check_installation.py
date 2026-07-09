#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
光伏设计系统升级库安装检测脚本
检查所有开源库的安装状态
"""

import importlib

def check_package(name, display_name, required=False):
    """检查单个包是否安装"""
    try:
        module = importlib.import_module(name)
        version = getattr(module, '__version__', '未知版本')
        print(f"✅ 已安装 - {display_name} ({name})")
        print(f"   版本: {version}")
        return True
    except ImportError:
        print(f"❌ 未安装 - {display_name} ({name})")
        return False

def main():
    print("=" * 50)
    print("光伏设计系统升级库安装检测")
    print("=" * 50)
    print()
    
    # 分类检查
    print("【核心算法层】")
    print("-" * 30)
    pvlib = check_package('pvlib', 'PVLib 光伏性能模拟库')
    
    print()
    print("【数据采集层】")
    print("-" * 30)
    pymodbus = check_package('pymodbus', 'pymodbus 工业协议通信库')
    
    print()
    print("【数据质控层】")
    print("-" * 30)
    pecos = check_package('pecos', 'Pecos 数据质量分析库')
    
    print()
    print("【3D可视化层】")
    print("-" * 30)
    pyvista = check_package('pyvista', 'PyVista 3D可视化库')
    
    print()
    print("【CAD层】")
    print("-" * 30)
    ezdxf = check_package('ezdxf', 'ezdxf CAD导出库')
    
    print()
    print("【几何计算层】")
    print("-" * 30)
    shapely = check_package('shapely', 'Shapely 几何计算库')
    rasterio = check_package('rasterio', 'Rasterio 地理信息处理库')
    
    print()
    print("【绘图层】")
    print("-" * 30)
    matplotlib = check_package('matplotlib', 'Matplotlib 绘图库')
    
    print()
    print("=" * 50)
    print("安装建议：")
    print("-" * 30)
    
    install_commands = []
    if not pvlib:
        install_commands.append("pvlib")
    if not pymodbus:
        install_commands.append("pymodbus")
    if not pecos:
        install_commands.append("pecos")
    if not pyvista:
        install_commands.append("pyvista")
    
    if install_commands:
        print(f"  安装新增库: pip install {' '.join(install_commands)}")
    
    print("  完整安装:   pip install -r requirements.txt")
    
    print()
    print("=" * 50)
    print("💡 提示: 未安装的库也能运行，但部分增强功能不可用！")

if __name__ == "__main__":
    main()
