# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['C:/Users/ebene/Desktop/O.R.B.I.T/backend/run_desktop.py'],
    pathex=['C:/Users/ebene/Desktop/O.R.B.I.T/backend'],
    binaries=[],
    datas=[('C:/Users/ebene/Desktop/O.R.B.I.T/backend/assets/orbit_icon.png', 'assets'), ('C:/Users/ebene/Desktop/O.R.B.I.T/backend/assets/fonts', 'assets/fonts')],
    hiddenimports=['sklearn.gaussian_process', 'sklearn.gaussian_process.kernels', 'asteval'],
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
    name='ORBIT',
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
    icon=['C:/Users/ebene/Desktop/O.R.B.I.T/backend/assets/favicon.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='ORBIT',
)
