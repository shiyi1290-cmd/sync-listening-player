"""Compile the Android translator against the AAR, run real inference on a desktop JVM."""
from pathlib import Path
import os
import subprocess
import sys
import zipfile


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "build/mt"
subprocess.run([sys.executable, str(ROOT / "mt/fetch.py"), "--desktop", "--verify"], check=True)
with zipfile.ZipFile(ROOT / "deps/mt/onnxruntime-android-1.23.2.aar") as aar:
    (WORK / "ort-android.jar").write_bytes(aar.read("classes.jar"))
json = WORK / "json-20240303.jar"
compile_cp = os.pathsep.join(map(str, [WORK / "ort-android.jar", json]))
run_cp = os.pathsep.join(map(str, [WORK, WORK / "onnxruntime-1.23.2.jar", json]))
subprocess.run([os.environ.get("MT_JAVAC", "javac"), "-encoding", "UTF-8", "--release", "8",
                "-Xlint:-options", "-cp", compile_cp, "-d", str(WORK),
                str(ROOT / "src/cn/synclisten/player/Translator.java"), str(ROOT / "tests/mtSmoke.java")],
               check=True)
result = subprocess.run([os.environ.get("MT_JAVA", "java"), "-Dstdout.encoding=UTF-8", "-Xmx96m",
                         f"-Djava.io.tmpdir={WORK}", "-cp", run_cp, "cn.synclisten.player.mtSmoke",
                         str(ROOT / "assets/mt")], check=True, stdout=subprocess.PIPE, encoding="utf-8")
print(result.stdout, end="")
