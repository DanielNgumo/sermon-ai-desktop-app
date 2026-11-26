# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller specification for Kikuyu Sermon Scripture Detection System.
Builds a standalone Windows desktop distribution folder for the church laptop.

Usage:
    pyinstaller kikuyu_scripture.spec
"""
from pathlib import Path

block_cipher = None

datas = [
    ('config.toml', '.'),
    ('data/kikuyu_bible.db', 'data'),
    ('data/aliases/aliases.csv', 'data/aliases'),
    ('data/numbers.csv', 'data'),
]

hiddenimports = [
    'faster_whisper',
    'ctranslate2',
    'webrtcvad',
    'rapidfuzz',
    'sounddevice',
    'soundfile',
    'numpy',
    'jiwer',
    'PySide6.QtCore',
    'PySide6.QtWidgets',
    'PySide6.QtGui',
    'app',
    'app.audio.capture',
    'app.vad.detector',
    'app.asr.engine',
    'app.text.normalizer',
    'app.refs.parser',
    'app.match.matcher',
    'app.decide.engine',
    'app.ui.operator_window',
    'app.ui.projection_window',
    'app.store.db',
    'app.pipeline.worker',
]

a = Analysis(
    ['app/main.py'],
    pathex=['.'],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['matplotlib', 'pandas', 'scipy', 'tkinter'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='KikuyuScriptureDetection',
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
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='KikuyuScriptureDetection',
)
