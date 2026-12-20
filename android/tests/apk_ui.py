"""Exercise the APK UI using a simulated Android bridge, synthetic quiz and silent WAV."""
from pathlib import Path
from urllib.parse import urlsplit
import json, zipfile
from playwright.sync_api import sync_playwright
from phone_ui import fixtures
from xml.etree import ElementTree

root=Path(__file__).resolve().parents[1]
version=ElementTree.parse(root/'AndroidManifest.xml').getroot().get('{http://schemas.android.com/apk/res/android}versionName')
with zipfile.ZipFile(root/f'dist/SyncListeningPlayer-{version}-Android.apk') as z, sync_playwright() as pw:
    catalog=json.loads(z.read('assets/catalog.json'))
    assert catalog=={'sets': [], 'projects': []}
    samples,data,wav=fixtures()
    (root/'build/ui').mkdir(parents=True,exist_ok=True)
    browser=pw.chromium.launch(headless=True)
    page=browser.new_page(viewport=dict(width=390,height=844),is_mobile=True,has_touch=True,locale='zh-CN')
    page.set_default_timeout(12000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.add_init_script('const catalog = '+json.dumps(catalog)+';const languages='+z.read('assets/languages.json').decode()+''' ;
      window.Device={
        request(id,method,path,body) {
           let data = {ok:true,jobs:[],path:"OPUS"};
           if (path==="/api/sets") data=window.demo || catalog;
           if (path==="/api/languages") data=languages;
           if (path==="/api/import") {
              window.sent=JSON.parse(body);
              data={job_id:"one",status:"running",progress:5};
           }
           if(path==="/api/jobs/one") data={job_id:"one",status:"running",progress:31,message:"正在识别"};
           setTimeout(()=>deviceReply(id,200,JSON.stringify(data)),1);
        },
        selection(){return "local-token";}, exportSrt(id){window.exporting=id;}
      };''')
    def route(r):
        path=urlsplit(r.request.url).path
        if path.startswith('/api/data/'):
            return r.fulfill(json=data[Path(path).stem])
        if path.startswith('/audio/'):
            start=int(r.request.headers.get('range','bytes=0-')[6:].split('-')[0])
            return r.fulfill(status=206,body=wav[start:],content_type='audio/wav',
                  headers={'Accept-Ranges':'bytes','Content-Range':f'bytes {start}-{len(wav)-1}/{len(wav)}'})
        if path=='/':path='/index.html'
        mime={'.html':'text/html','.css':'text/css','.js':'application/javascript','.ico':'image/x-icon'}[Path(path).suffix]
        return r.fulfill(body=z.read('assets/web'+path),content_type=mime,headers={'Content-Security-Policy':
          "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; media-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-src 'none'; form-action 'none'"})
    page.route("**/*", route)
    def until(script):
        for i in range(120):
            if page.evaluate(script): return
            page.wait_for_timeout(100)
        raise AssertionError(script)
    page.goto('https://appassets.androidplatform.net/')
    try:
        page.wait_for_selector('#phone-first-import')
        page.screenshot(path=root/'build/ui/first-launch.png')
        page.tap('#phone-first-import')
        assert page.locator('#import-modal').is_visible()
        page.set_input_files('#import-file-input', dict(name='Listening-test.wav',mimeType='audio/wav',buffer=wav))
        page.tap('#import-questions-mode-btn')
        page.fill('#import-questions-textarea','1. A) Yes B) No\n答案：B')
        page.tap('#import-submit-btn')
        until('window.sent?.audio?.token === "local-token"')
        sent=page.evaluate('window.sent')
        assert sent['translate_mode']=='local' and sent['audio']['name']=='Listening-test.wav' and '答案' in sent['questions']
        assert 'api_key' not in sent
        until('document.querySelector("#import-progress-pct").textContent === "31%"')
        page.add_init_script('window.demo = '+json.dumps(samples)+';')
        page.reload()
        until("document.querySelectorAll('.seg-card').length > 100 && document.querySelector('audio').readyState >= 1")
        page.tap('#play-pause-btn')
        until("document.querySelector('audio').currentTime>0.3")
        page.tap('#next-seg-btn')
        page.tap('#play-pause-btn')
        page.screenshot(path=root/'build/ui/package.png')
        page.tap('#toggle-right-btn')
        page.locator('.opt-btn').first.tap()
        page.tap('#grade-btn')
        assert page.locator('#score-banner').is_visible()
        page.tap('#phone-close-exam')
        page.tap('#phone-more')
        page.tap('#srt-download-link')
        assert page.evaluate('window.exporting')==samples['sets'][0]['set_id']
        print('APK UI PASS: first launch, import request, progress, playback, sentence seek, grading, SRT request')
    finally:
        if errors:print('JS errors:',errors)
        page.screenshot(path=root/'build/ui/package-last.png')
        browser.close()
    assert not errors
