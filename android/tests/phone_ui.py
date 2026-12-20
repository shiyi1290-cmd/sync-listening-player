"""Touch layout regression, independent of a desktop server or the user's WebView data.

    python -B -X utf8 android/tests/phone_ui.py

Requires Playwright + Chromium. All requests are fulfilled in memory. The WAV is
silent; these tests exercise the HTML player, not an Android decoder or ASR.
"""
import io
from pathlib import Path
from urllib.parse import urlsplit
import wave

from playwright.sync_api import sync_playwright

ANDROID = Path(__file__).resolve().parents[1]
PLAYER = ANDROID.parent / "listening_player"
SHOTS = ANDROID / "build" / "ui"


def fixtures():
    rows = [dict(id=i+1, start=i, end=i+.9, en=f"Listening exercise {i+1}.",
                 zh=f"听力练习 {i+1}。", section="Practice", group="Part 1",
                 kind="speech", question_num=1 if i==37 else None) for i in range(160)]
    quiz = {"1": dict(section="Practice", group="Part 1", options={"A":"Yes","B":"No"},
                      answer="A", evidence_seg_id=38, evidence_time=37)}
    raw = dict(set_id="demo", title="Practice", duration=180, segments=rows,
               source_lang="en", target_lang="zh", pause_skips=[], questions=quiz)
    original = raw["set_id"]
    other = dict(raw, set_id="custom_phone", title="Daily news " * 12, questions={})
    data = {original: raw, other["set_id"]: other}
    catalog = {
        "projects": [{"id": "project_demo", "name": "练习", "track_count": 1}],
        "sets": [
            dict(set_id=name, title=item["title"], segment_count=len(item["segments"]),
                 question_count=len(item["questions"]), is_custom=name != original, ready=True,
                 duration=raw["duration"], audio_url="/audio/demo.wav", has_srt=True,
                 has_translation=True, project_id="project_demo" if name == original else "",
                 project_name="练习" if name == original else "")
            for name, item in data.items()
        ],
    }
    stream = io.BytesIO()
    with wave.open(stream, "wb") as f:
        f.setparams((1, 1, 8000, 0, "NONE", "NONE"))
        f.writeframes(bytes([128]) * (8000 * 180))
    return catalog, data, stream.getvalue()


def route_all(page, mobile=True, empty=False):
    catalog, data, wav = fixtures()
    web = PLAYER / "web"
    html = (web / "index.html").read_text(encoding="utf-8")
    if mobile:
        html = html.replace("</head>", '<link rel="stylesheet" href="/phone.css"></head>')
        html = html.replace("</body>", '<script src="/phone.js"></script></body>')

    def route(r):
        path = urlsplit(r.request.url).path
        if path == "/":
            return r.fulfill(content_type="text/html; charset=utf-8", body=html)
        if path in ("/app.js", "/style.css", "/phone.js", "/phone.css"):
            folder = ANDROID / "web" if "phone." in path else web
            return r.fulfill(path=folder / path[1:])
        if path == "/api/sets":
            return r.fulfill(json={"sets": []} if empty else catalog)
        if path.startswith("/api/data/"):
            return r.fulfill(json=data[Path(path).stem])
        if path == "/audio/demo.wav":
            # Allow seeking for the test transport, just like a range-capable server.
            offset = int(r.request.headers.get("range", "bytes=0-").split("=")[1].split("-")[0])
            return r.fulfill(status=206, content_type="audio/wav", body=wav[offset:],
                             headers={"Accept-Ranges": "bytes", "Content-Range":
                                      f"bytes {offset}-{len(wav)-1}/{len(wav)}"})
        return r.fulfill(json={"ok": True, "jobs": []})

    page.route("**/*", route)
    page.goto("https://phone.test/")
    page.wait_for_selector(".empty-state" if empty else ".seg-card", state="attached")


def check(page, label):
    bad = page.evaluate("""() => {
      const containers = document.querySelectorAll(
        'body,.workspace,.player-bar,.transcript-toolbar,.transcript-container,.app-header,' +
        '.modal-card,.sidebar,.sets-list,.questions-container,.import-modal-body,.manage-sets-list'
      );
      return [...containers].filter(el => el.clientWidth && el.scrollWidth > el.clientWidth + 2)
        .map(el => [el.id || el.className,el.clientWidth,el.scrollWidth]);
    }""")
    page.screenshot(path=SHOTS / f"{label}.png", animations="disabled")
    assert not bad, (label, bad)


def exercise(page, label):
    def tap(selector):
        page.locator(selector).first.tap(timeout=4500)

    def back():
        assert page.evaluate("phoneBack()")

    def shown(selector):
        assert page.locator(selector).first.is_visible(), (label, selector)

    page.wait_for_function("document.getElementById('audio-el').readyState >= 1")
    assert page.locator(".seg-card").count() > 100
    assert not page.locator("#left-sidebar").is_visible()
    assert not page.locator("#right-panel").is_visible()
    check(page, label)
    tap("#phone-speed")
    tap('[data-speed="1.25"]')
    assert page.evaluate("document.querySelector('audio').playbackRate") == 1.25
    tap("#play-pause-btn")
    page.wait_for_function("document.querySelector('audio').currentTime > 0.1")
    tap("#next-seg-btn")
    tap("#play-pause-btn")
    tap("#single-loop-btn")
    shown("#single-loop-btn.active")
    tap("#sentence-pause-btn")
    shown("#sentence-pause-btn.active")
    tap("#phone-ab")
    tap("#ab-set-a-btn")
    tap("#forward-btn")
    tap("#ab-set-b-btn")
    shown("#ab-set-b-btn.active")
    check(page, label + "_ab")
    tap("#ab-clear-btn")
    back()
    page.locator("#toast-banner").wait_for(state="hidden")
    tap('[data-mode="blind"]')
    tap(".reveal-btn")
    shown(".seg-card.revealed")
    tap('[data-mode="bilingual"]')
    tap(".star-btn")
    tap("#starred-filter-btn")
    assert page.locator(".seg-card").count() == 1
    tap("#starred-filter-btn")
    tap("#phone-search")
    page.fill("#transcript-search-input", "Listening")
    shown("#transcript-search-count")
    back()
    assert not page.locator("#transcript-search-input").is_visible()
    tap("#toggle-right-btn")
    shown(".q-card")
    tap(".opt-btn")
    tap("#grade-btn")
    shown("#score-banner")
    check(page, label + "_questions")
    tap("#reset-answers-btn")
    shown("#reset-confirm-modal")
    back()
    shown("#right-panel")
    tap(".q-evidence-chip")
    assert not page.locator("#right-panel").is_visible()
    tap("#toggle-left-btn")
    check(page, label + "_library")
    tap("#phone-outline")
    tap(".outline-item")
    assert not page.locator("#left-sidebar").is_visible()
    tap("#toggle-left-btn")
    tap("#phone-sets")
    tap("#new-project-btn")
    shown("#project-name-input")
    back()
    tap("#open-manage-btn")
    check(page, label + "_manage")
    tap(".manage-item-q-btn")
    tap("#questions-mode-paste-btn")
    shown("#questions-modal-textarea")
    check(page, label + "_attach")
    back()
    back()
    tap("#open-import-btn")
    check(page, label + "_import")
    tap("#import-questions-mode-btn")
    shown("#import-questions-textarea")
    page.locator("#import-translate-mode").scroll_into_view_if_needed()
    check(page, label + "_import_end")
    back()
    tap("#phone-more")
    tap("#theme-toggle-btn")
    check(page, label + "_options")
    back()
    check(page, label + "_dark")
    tap("#toggle-left-btn")
    page.locator(".set-item").last.tap()
    page.wait_for_selector("#toolbar-add-questions-btn")
    tap("#toolbar-add-questions-btn")
    shown("#questions-modal")
    back()
    assert not page.evaluate("phoneBack()")


if __name__ == "__main__":
    SHOTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        errors = []
        # Keep a baseline for the unmodified desktop frontend at a handset viewport.
        page = browser.new_page(viewport={"width": 390, "height": 844},
                                is_mobile=True, has_touch=True, locale="zh-CN")
        route_all(page, mobile=False)
        page.screenshot(path=SHOTS / "desktop-at-390.png")
        print("Desktop at 390px: visible side panels =", page.locator(".sidebar:visible").count())
        page.close()
        for width, height in [(390, 844), (320, 568), (844, 390), (600, 960)]:
            name = f"{width}x{height}"
            page = browser.new_page(viewport={"width": width, "height": height},
                                    is_mobile=True, has_touch=True, locale="zh-CN")
            page.set_default_timeout(8000)
            page.on("pageerror", lambda error: errors.append(str(error)))
            route_all(page)
            try:
                exercise(page, name)
            except Exception:
                page.screenshot(path=SHOTS / f"{name}_failure.png")
                print("JS errors:", errors)
                raise
            page.close()
            print(name, "PASS")
        page = browser.new_page(viewport={"width": 360, "height": 640},
                                is_mobile=True, has_touch=True, locale="zh-CN")
        page.on("pageerror", lambda error: errors.append(str(error)))
        route_all(page, empty=True)
        page.wait_for_selector("#phone-first-import", timeout=4000)
        check(page, "empty")
        page.tap("#phone-first-import")
        assert page.locator("#import-modal").is_visible()
        page.set_viewport_size({"width": 360, "height": 310})
        page.locator("#import-title-input").fill("离线练习")
        page.locator("#import-submit-btn").scroll_into_view_if_needed()
        check(page, "keyboard")
        assert page.evaluate("phoneBack()")
        page.close()
        print("Empty catalog + compact form PASS")
        assert not errors, errors
        browser.close()
