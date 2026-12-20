"""Source-switch tests on a real Chromium media element with valid, broken and delayed sources.

From the project root: python -B -X utf8 android/tests/timeline_test.py
The response fixtures isolate WebView seek semantics, not Android's audio decoders.
"""
from pathlib import Path
from urllib.parse import urlsplit
import sys
from playwright.sync_api import sync_playwright
from phone_ui import fixtures, PLAYER, ANDROID
sys.path.insert(0, str(ANDROID))
from timeline import adapt


def check(browser, fixed):
    page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page.set_default_timeout(6000)
    catalog, samples, wav = fixtures()
    template = next(iter(samples.values()))
    tracks = ["broken", "clean", "third", "slow"]
    catalog["sets"] = [dict(catalog["sets"][0], title=k, set_id=k, audio_url="/audio/"+k) for k in tracks]
    catalog["projects"][0]["track_count"] = len(tracks)
    web = PLAYER / "web"
    js = (web / "app.js").read_text(encoding="utf-8")
    html = (web / "index.html").read_text(encoding="utf-8").replace("</head>", '<link rel="stylesheet" href="/phone.css"></head>')
    html = html.replace("</body>", '<script src="/phone.js"></script></body>')
    requests, errors = [], []

    def provide_audio(route):
        start = int(route.request.headers.get("range", "bytes=0-").split("=")[1].split("-")[0])
        route.fulfill(status=206, content_type="audio/wav", body=wav[start:],
                      headers={"Accept-Ranges": "bytes", "Content-Range": f"bytes {start}-{len(wav)-1}/{len(wav)}"})

    def serve(r):
        path = urlsplit(r.request.url).path
        if path == "/":
            return r.fulfill(content_type="text/html; charset=utf-8", body=html)
        if path == "/app.js":
            return r.fulfill(content_type="application/javascript", body=adapt(js) if fixed else js)
        if path in ("/style.css", "/phone.js", "/phone.css"):
            return r.fulfill(path=(ANDROID / "web" if "phone." in path else web) / path[1:])
        if path == "/api/sets":
            return r.fulfill(json=catalog)
        if path.startswith("/api/data/"):
            return r.fulfill(json=dict(template, set_id=Path(path).stem))
        if path == "/audio/broken":
            return r.fulfill(content_type="audio/mp4", body=b"not a media file")
        if path == "/audio/slow":
            requests.append(r)
            return
        if path.startswith("/audio/"):
            return provide_audio(r)
        return r.fulfill(json={"ok": True, "jobs": []})

    page.route("**/*", serve)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("https://phone.test/", wait_until="domcontentloaded")
    audio = page.locator("audio")

    def ready(k):
        page.wait_for_function("(key) => {let a=document.querySelector('audio'); return a.readyState>=1 && a.currentSrc.endsWith('/'+key) && !a.seeking}", arg=k)

    def select(k, wait=True):
        page.tap("#toggle-left-btn")
        page.tap(f'[data-set-id="{k}"] .set-item')
        if wait:
            ready(k)

    def seek(pos):
        page.locator("#seek-slider").evaluate("""(el,pos)=>{
          el.value=pos; for (const e of ['input','change']) el.dispatchEvent(new Event(e,{bubbles:true}));
        }""",pos)

    def clock():
        return audio.evaluate("a=>a.currentTime")

    page.wait_for_function("!!document.querySelector('audio').error")
    page.tap("#toggle-right-btn")
    page.locator(".q-evidence-chip").first.tap()
    select("clean")
    leaked = clock()
    seek(59)
    ready("clean")
    select("clean")
    page.wait_for_timeout(300)
    reselect = clock()
    print("fixed" if fixed else "baseline", f"failed seek -> fresh = {leaked:.2f}; selected again = {reselect:.2f}",flush=True)
    if not fixed:
        page.close()
        return
    assert leaked == 0 and abs(reselect - 59) < .1
    page.tap("#play-pause-btn")
    page.wait_for_function("document.querySelector('audio').currentTime>59.1")
    select("clean")
    assert audio.evaluate("a=>!a.paused && a.currentTime>59.1")
    page.tap("#play-pause-btn")
    prior = clock()
    select("third")
    assert clock() == 0
    seek(1.2)
    ready("third")
    select("clean")
    assert abs(clock() - prior) < .1
    select("third")
    assert abs(clock() - 1.2) < .1
    seek(17.5)
    ready("third")
    page.reload(wait_until="domcontentloaded")
    ready("third")
    assert abs(clock() - 17.5) < .1
    # A seek before metadata must not override either a different track or a later user seek.
    select("slow", False)
    page.wait_for_function("document.querySelector('audio').src.endsWith('/slow')")
    seek(88)
    assert clock() == 0
    select("clean")
    assert abs(clock() - prior) < .1
    page.evaluate("localStorage.setItem('cet6_player_pos_slow','83')")
    select("slow",False)
    page.wait_for_function("document.querySelector('audio').src.endsWith('/slow')")
    seek(75)
    seek(42)
    for _ in range(40):
        if len(requests)>=2:break
        page.wait_for_timeout(50)
    provide_audio(requests[-1])
    ready("slow")
    assert abs(clock() - 42) < .1
    assert not errors, errors
    print("PASS playing reselect, independent bookmarks, paused seek, cold reload, delayed metadata, manual priority")
    page.close()


if __name__=="__main__":
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        check(browser,False)
        check(browser,True)
        browser.close()
