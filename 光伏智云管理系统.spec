# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_submodules, collect_data_files
import os

rl_hiddenimports = collect_submodules('reportlab')
rl_hiddenimports = [m for m in rl_hiddenimports if not any(
    x in m for x in ['reportlab.graphics', 'reportlab.lib.colors', 'reportlab.tools',
                     'reportlab.test', 'reportlab.pycharm', 'reportlab.docs']
)]
rl_datas = collect_data_files('reportlab', include_py_files=False)

pecos_datas = []
try:
    pecos_datas = collect_data_files('pecos', include_py_files=False)
except Exception:
    pass

_model_files = [
    os.path.join('models', f)
    for f in os.listdir('models')
    if os.path.isfile(os.path.join('models', f))
]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[(f, 'models') for f in _model_files],
    datas=[
        ('config', 'config'),
        ('styles', 'styles'),
        ('projects.json', '.'),
        ('豆包.ico', '.'),
        ('VC_redist.x64.exe', '.'),
        ('运行前安装依赖.bat', '.'),
        ('光伏项目库', '光伏项目库'),
    ] + rl_datas + pecos_datas,
    hiddenimports=[
        'PySide6',
        'PySide6.QtCore',
        'PySide6.QtGui',
        'PySide6.QtWidgets',
        'PySide6.QtPrintSupport',
        'docx',
        'docx.oxml',
        'docx.oxml.ns',
        'docx.shared',
        'openpyxl',
        'openpyxl.styles',
        'openpyxl.utils',
        'sqlite3',
        'cv2',
        'onnxruntime',
        'numpy',
    ] + rl_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'torch', 'torchvision', 'torch._C',
        'ultralytics',
        'reportlab.graphics', 'reportlab.tools', 'reportlab.test',
    ],
    noarchive=False,
    optimize=0,
)

_exclude_prefixes = ('torch', 'torchvision', 'torchaudio', 'ultralytics')

_filtered_binaries = []
for item in a.binaries:
    name = item[0] if hasattr(item, '__getitem__') else str(item)
    if not any(name.startswith(ep) or ep + '/' in name or ep + os.sep in name for ep in _exclude_prefixes):
        _filtered_binaries.append(item)
a.binaries = _filtered_binaries

_filtered_datas = []
for item in a.datas:
    name = item[0] if hasattr(item, '__getitem__') else str(item)
    if not any(name.startswith(ep) or ep + '/' in name or ep + os.sep in name for ep in _exclude_prefixes):
        _filtered_datas.append(item)
a.datas = _filtered_datas

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='光伏智云管理系统',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='豆包.ico',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='光伏智云管理系统',
)
