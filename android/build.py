"""Build the standalone Android edition from the current desktop sources (Windows, Python 3.11+)."""
import hashlib, json, os, secrets, shutil, subprocess, zipfile, runpy, tempfile
from xml.etree import ElementTree
from pathlib import Path
from PIL import Image
import timeline, ui_text

ROOT=Path(__file__).resolve().parent
DESKTOP=ROOT.parent/'listening_player'
OUT=ROOT/'build'
SDK=OUT/'sdk'
BT=SDK/'tools/android-16'
API=SDK/'platform/android-36/android.jar'
DIST=ROOT/'dist'
VERSION=ElementTree.parse(ROOT/'AndroidManifest.xml').getroot().get('{http://schemas.android.com/apk/res/android}versionName')
APK=DIST/f'SyncListeningPlayer-{VERSION}-Android.apk'
JDK=Path(os.environ['JAVA_HOME'])/'bin'
JAVA=JDK/'java.exe'
ABIS=('arm64-v8a','x86_64')

def run(*args,**kw):
    # aapt2 on Windows expects ANSI-compatible arguments; the working tree may have a CJK name.
    if isinstance(args[0],Path) and args[0].name in ('aapt2.exe','zipalign.exe'):
        args=[args[0]]+[os.path.relpath(a,ROOT) if isinstance(a,Path) else a for a in args[1:]]
        kw['cwd']=ROOT
    subprocess.run(list(map(str,args)),check=True,**kw)
def compact(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'))
def sha(file):
    with file.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def web():
    dest=OUT/'web'
    dest.mkdir(parents=True,exist_ok=True)
    raw=DESKTOP/'web'
    html=(raw/'index.html').read_text(encoding='utf-8')
    js=(raw/'app.js').read_text(encoding='utf-8')
    def edit(text,src,new):
        if text.count(src)!=1: raise RuntimeError('Desktop interface changed: '+src)
        return text.replace(src,new)
    html=edit(html,'</head>','  <link rel="stylesheet" href="/phone.css">\n</head>')
    html=edit(html,'<script src="/app.js"></script>','<script src="/device.js"></script>\n  <script src="/app.js"></script>\n  <script src="/phone.js"></script>')
    js=edit(js,'  "use strict";','  "use strict";\n  const fetch = window.deviceFetch;')
    js=edit(js,'    initClientLifecycle();','    window.saveMobileProgress = () => savePlaybackPosition();')
    js=edit(js,'  function submitImportJob() {','  async function submitImportJob() {')
    # Preserve the exact File selected by the shared validation logic (and its Android token).
    for field in ['file','state.selectedTranscriptFile','state.selectedTranslationFile','state.selectedQuestionsFile','state.questionsModalFile']:
        js=edit(js,', '+field+', '+field+'.name);',', '+field+');')
    js=edit(js,'els.importTranslateMode.value = localStorage.getItem(STORAGE_KEYS.importTranslation) === "none" ? "none" : "local";',
        '''els.importTranslateMode.value = els.importTranslateMode.querySelector('[value="local"]').disabled ||
        localStorage.getItem(STORAGE_KEYS.importTranslation) === "none" ? "none" : "local";''')
    first=js.index('    const xhr = new XMLHttpRequest();')
    last=js.index('    xhr.send(formData);',first)+len('    xhr.send(formData);')
    js=js[:first]+'''    try {
      const res = await window.deviceImport(formData, apiKey, state.importQuestionsMode === "paste");
      const job = await res.json();
      if (!res.ok || !job.job_id) throw new Error(job.error || "导入失败，请重新选择文件。");
      updateImportJobUI(job);
      startJobPolling(job.job_id);
    } catch (err) {
      els.activeJobBanner.classList.add("hidden");
      els.importProgressBox.classList.add("hidden");
      setImportError(err.message || "文件读取失败");
    } finally {
      state.isUploadingImport = false;
      updateImportSubmitButton();
    }'''+js[last:]
    js=edit(js,'showToast(doneMsg + notes, notes ? 6500 : 3200);','showToast(doneMsg + notes + (job.translation_note || ""), notes || job.translation_note ? 6500 : 3200);')
    js=edit(js,'return Boolean(state.currentSetId && state.currentTargetLang &&','return Boolean(state.currentSetId && state.currentSourceLang === "en" && state.currentTargetLang === "zh" &&')
    js=edit(js,'    row.draggable = true;','    row.draggable = false;')
    js=edit(js,'已删除 ${deleted.length} 项音频及字幕（释放 ${formatFileSize(Number(data.freed_bytes || 0))}）','已从手机曲库移除 ${deleted.length} 项')
    js=edit(js,'setImportError(job.error || job.message || "生成失败");','els.importProgressBox.classList.add("hidden");\n        setImportError(job.error || job.message || "生成失败");')
    for s in ('[sec, grp]','[seg.section, seg.group]','[q.section, q.group]'):
        js=js.replace(s+'.filter(Boolean).join(" · ")','[...new Set('+s+'.filter(Boolean))].join(" · ")')
    for src,new in [
        ('每句播完自动暂停，按空格继续下一句','每句播完自动暂停，点播放继续下一句'),('点击或拖拽音频文件到此处（必选）','点按选择手机里的音频'),
        ('点击或拖拽题目/解析文件到此处','点按选择题目或解析文件'),('点击或拖入','点按选择'),('选择或拖拽','选择'),
        ('自动开启右侧「题目面板」','可在「题目」中作答'),('可拖入或点击 + 导入','点 + 导入'),('拖放到此处移至未分类','暂无未分类音频'),
        ('正在上传文件...','正在复制到手机曲库…'),('本地翻译已就绪，无需联网','已内置英译中模型，不用联网。长音频需要更多时间。'),
        ('解析现有时间轴并按实际语音边界校准','使用文件中的时间轴'),('仅删除音频与字幕文件，真题原卷 PDF 不受影响。','将从手机曲库移除，安装包中的资料不受影响。'),
        ('保存并开启题目面板','保存题目'),('将删除对应音频与字幕，真题原卷 PDF 会保留。','内置真题只会从手机曲库移除。'),
        ('请检查本地播放器服务是否正在运行','请检查文件是否可读')]:
        html=html.replace(src,new);js=js.replace(src,new)
    html,js=ui_text.adapt(html,timeline.adapt(js))
    js=edit(js,'      const revealBtn = card.querySelector(".reveal-btn");','''      if (canFillTranslations() && String(seg.en || "").trim()) {
        const track = state.currentSetId;
        window.attachReview(card, track, idx, seg, (translation, silent) => {
          if (track !== state.currentSetId || state.segments[idx] !== seg) return;
          seg.zh = translation;
          const zhEl = card.querySelector(".seg-zh");
          if (zhEl) {
            zhEl.classList.remove("seg-zh-empty", "missing-translation");
            zhEl.dataset.lang = state.currentTargetLang || "zh";
            zhEl.lang = zhEl.dataset.lang;
            zhEl.innerHTML = highlightText(translation, state.searchQuery);
          }
          syncLanguageUI();
          syncFillButton();
          if (!silent) showToast("已保存本句译文");
        });
      }
      const revealBtn = card.querySelector(".reveal-btn");''')
    (dest/'index.html').write_text(html,encoding='utf-8')
    (dest/'app.js').write_text(js,encoding='utf-8')
    shutil.copyfile(raw/'style.css',dest/'style.css')
    for name in ['device.js','phone.js','phone.css']:
        shutil.copyfile(ROOT/'web'/name,dest/name)
    for path in dest.glob('*.js'): run('node','--check',path)
    return dest

def content(out):
    langs=runpy.run_path(str(DESKTOP/'scripts/languages.py'))['LANGUAGES']
    out.writestr('assets/languages.json',compact({'languages':langs}))
    out.writestr('assets/catalog.json',compact(dict(sets=[],projects=[])))
    for sub,expected in [('asr',{'base-encoder.int8.onnx','base-decoder.int8.onnx','base-tokens.txt'}),
                         ('mt',{'encoder_model_quantized.onnx','decoder_model_quantized.onnx','tokenizer_runtime.json'})]:
        for name in sorted(expected):
            out.write(ROOT/'assets'/sub/name,'assets/'+sub+'/'+name,compress_type=zipfile.ZIP_STORED)
    for f in (ROOT/'mt').glob('*.txt'): out.write(f,'assets/licenses/mt/'+f.name)
    for f in (ROOT/'licenses').glob('*.txt'): out.write(f,'assets/licenses/'+f.name)
    out.write(ROOT.parent/'LICENSE','assets/licenses/desktop.txt')
    out.write(DESKTOP/'assets/app_icon.ico','assets/web/favicon.ico')

def build():
    OUT.mkdir(exist_ok=True);DIST.mkdir(exist_ok=True)
    frontend=web()
    resources=OUT/'res'
    shutil.copytree(ROOT/'res',resources,dirs_exist_ok=True)
    Image.open(DESKTOP/'assets/app_icon.ico').convert('RGBA').save(resources/'drawable/player.png')
    deps=ROOT/'deps'
    aars=[deps/'asr/sherpa.aar',deps/'docs/pdfbox-android-2.0.27.0.aar',deps/'mt/onnxruntime-android-1.23.2.aar']
    jars=[deps/'asr/kotlin.jar']
    work=Path(tempfile.mkdtemp(prefix='compile-',dir=OUT))
    for aar in aars:
        with zipfile.ZipFile(aar) as z:
            jar=work/(aar.stem+'.jar')
            jar.write_bytes(z.read('classes.jar'));jars.append(jar)
    res=work/'compiled.zip';apk=work/'app.apk'
    classes=work/'classes'; classes.mkdir()
    generated=work/'java'; generated.mkdir()
    run(BT/'aapt2.exe','compile','--dir',resources,'-o',res)
    run(BT/'aapt2.exe','link','--manifest',ROOT/'AndroidManifest.xml','--java',generated,'-I',API,'-o',apk,res)
    run(JDK/'javac.exe','-encoding','UTF-8','-source','8','-target','8','-bootclasspath',str(API)+os.pathsep+str(BT/'core-lambda-stubs.jar'),
        '-classpath',os.pathsep.join(map(str,jars)),'-d',classes,*sorted((ROOT/'src').rglob('*.java')),*generated.rglob('*.java'))
    with zipfile.ZipFile(work/'app.jar','w') as jar:
        for f in classes.rglob('*.class'): jar.write(f,f.relative_to(classes).as_posix())
    dex=work/'dex'; dex.mkdir()
    run(JAVA,'-Xmx3072m','-cp',BT/'lib/d8.jar','com.android.tools.r8.D8','--min-api','26','--release','--lib',API,
        '--output',dex,work/'app.jar',*jars)
    with zipfile.ZipFile(apk,'a',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for f in dex.glob('*.dex'):z.write(f,f.name)
        for aar in aars:
            with zipfile.ZipFile(aar) as lib:
                for f in lib.namelist():
                    if f.startswith('assets/') and not f.endswith('/'): z.writestr(f,lib.read(f))
                    if f.startswith('jni/') and f.endswith('.so') and f.split('/')[1] in ABIS:
                        z.writestr('lib/'+f[4:],lib.read(f),compress_type=zipfile.ZIP_STORED)
        for name in ('app.js','index.html','style.css','device.js','phone.js','phone.css'):
            z.write(frontend/name,'assets/web/'+name)
        content(z)
    aligned=work/'aligned.apk'
    run(BT/'zipalign.exe','-P','16','-f','4',apk,aligned)
    vault=Path(os.environ.get('SYNC_LISTENING_SIGNING_DIR', ROOT/'private'))
    vault.mkdir(exist_ok=True)
    key=vault/'app.p12'; password=vault/'local.pass'
    if not key.exists():
        if 'SYNC_LISTENING_SIGNING_DIR' in os.environ:
            raise FileNotFoundError('Expected an existing signing key in SYNC_LISTENING_SIGNING_DIR')
        if not password.exists():password.write_text(secrets.token_urlsafe(32),encoding='ascii')
        run(JDK/'keytool.exe','-genkeypair','-keystore',key,'-alias','listen','-storetype','PKCS12','-storepass:file',password,
            '-keyalg','RSA','-keysize','3072','-validity','10000','-dname','CN=Sync Listening Player, O=Local Android Build')
    signing=[JAVA,'-jar',BT/'lib/apksigner.jar']
    signed=work/'signed.apk'
    run(*signing,'sign','--ks',key,'--ks-pass','file:'+str(password),'--v4-signing-enabled','false','--out',signed,aligned)
    run(*signing,'verify','--verbose','--print-certs',signed)
    run(BT/'zipalign.exe','-c','-P','16','4',signed)
    target=APK
    os.replace(signed,target)
    print('APK',target,'bytes',target.stat().st_size,'sha256',sha(target))
    # Only remove intermediates created by this invocation. Keep compiled classes for the instrumented smoke test.
    apk.unlink(); aligned.unlink()
    (OUT/'last-build.txt').write_text(work.name,encoding='ascii')

if __name__=='__main__':
    build()
