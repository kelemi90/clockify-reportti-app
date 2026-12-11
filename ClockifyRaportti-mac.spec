# -*- mode: python ; coding: utf-8 -*-

a = Analysis(
    ['clockify_app.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[],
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
    name='ClockifyRaportti',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='ClockifyRaportti',
)

app = BUNDLE(
    coll,
    name='ClockifyRaportti.app',
    icon=None,
    bundle_identifier='fi.clockify.raportti',
    info_plist={
        'CFBundleName': 'Clockify-Raportti',
        'CFBundleDisplayName': 'Clockify-Raportti',
        'CFBundleShortVersionString': '1.0.0',
        'CFBundleVersion': '1.0.0',
        'NSHighResolutionCapable': True,
    },
)
