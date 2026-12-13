"""Export synchronized bilingual CET-6 listening JSON into UTF-8 .srt subtitles."""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

PLAYER_DIR = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = PLAYER_DIR / "data"
SUBTITLES_DIR = PLAYER_DIR / "subtitles"


def format_srt_timestamp(seconds: float) -> str:
    total_ms = max(0, int(round(float(seconds) * 1000)))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def segments_to_srt(segments: list[dict]) -> str:
    blocks = []
    index = 1
    for seg in segments:
        start = float(seg.get("start", 0.0))
        end = float(seg.get("end", start + 0.1))
        if end <= start:
            end = start + 0.1

        en = str(seg.get("en") or "").strip()
        zh = str(seg.get("zh") or "").strip()
        lines = [line for line in (en, zh) if line]
        if not lines:
            continue

        ts_line = f"{format_srt_timestamp(start)} --> {format_srt_timestamp(end)}"
        blocks.append(f"{index}\n{ts_line}\n" + "\n".join(lines))
        index += 1

    return "\n\n".join(blocks) + ("\n" if blocks else "")


def export_one(set_id: str, data_dir: pathlib.Path = DATA_DIR, out_dir: pathlib.Path = SUBTITLES_DIR) -> pathlib.Path:
    src_path = data_dir / f"{set_id}.json"
    if not src_path.is_file():
        raise FileNotFoundError(f"Data JSON not found: {src_path}")

    payload = json.loads(src_path.read_text(encoding="utf-8"))
    segments = payload.get("segments")
    if not isinstance(segments, list):
        raise ValueError(f"Invalid 'segments' list in {src_path}")

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{set_id}.srt"
    srt_content = segments_to_srt(segments)
    out_path.write_text(srt_content, encoding="utf-8")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Export bilingual CET-6 listening JSON to SRT")
    parser.add_argument("set_ids", nargs="*", help="Set ID(s), e.g. 2026-06_set1")
    parser.add_argument("--all", action="store_true", help="Export all JSON files in data/")
    args = parser.parse_args()

    if args.all:
        if not DATA_DIR.is_dir():
            print(f"No data directory found at {DATA_DIR}", file=sys.stderr)
            return 1
        targets = [p.stem for p in sorted(DATA_DIR.glob("*.json"))]
        if not targets:
            print(f"No JSON files found in {DATA_DIR}", file=sys.stderr)
            return 1
    elif args.set_ids:
        targets = [s[:-5] if s.endswith(".json") else s for s in args.set_ids]
    else:
        parser.print_help()
        return 1

    errors = 0
    for set_id in targets:
        try:
            out_path = export_one(set_id)
            print(f"Exported {set_id} -> {out_path}")
        except Exception as exc:
            errors += 1
            print(f"Failed {set_id}: {exc}", file=sys.stderr)

    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
