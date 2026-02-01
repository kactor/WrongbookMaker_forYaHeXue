# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['src\\app_gui.py'],
    pathex=[],
    binaries=[],
    datas=[('assets\\font.otf', 'assets'), ('assets\\lecture_map_template.txt', 'assets')],
    hiddenimports=['openpyxl', 'openpyxl.workbook', 'openpyxl.worksheet', 'pandas.io.excel._openpyxl'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='错题集生成器',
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
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='错题集生成器',
)
