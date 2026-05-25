"""Locate bundled ffprobe binary."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _is_frozen() -> bool:
    """Return True if running from a PyInstaller bundle."""
    return getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")


def get_ffprobe_path() -> str:
    """Return the path to ffprobe, preferring the bundled binary."""
    if _is_frozen():
        # PyInstaller extracts to sys._MEIPASS for onefile,
        # or places binaries alongside the exe for onedir/app bundles
        base = Path(sys._MEIPASS)  # type: ignore[attr-defined]

        if sys.platform == "win32":
            candidates = [base / "ffprobe.exe"]
        else:
            candidates = [base / "ffprobe"]

        # For macOS .app bundles, also check relative to executable
        if sys.platform == "darwin":
            exe_dir = Path(sys.executable).parent
            candidates.append(exe_dir / "ffprobe")
            # Check Frameworks directory (common for .app bundles)
            frameworks = exe_dir.parent / "Frameworks"
            candidates.append(frameworks / "ffprobe")

        for ffprobe in candidates:
            if ffprobe.exists():
                return str(ffprobe)

    # Fallback to system ffprobe
    return "ffprobe"
