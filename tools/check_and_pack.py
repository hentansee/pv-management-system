import sys
import os
import subprocess
import argparse
from datetime import datetime
from delete_safety import safe_delete, confirm_delete_cli, add_force_argument


def main():
    # 解析命令行参数
    parser = argparse.ArgumentParser(description="光伏智云管理系统 - 完整打包工具")
    add_force_argument(parser)
    args = parser.parse_args()

    # 项目根目录
    PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

    print("=" * 60)
    print("光伏智云管理系统 - 完整打包工具")
    print("=" * 60)
    print()

    # 1. 检查环境
    print("[1/6] 检查打包环境...")
    try:
        import PyInstaller
        print(f"  ✓ PyInstaller 已安装 (版本: {PyInstaller.__version__})")
    except ImportError:
        print("  ✗ PyInstaller 未安装")
        sys.exit(1)

    # 检查必要文件
    required_files = [
        "main.py",
        "光伏智云管理系统.spec",
        "setup_script.iss",
        "豆包.ico"
    ]

    missing_files = []
    for f in required_files:
        if os.path.exists(f):
            print(f"  ✓ {f}")
        else:
            print(f"  ✗ {f} (缺失)")
            missing_files.append(f)

    if missing_files:
        print(f"\n错误：缺少以下必要文件：{missing_files}")
        sys.exit(1)

    # 2. 清理旧文件
    print("\n[2/6] 清理旧打包文件...")
    dirs_to_remove = ["build", "dist"]
    existing_dirs = [os.path.abspath(d) for d in dirs_to_remove if os.path.exists(d)]

    if existing_dirs:
        if not confirm_delete_cli(existing_dirs, force=args.force):
            print("  已取消清理，继续使用现有文件。")
        else:
            for d in dirs_to_remove:
                if os.path.exists(d):
                    if safe_delete(d, project_root=PROJECT_ROOT):
                        print(f"  ✓ 已删除 {d}")
                    else:
                        print(f"  ✗ 删除失败: {d}")
                        sys.exit(1)

    # 3. 使用PyInstaller打包
    print("\n[3/6] 运行PyInstaller打包... (这可能需要5-10分钟，请耐心等待)")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "PyInstaller", "--clean", "光伏智云管理系统.spec"],
            capture_output=True,
            text=True,
            timeout=600,  # 10分钟超时
            cwd=os.path.dirname(os.path.abspath(__file__))
        )

        if result.returncode != 0:
            print("  ✗ PyInstaller打包失败")
            print(f"\n错误信息:\n{result.stderr}")
            sys.exit(1)

        print("  ✓ PyInstaller打包成功")

    except subprocess.TimeoutExpired:
        print("  ✗ 打包超时（超过10分钟）")
        sys.exit(1)
    except Exception as e:
        print(f"  ✗ 打包异常: {e}")
        sys.exit(1)

    # 4. 验证打包结果
    print("\n[4/6] 验证打包结果...")
    output_dir = os.path.join("dist", "光伏智云管理系统")
    exe_path = os.path.join(output_dir, "光伏智云管理系统.exe")

    if not os.path.exists(output_dir):
        print(f"  ✗ 未找到输出目录: {output_dir}")
        sys.exit(1)

    if not os.path.exists(exe_path):
        print(f"  ✗ 未找到主程序: {exe_path}")
        sys.exit(1)

    exe_size = os.path.getsize(exe_path) / (1024 * 1024)
    print(f"  ✓ 主程序: {exe_path} ({exe_size:.2f} MB)")

    # 检查关键文件
    required_output_files = ["config", "styles", "models"]
    for f in required_output_files:
        f_path = os.path.join(output_dir, f)
        if os.path.exists(f_path):
            print(f"  ✓ {f}")
        else:
            print(f"  ⚠ {f} (缺失)")

    # 5. 生成安装程序
    print("\n[5/6] 检查Inno Setup...")
    inno_found = False
    possible_paths = [
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        r"C:\Program Files\Inno Setup 6\ISCC.exe",
        r"C:\Program Files (x86)\Inno Setup 5\ISCC.exe",
    ]

    for p in possible_paths:
        if os.path.exists(p):
            inno_found = True
            inno_path = p
            print(f"  ✓ Inno Setup 已找到: {p}")
            break

    if inno_found:
        print("\n[5/6] 生成安装程序...")
        try:
            result = subprocess.run(
                [inno_path, "setup_script.iss"],
                capture_output=True,
                text=True,
                timeout=300,
                cwd=os.path.dirname(os.path.abspath(__file__))
            )

            if result.returncode == 0:
                print("  ✓ 安装程序生成成功")
            else:
                print("  ⚠ Inno Setup返回非0代码，但继续...")
        except Exception as e:
            print(f"  ⚠ Inno Setup运行失败: {e}")
    else:
        print("  ⚠ 未找到Inno Setup，跳过安装程序生成")

    # 6. 总结
    print("\n" + "=" * 60)
    print("[6/6] 打包完成总结")
    print("=" * 60)

    version = datetime.now().strftime("%Y%m%d_%H%M%S")
    print(f"\n打包时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"输出目录: {os.path.abspath(output_dir)}")

    installer_path = "光伏智云管理系统_安装程序_v2.3.exe"
    if os.path.exists(installer_path):
        installer_size = os.path.getsize(installer_path) / (1024 * 1024)
        print(f"安装程序: {os.path.abspath(installer_path)} ({installer_size:.2f} MB)")

    print("\n✓ 打包流程完成！")
    print("\n后续步骤：")
    print("1. 测试dist文件夹中的程序是否能正常运行")
    print("2. 如果需要安装程序，安装Inno Setup后重新运行此脚本")
    print("3. 将最终文件分发给用户")


if __name__ == "__main__":
    main()
