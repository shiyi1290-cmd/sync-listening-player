"""Download local ASR (Whisper) and optional translation (Qwen) models into listening_player/models/."""
from __future__ import annotations

import argparse
import os
import pathlib
import sys
import urllib.error
import urllib.request

PLAYER_DIR = pathlib.Path(__file__).resolve().parent.parent
MODELS_DIR = PLAYER_DIR / "models"

MODELS = {
    "whisper": {
        "dir_name": "whisper-large-v3-turbo",
        "ms_repo": "AI-ModelScope/whisper-large-v3-turbo",
        "hf_repo": "openai/whisper-large-v3-turbo",
        "files": (
            "added_tokens.json",
            "config.json",
            "generation_config.json",
            "merges.txt",
            "normalizer.json",
            "preprocessor_config.json",
            "special_tokens_map.json",
            "tokenizer.json",
            "tokenizer_config.json",
            "vocab.json",
            "model.safetensors",
        ),
    },
    "qwen": {
        "dir_name": "Qwen2.5-1.5B-Instruct",
        "ms_repo": "Qwen/Qwen2.5-1.5B-Instruct",
        "hf_repo": "Qwen/Qwen2.5-1.5B-Instruct",
        "files": (
            "config.json",
            "generation_config.json",
            "merges.txt",
            "tokenizer.json",
            "tokenizer_config.json",
            "vocab.json",
            "model.safetensors",
        ),
    },
}


def download_file(url: str, dest: pathlib.Path, *, direct: bool) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    existing = dest.stat().st_size if dest.exists() else 0

    headers = {"User-Agent": "CET6-Listening-Player-Downloader/1.0"}
    if existing > 0:
        headers["Range"] = f"bytes={existing}-"

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({})) if direct else urllib.request.build_opener()
    req = urllib.request.Request(url, headers=headers)

    try:
        with opener.open(req, timeout=60) as resp:
            status = getattr(resp, "status", 200)
            total_hdr = resp.headers.get("Content-Length")
            total_part = int(total_hdr) if total_hdr and total_hdr.isdigit() else None

            if status == 200:
                existing = 0
                mode = "wb"
                total_size = total_part
            elif status == 206:
                mode = "ab"
                total_size = existing + total_part if total_part is not None else None
            else:
                raise RuntimeError(f"Unexpected HTTP {status} for {url}")

            downloaded = existing
            last_report = -1
            with dest.open(mode) as fp:
                while True:
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    fp.write(chunk)
                    downloaded += len(chunk)
                    if total_size:
                        pct = int(downloaded * 100 / total_size)
                        if pct >= last_report + 5 or pct == 100:
                            last_report = pct
                            mb = downloaded / (1024 * 1024)
                            tot_mb = total_size / (1024 * 1024)
                            print(f"  {dest.name}: {mb:.1f} / {tot_mb:.1f} MB ({pct}%)", flush=True)
    except urllib.error.HTTPError as exc:
        if exc.code == 416 and existing > 0:
            print(f"  {dest.name}: already complete ({existing / (1024 * 1024):.1f} MB)", flush=True)
            return
        raise


def download_model(key: str, source: str, direct: bool) -> None:
    spec = MODELS[key]
    target_dir = MODELS_DIR / spec["dir_name"]
    target_dir.mkdir(parents=True, exist_ok=True)
    if source == "modelscope":
        base = f"https://modelscope.cn/models/{spec['ms_repo']}/resolve/master"
    else:
        base = f"https://huggingface.co/{spec['hf_repo']}/resolve/main"

    print(f"\n==> Downloading {spec['dir_name']} from {source} -> {target_dir}", flush=True)
    for fname in spec["files"]:
        url = f"{base}/{fname}"
        dest = target_dir / fname
        print(f"[fetch] {fname}", flush=True)
        download_file(url, dest, direct=direct)
    print(f"[done] {spec['dir_name']} ready at {target_dir}", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Download local Whisper/Qwen models for CET-6 Listening Player")
    parser.add_argument("--model", choices=("whisper", "qwen", "all"), default="whisper", help="Which model(s) to download (default: whisper)")
    parser.add_argument("--source", choices=("modelscope", "huggingface"), default="modelscope", help="Download mirror (default: modelscope)")
    parser.add_argument("--use-proxy", action="store_true", help="Use system HTTP proxy instead of direct connection")
    args = parser.parse_args()

    keys = ("whisper", "qwen") if args.model == "all" else (args.model,)
    for k in keys:
        download_model(k, args.source, direct=not args.use_proxy)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
