"""Fetch the command-line SDK and local ASR assets into this directory, not a system SDK."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess, hashlib, tarfile, zipfile, shutil, os, sys

ROOT = Path(__file__).resolve().parent
SDK = 'https://dl.google.com/android/repository/'
MAVEN = 'https://repo.maven.apache.org/maven2/'
SHERPA = 'https://github.com/k2-fsa/sherpa-onnx/releases/download/'
DOWNLOADS = [
    ('build/sdk/platform.zip', SDK+'platform-36_r02.zip','2c1a80dd4d9f7d0e6dd336ec603d9b5c55a6f576'),
    ('build/sdk/tools.zip', SDK+'build-tools_r36_windows.zip','f16ccffd34de8790dede813a6c7d8e2c11a27b50'),
    ('build/sdk/adb.zip', SDK+'platform-tools_r37.0.3-win.zip','7fea85bc18d0480bc81d3603952d666f49496e5a'),
    ('deps/asr/sherpa.aar',SHERPA+'v2.0.4/sherpa-onnx-static-link-onnxruntime-2.0.4.aar','0a8a733aeec4da28f0a22375606ee1c7d8b9c7125babd707a9a0d4e3a3975087'),
    ('deps/asr/kotlin.jar',MAVEN+'org/jetbrains/kotlin/kotlin-stdlib/2.2.21/kotlin-stdlib-2.2.21.jar','6558a3d233da56a20934b32159f9db5f86ed5816ef098f78a2c223dc6abb79dd'),
    ('build/whisper-base.tar.bz2',SHERPA+'asr-models/sherpa-onnx-whisper-base.tar.bz2','911b2083efd7c0dca2ac3b358b75222660dc09fb716d64fbfc417ba6c99ff3de'),
    ('deps/docs/pdfbox-android-2.0.27.0.aar',MAVEN+'com/tom-roush/pdfbox-android/2.0.27.0/pdfbox-android-2.0.27.0.aar','30277f879cfd571db2a137582c95516a0d4ea6778e945519bc58ca93d57d88c7'),
    ('build/docs/json.jar',MAVEN+'org/json/json/20240303/json-20240303.jar','3cf6cd6892e32e2b4c1c39e0f52f5248a2f5b37646fdfbb79a66b46b618414ed'),
]
def fetch(item):
    rel,url,digest=item
    file=ROOT/rel
    file.parent.mkdir(parents=True,exist_ok=True)
    if not file.exists():
        temp=str(file)+'.part'
        for attempt in range(12):
            cmd=['curl','-fsSL','--connect-timeout','25','-m','900','-C','-',url,'-o',temp]
            result=subprocess.run(cmd)
            if result.returncode == 0: break
            if result.returncode not in (18,28,35,52,55,56,92): result.check_returncode()
        result.check_returncode()
        os.replace(temp,file)
    algo='sha1' if digest and len(digest)==40 else 'sha256'
    with file.open('rb') as f: actual=hashlib.file_digest(f,algo).hexdigest()
    print(rel,file.stat().st_size,actual,flush=True)
    if digest and actual!=digest: raise ValueError(f'Checksum mismatch: {file}')
    if file.name.endswith('.zip'):
        with zipfile.ZipFile(file) as z:
            z.extractall(file.parent/file.stem)
    elif file.name.endswith('.tar.bz2'):
        dest=ROOT/'assets/asr'
        dest.mkdir(parents=True,exist_ok=True)
        with tarfile.open(file) as tar:
            for member in tar:
                name=Path(member.name).name
                if member.isfile() and name.endswith(('.int8.onnx','-tokens.txt')):
                    with tar.extractfile(member) as inp, (dest/name).open('wb') as out: shutil.copyfileobj(inp,out)
                    print(name,member.size,flush=True)
if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=5) as pool: list(pool.map(fetch,DOWNLOADS))
    subprocess.run([sys.executable,'-B',str(ROOT/'mt/fetch.py')],check=True)
