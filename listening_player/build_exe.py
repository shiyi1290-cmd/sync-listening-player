"""Build standalone Windows desktop executable (同步精听播放器.exe) via PyInstaller."""
from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys

PLAYER_DIR = pathlib.Path(__file__).resolve().parent
BUILD_DIR = PLAYER_DIR / "build"
APP_NAME = "同步精听播放器"
ICON_PATH = PLAYER_DIR / "assets" / "app_icon.ico"
ENTRY_PATH = PLAYER_DIR / "desktop_app.py"


def main() -> int:
    if BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR, ignore_errors=True)
    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        APP_NAME,
        "--distpath",
        str(BUILD_DIR / "dist"),
        "--workpath",
        str(BUILD_DIR / "work"),
        "--specpath",
        str(BUILD_DIR),
        "--paths",
        str(PLAYER_DIR),
        "--hidden-import",
        "server",
        "--hidden-import",
        "scripts.languages",
        "--hidden-import",
        "scripts.question_parser",
        "--hidden-import",
        "scripts.document_text",
        "--hidden-import",
        "pypdf",
        "--hidden-import",
        "olefile",
        "--collect-all",
        "webview",
        "--collect-all",
        "pythonnet",
        "--collect-all",
        "clr_loader",
    ]
    for excluded in (
        "PyQt5",
        "PyQt6",
        "PySide2",
        "PySide6",
        "qtpy",
        "tkinter",
        "matplotlib",
        "numpy",
        "scipy",
        "pandas",
        "IPython",
        "notebook",
        "pytest",
    ):
        cmd.extend(["--exclude-module", excluded])
    if ICON_PATH.is_file():
        cmd.extend(["--icon", str(ICON_PATH)])
    cmd.append(str(ENTRY_PATH))

    print("Building desktop executable:", " ".join(cmd), flush=True)
    res = subprocess.run(cmd, cwd=str(PLAYER_DIR))
    if res.returncode != 0:
        return res.returncode

    built_exe = BUILD_DIR / "dist" / f"{APP_NAME}.exe"
    if not built_exe.is_file():
        print(f"Expected executable not found: {built_exe}", file=sys.stderr)
        return 1

    exe_path = PLAYER_DIR / f"{APP_NAME}.exe"
    old_exe = PLAYER_DIR / f"{APP_NAME}.exe.old"
    try:
        old_exe.unlink(missing_ok=True)
    except OSError:
        pass
    try:
        os.replace(built_exe, exe_path)
    except PermissionError:
        os.replace(exe_path, old_exe)
        os.replace(built_exe, exe_path)
        print(
            "Note: active running EXE renamed to .exe.old; new EXE installed cleanly without interrupting running session.",
            flush=True,
        )

    shutil.rmtree(BUILD_DIR, ignore_errors=True)
    print(f"Built OK: {exe_path} ({exe_path.stat().st_size / (1024 * 1024):.1f} MB)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
