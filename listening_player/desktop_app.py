"""Native Windows/desktop application wrapper for Synchronized Listening Player."""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import pathlib
import sys
import threading
import time
import urllib.request

import webview

if getattr(sys, "frozen", False):
    PLAYER_DIR = pathlib.Path(sys.executable).resolve().parent
else:
    PLAYER_DIR = pathlib.Path(__file__).resolve().parent

if str(PLAYER_DIR) not in sys.path:
    sys.path.insert(0, str(PLAYER_DIR))

import server as srv

APP_TITLE = "同步精听播放器"
WINDOWS_APP_ID = "shiyi1290.SyncListeningPlayer.Desktop"
MUTEX_NAME = r"Local\SyncListeningPlayerDesktopApp"


def _focus_existing_window() -> bool:
    """If another desktop app window is already open, restore and bring it to front."""
    if os.name != "nt":
        return False
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, APP_TITLE)
        if hwnd:
            SW_RESTORE = 9
            user32.ShowWindow(hwnd, SW_RESTORE)
            user32.SetForegroundWindow(hwnd)
            return True
    except Exception:
        pass
    return False


def _acquire_single_instance_mutex():
    """Return mutex handle if this is the primary instance, or None if another instance is active."""
    if os.name != "nt":
        return object()
    kernel32 = ctypes.windll.kernel32
    ERROR_ALREADY_EXISTS = 183
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if handle and kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        kernel32.CloseHandle(handle)
        return None
    return handle


def _release_mutex(handle) -> None:
    if os.name == "nt" and handle:
        try:
            ctypes.windll.kernel32.CloseHandle(handle)
        except Exception:
            pass


def run_smoke_test(preferred_port: int) -> int:
    from scripts import question_parser

    if getattr(sys, "frozen", False):
        # Both optional readers must ship in the EXE, even when the ASR environment lacks them.
        from olefile import OleFileIO
        from pypdf import PdfReader

        assert callable(OleFileIO) and callable(PdfReader)
    assert question_parser.parse_questions_content("1. A) Yes B) No")["1"]["options"]["B"] == "No"
    srv.configure_background_streams()
    http_server, actual_port = srv.create_server("127.0.0.1", preferred_port)
    base = f"http://127.0.0.1:{actual_port}"

    srv_thread = threading.Thread(target=http_server.serve_forever, name="desktop-http", daemon=True)
    srv_thread.start()
    try:
        with urllib.request.urlopen(f"{base}/api/health", timeout=5) as r:
            health = json.loads(r.read().decode("utf-8"))
        assert health["ok"] is True and health["app"] == "sync-listening-player"

        with urllib.request.urlopen(f"{base}/", timeout=5) as r:
            html = r.read().decode("utf-8")
        assert r.status == 200 and "同步精听播放器" in html

        with urllib.request.urlopen(f"{base}/api/sets", timeout=5) as r:
            sets_payload = json.loads(r.read().decode("utf-8"))
        sets = sets_payload["sets"]
        assert isinstance(sets, list) and isinstance(sets_payload.get("projects"), list)
        assert all("question_count" in item and "has_answers" in item for item in sets)

        with urllib.request.urlopen(f"{base}/api/projects", timeout=5) as r:
            projs = json.loads(r.read().decode("utf-8"))["projects"]
        assert isinstance(projs, list)

        with urllib.request.urlopen(f"{base}/api/models/check", timeout=5) as r:
            mc = json.loads(r.read().decode("utf-8"))
        assert "ok" in mc

        with urllib.request.urlopen(f"{base}/api/languages", timeout=5) as r:
            langs = json.loads(r.read().decode("utf-8"))["languages"]
        assert len(langs) >= 8

        # A fresh clone has no recordings. Check the first playable track if present.
        track = next((s for s in sets if s.get("ready") and s.get("has_audio")), None)
        skip_count = 0
        if track:
            with urllib.request.urlopen(f"{base}/api/boundaries/{track['set_id']}", timeout=10) as r:
                bnd = json.loads(r.read().decode("utf-8"))
            assert isinstance(bnd.get("pause_skips"), list) and bnd.get("segments")
            skip_count = len(bnd["pause_skips"])

        print(
            f"DESKTOP_SMOKE_OK player_dir={srv.PLAYER_DIR} port={actual_port} sets={len(sets)} projects={len(projs)} langs={len(langs)} skips={skip_count} model_ok={mc['ok']}",
            flush=True,
        )
        return 0
    finally:
        http_server.shutdown()
        http_server.server_close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Synchronized Listening Desktop App")
    parser.add_argument("--port", type=int, default=8765, help="Preferred local HTTP port")
    parser.add_argument("--smoke-test", action="store_true", help="Run headless server/import verification and exit")
    args = parser.parse_args()

    if args.smoke_test:
        return run_smoke_test(args.port)

    if os.name == "nt":
        # The visible window belongs to pythonw.exe, not the launcher.
        # Match the AppUserModelID on both installed shortcuts before creating it.
        try:
            set_app_id = ctypes.WinDLL("shell32").SetCurrentProcessExplicitAppUserModelID
            set_app_id.argtypes = [ctypes.c_wchar_p]
            set_app_id.restype = ctypes.c_long
            set_app_id(WINDOWS_APP_ID)
        except (AttributeError, OSError):
            pass  # Still use the window icon if the shell API is unavailable.

    srv.configure_background_streams()

    mutex_handle = _acquire_single_instance_mutex()
    if mutex_handle is None:
        _focus_existing_window()
        return 0

    try:
        (PLAYER_DIR / f"{APP_TITLE}.exe.old").unlink(missing_ok=True)
    except OSError:
        pass

    http_server, actual_port = srv.create_server("127.0.0.1", args.port)
    url = f"http://127.0.0.1:{actual_port}/"
    srv.atomic_write_json(srv.STATE_FILE, {"pid": os.getpid(), "port": actual_port, "url": url})

    srv_thread = threading.Thread(target=http_server.serve_forever, name="desktop-http", daemon=True)
    srv_thread.start()

    window_ref: list = []

    def desktop_browse_dir(initial_dir: str | None) -> str:
        if not window_ref:
            return ""
        dialog_type = getattr(getattr(webview, "FileDialog", None), "FOLDER", getattr(webview, "FOLDER_DIALOG", 20))
        res = window_ref[0].create_file_dialog(dialog_type, directory=initial_dir or str(srv.MODELS_DIR))
        if isinstance(res, (list, tuple)) and res:
            return str(res[0])
        if isinstance(res, str):
            return res
        return ""

    srv.BROWSE_DIR_CALLBACK = desktop_browse_dir
    webview.settings["ALLOW_DOWNLOADS"] = True

    storage_dir = srv.PLAYER_DIR / ".webview_data"
    storage_dir.mkdir(parents=True, exist_ok=True)

    icon_path = srv.PLAYER_DIR / "assets" / "app_icon.ico"
    win = webview.create_window(
        title=APP_TITLE,
        url=url,
        width=1360,
        height=860,
        min_size=(960, 620),
        text_select=True,
    )
    window_ref.append(win)

    try:
        start_kwargs = {
            "gui": "edgechromium" if os.name == "nt" else None,
            "private_mode": False,
            "storage_path": str(storage_dir),
        }
        if icon_path.is_file():
            start_kwargs["icon"] = str(icon_path)
        webview.start(**{k: v for k, v in start_kwargs.items() if v is not None})
    finally:
        srv.BROWSE_DIR_CALLBACK = None
        http_server.shutdown()
        http_server.server_close()
        if srv.STATE_FILE.is_file():
            try:
                cur = json.loads(srv.STATE_FILE.read_text(encoding="utf-8"))
                if int(cur.get("pid") or -1) == os.getpid():
                    srv.STATE_FILE.unlink()
            except Exception:
                pass
        _release_mutex(mutex_handle)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
