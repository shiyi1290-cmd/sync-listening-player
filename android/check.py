"""Verify the desktop baseline and public Android build without archived releases."""
from xml.etree import ElementTree
import argparse, hashlib, json, re, struct, subprocess, zipfile
from build import APK, ROOT, OUT, BT, DESKTOP, JAVA, DIST, sha

def baseline():
    for name in ('index.html','app.js','style.css'): assert (DESKTOP/'web'/name).is_file(), name
    subprocess.run(['node','--check',DESKTOP/'web/app.js'],check=True)
    source=(DESKTOP/'web/index.html').read_text(encoding='utf-8')
    assert 'id="left-sidebar"' in source and 'id="right-panel"' in source and '/device.js' not in source

def modified():
    manifest=ElementTree.parse(ROOT/'AndroidManifest.xml').getroot()
    android='{http://schemas.android.com/apk/res/android}'
    package=subprocess.check_output([BT/'aapt2.exe','dump','badging',APK.name],cwd=DIST).decode('utf-8')
    info=dict(re.findall(r"(\w+)='([^']+)'",package.splitlines()[0]))
    assert info['name']==manifest.get('package'), 'Unexpected package'
    for field in ('versionCode','versionName'):
        assert info[field]==manifest.get(android+field), f'APK differs from AndroidManifest.xml: {field}'
    with zipfile.ZipFile(APK) as z:
        assert z.testzip() is None
        assert len(z.namelist())==len(set(z.namelist()))
        assert not any(re.search(r'\.(key|jks|p12|pass)$|^assets/(uploads|jobs)/',f) for f in z.namelist())
        for abi in ('arm64-v8a','x86_64'):
            for lib in ('libsherpa-onnx-jni.so','libonnxruntime.so','libonnxruntime4j_jni.so'):
                buf=z.read(f'lib/{abi}/{lib}')
                h=struct.unpack_from('<Q',buf,32)[0]
                width,count=struct.unpack_from('<HH',buf,54)
                align=[struct.unpack_from('<Q',buf,h+i*width+48)[0] for i in range(count) if struct.unpack_from('<I',buf,h+i*width)[0]==1]
                assert align and min(align)>=16384
        for f in (ROOT/'assets').glob('*/*'):
            if f.is_file(): assert hashlib.sha256(z.read(f.relative_to(ROOT).as_posix())).hexdigest()==sha(f)
        assert json.loads(z.read('assets/catalog.json')) == {'sets': [], 'projects': []}
        assert not any(p.startswith(('assets/audio/', 'assets/data/', 'assets/subtitles/')) for p in z.namelist())
        for name in ('app.js','index.html','style.css','device.js','phone.js','phone.css'):
            assert z.read('assets/web/'+name)==(OUT/'web'/name).read_bytes()
        js=z.read('assets/web/app.js').decode()
        assert 'window.deviceImport' in js and '点播放继续' in js and '按空格继续' not in js
        assert '.mode-blind .review-segment' in z.read('assets/web/phone.css').decode()
        assert '离线重译' in z.read('assets/web/device.js').decode()
        for name in ('asr','mt'): assert len([x for x in z.namelist() if x.startswith('assets/'+name+'/')])==3
    sig=subprocess.check_output([JAVA,'-jar',BT/'lib/apksigner.jar','verify','--verbose',APK])
    assert b'v2): true' in sig and b'v3): true' in sig
    subprocess.run([BT/'zipalign.exe','-c','-P','16','4',APK.name],cwd=DIST,check=True)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('stage',nargs='?',choices=('baseline','modified'),default='modified')
    stage=cli.parse_args().stage
    baseline()
    if stage=='baseline':
        print('desktop OK')
    else:
        modified()
        print('APK OK')
