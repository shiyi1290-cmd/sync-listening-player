"""Fetch pinned OPUS weights and ONNX Runtime. Run from any directory."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import hashlib
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MODEL = ("https://huggingface.co/ukrbublik/opus-mt-en-zh-int8-shift-att/"
         "resolve/5222c3a40932f04a0864804a68c766746a7b7a56/")
MAVEN = "https://repo.maven.apache.org/maven2/"
ORT = MAVEN + "com/microsoft/onnxruntime/"
FILES = [
    ("assets/mt/encoder_model_quantized.onnx", MODEL, 52721400,
     "3bdd65acc5b1aa5f37c7fb4820b6f8a642a27db99fbc2a608568ed26c40c1636"),
    ("assets/mt/decoder_model_quantized.onnx", MODEL, 92838908,
     "819d5042e31d8c92395461d0315740a95d963c4a6780e7f9f3d23b56e86477d1"),
    ("assets/mt/tokenizer_runtime.json", MODEL, 3007050,
     "f9f425ee2bd2d4b91e4324673d18187e14d0f8b99c484db5e6adf0179d4ea887"),
    ("deps/mt/onnxruntime-android-1.23.2.aar", ORT + "onnxruntime-android/1.23.2/",
     30241654, "82048d1f462218adae4ba76477089ab0ba76093d84f733540066db1a8ba6b827"),
]
DESKTOP = [
    ("build/mt/onnxruntime-1.23.2.jar", ORT + "onnxruntime/1.23.2/",
     75255976, "e0ab4a1af57d2da09097202f2dfd691e390c82e81183314788ccde4cf7c3cc38"),
    ("build/mt/json-20240303.jar", MAVEN + "org/json/json/20240303/",
     78332, "3cf6cd6892e32e2b4c1c39e0f52f5248a2f5b37646fdfbb79a66b46b618414ed"),
]


def fetch(item, verify_only):
    relative, base, size, digest = item
    target = ROOT / relative

    def valid(path):
        if not path.is_file() or path.stat().st_size != size:
            return False
        h = hashlib.sha256()
        with path.open("rb") as source:
            for data in iter(lambda: source.read(1024 * 1024), b""):
                h.update(data)
        return h.hexdigest() == digest

    if valid(target):
        print("OK", relative, flush=True)
        return
    if verify_only:
        raise SystemExit(f"Missing or invalid: {relative}")
    target.parent.mkdir(parents=True, exist_ok=True)
    step = 8 * 1024 * 1024
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        def part(start):
            end = min(size, start + step) - 1
            out = Path(tmp) / str(start)
            subprocess.run(["curl", "-fsSL", "--retry", "4", "--retry-all-errors",
                            "--connect-timeout", "20", "--max-time", "180",
                            "--range", f"{start}-{end}", "-o", str(out), base + target.name],
                           check=True)
            if out.stat().st_size != end - start + 1:
                raise IOError(f"Unexpected range size: {target.name} {start}-{end}")
            return out

        assembled = Path(tmp) / "assembled"
        with ThreadPoolExecutor(max_workers=4) as pool, assembled.open("wb") as dest:
            for block in pool.map(part, range(0, size, step)):
                with block.open("rb") as source:
                    shutil.copyfileobj(source, dest)
        if not valid(assembled):
            raise IOError(f"Checksum mismatch: {relative}")
        assembled.replace(target)
    print("OK", relative, flush=True)


if __name__ == "__main__":
    options = argparse.ArgumentParser()
    options.add_argument("--desktop", action="store_true", help="include Java smoke test dependencies")
    options.add_argument("--verify", action="store_true", help="check local files without connecting")
    args = options.parse_args()
    for entry in FILES + (DESKTOP if args.desktop else []):
        fetch(entry, args.verify)
