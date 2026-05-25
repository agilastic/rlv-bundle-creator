# -*- mode: python ; coding: utf-8 -*-

import shutil
import subprocess
import sys

def find_ffprobe():
    """Find ffprobe binary path."""
    if sys.platform == "win32":
        ffprobe = shutil.which("ffprobe.exe") or shutil.which("ffprobe")
    else:
        ffprobe = shutil.which("ffprobe")
    if ffprobe:
        return ffprobe
    raise FileNotFoundError("ffprobe not found. Install FFmpeg before building.")

ffprobe_path = find_ffprobe()
ffprobe_dest = "ffprobe.exe" if sys.platform == "win32" else "ffprobe"

a = Analysis(
    ['src/rlv_bundle_creator/app.py'],
    pathex=['src'],
    binaries=[(ffprobe_path, '.')],
    datas=[],
    hiddenimports=['rlv_bundle_creator', 'rlv_bundle_creator.rlv', 'rlv_bundle_creator.app', 'rlv_bundle_creator.ffmpeg'],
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
    name='RLV Bundle Creator',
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
    name='RLV Bundle Creator',
)
app = BUNDLE(
    coll,
    name='RLV Bundle Creator.app',
    icon=None,
    bundle_identifier=None,
)
