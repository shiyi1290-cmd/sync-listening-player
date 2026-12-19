"""Optional headless playback checks. From the repository root:

    python -m pip install playwright
    python -m playwright install chromium
    python listening_player/tests/browser_playback.py

With Edge already installed, skip the browser download and add --channel msedge.
No recordings, models or existing library are required.
"""
import argparse
from contextlib import contextmanager
import json
import math
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import threading
import wave


def make_track(root, name, duration, last_end):
    sid = "custom_" + name
    audio = f"uploads/{sid}.wav"
    tone = b"".join(struct.pack("<h", int(1800 * math.sin(math.tau * 330 * i / 8000)))
                    for i in range(8000))
    with wave.open(str(root / audio), "wb") as wav:
        wav.setparams((1, 2, 8000, 0, "NONE", ""))
        wav.writeframes(tone * duration)
    track = {
        "set_id": sid, "title": name, "is_custom": True, "duration": duration,
        "audio_rel": audio, "pause_skips": [], "source_lang": "en", "target_lang": "zh",
        "segments": [
            {"id": 1, "start": 0.1, "end": 2.7, "en": "Where?", "zh": "哪里？"},
            {"id": 2, "start": 3, "end": last_end, "en": "At home.", "zh": "在家。"},
        ],
        "questions": {"1": {"options": {"A": "Home", "B": "Work"}, "answer": "A",
                            "evidence_seg_id": 2, "evidence_time": 3}},
    }
    (root / "data" / f"{sid}.json").write_text(json.dumps(track), encoding="utf-8")


@contextmanager
def isolated_server():
    source = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "listening_player"
        for folder in ("web", "scripts", "assets"):
            shutil.copytree(source / folder, root / folder, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy2(source / "server.py", root)
        (root / "uploads").mkdir()
        (root / "data").mkdir()
        make_track(root, "long", 24, 23)
        make_track(root, "exact", 6, 6)
        make_track(root, "tail", 6, 5.6)
        sys.path.insert(0, str(root))
        import server
        sys.path.pop(0)
        assert server.PLAYER_DIR == root.resolve()
        http, port = server.create_server("127.0.0.1", 0)
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{port}"
        finally:
            http.shutdown()
            thread.join()
            http.server_close()


def select(page, name):
    page.locator(f'.set-item-row[data-set-id="custom_{name}"] .set-item').click()
    page.wait_for_function("""name => {
        const a = document.querySelector('audio');
        return a.currentSrc.endsWith('/custom_' + name + '.wav') && a.readyState >= 1;
    }""", arg=name)


def at_time(page, seconds):
    page.wait_for_function("""t => {
        const a = document.querySelector('audio');
        return a.readyState >= 1 && !a.seeking && Math.abs(a.currentTime - t) < 0.05;
    }""", arg=seconds)


def seek(page, seconds):
    page.locator("#seek-slider").fill(str(seconds))
    at_time(page, seconds)


def bookmark(page):
    select(page, "long")
    seek(page, 13.5)
    page.reload()
    at_time(page, 13.5)
    select(page, "exact")
    select(page, "long")
    at_time(page, 0)  # Merely loading at zero must not erase the bookmark.
    page.reload()
    at_time(page, 13.5)
    seek(page, 0)  # An intentional seek to zero must still be saved.
    page.reload()
    page.wait_for_function("localStorage.getItem('cet6_player_pos_custom_long') === '0.00'")


def last_sentence(page):
    for name in ("exact", "tail"):
        select(page, name)
        page.locator('.seg-card[data-id="2"] .seg-body').click()
        page.wait_for_function("document.querySelector('audio').currentTime > 3.1")
        page.locator("#single-loop-btn").click()
        for _ in range(2):
            page.wait_for_function("document.querySelector('audio').currentTime > 5")
            page.wait_for_function("""() => {
                const a = document.querySelector('audio');
                return !a.paused && a.currentTime > 3.1 && a.currentTime < 4.9;
            }""")
        page.locator("#play-pause-btn").click()


def evidence_jump(page):
    for start, end, keep_loop in ((0.6, 1.9, False), (2.5, 4.8, True)):
        select(page, "exact")
        seek(page, start)
        page.locator("#ab-set-a-btn").click()
        seek(page, end)
        page.locator("#ab-set-b-btn").click()
        assert page.locator("#ab-set-b-btn.active").count() == 1
        page.locator(".q-evidence-chip").click()
        page.wait_for_function("""() => {
            const a = document.querySelector('audio');
            return !a.paused && a.currentTime > 3.15 && a.currentTime < 4.8;
        }""")
        assert page.locator("#ab-clear-btn").is_visible() == keep_loop
        page.locator("#play-pause-btn").click()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--channel", choices=("chromium", "msedge"))
    args = parser.parse_args()
    from playwright.sync_api import sync_playwright

    with isolated_server() as url, sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.channel, headless=True)
        for check in (bookmark, last_sentence, evidence_jump):
            page = browser.new_page(viewport={"width": 1440, "height": 940})
            page.set_default_timeout(8000)
            page.goto(url)
            check(page)
            page.close()
            print(f"PASS: {check.__name__}")
        browser.close()


if __name__ == "__main__":
    main()
