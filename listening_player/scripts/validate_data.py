"""Validate all 12 synchronized CET-6 listening JSON and SRT files."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
AUDIO_DIR = ROOT / "真题与听力"
PLAYER_DIR = ROOT / "listening_player"
DATA_DIR = PLAYER_DIR / "data"
SUB_DIR = PLAYER_DIR / "subtitles"
DATES = ("2026-06", "2025-12", "2025-06", "2024-12", "2024-06", "2023-12")


def main() -> int:
    errors = 0
    warnings = 0
    total_segs = 0

    for date in DATES:
        for form in (1, 2):
            sid = f"{date}_set{form}"
            jp = DATA_DIR / f"{sid}.json"
            sp = SUB_DIR / f"{sid}.srt"
            if not jp.is_file():
                print(f"[ERR] {sid}: missing {jp}")
                errors += 1
                continue
            if not sp.is_file():
                print(f"[ERR] {sid}: missing {sp}")
                errors += 1
                continue

            d = json.loads(jp.read_text(encoding="utf-8"))
            dur = float(d.get("duration", 0))
            audio_rel = d.get("audio_rel", "")
            audio_path = AUDIO_DIR / audio_rel
            if not audio_rel or not audio_path.is_file():
                print(f"[ERR] {sid}: missing audio {audio_path}")
                errors += 1

            segs = d.get("segments", [])
            if not segs:
                print(f"[ERR] {sid}: empty segments")
                errors += 1
                continue

            total_segs += len(segs)
            prev_start = -1.0
            q_nums = set()
            seg_by_id = {}
            for idx, s in enumerate(segs, 1):
                if s.get("id") != idx:
                    print(f"[ERR] {sid} seg#{idx}: non-monotonic id {s.get('id')} != {idx}")
                    errors += 1
                seg_by_id[idx] = s
                st = float(s["start"])
                en = float(s["end"])
                if not (0.0 <= st < en <= dur + 0.5):
                    print(f"[ERR] {sid} seg#{idx}: bad timestamps {st}->{en} (dur={dur})")
                    errors += 1
                if st < prev_start:
                    print(f"[ERR] {sid} seg#{idx}: non-monotonic start {st} < {prev_start}")
                    errors += 1
                prev_start = st
                if en - st > 25.0:
                    print(f"[WARN] {sid} seg#{idx}: long segment {en - st:.1f}s ({s['en'][:40]})")
                    warnings += 1
                if not str(s.get("en", "")).strip() or not str(s.get("zh", "")).strip():
                    print(f"[ERR] {sid} seg#{idx}: empty en or zh")
                    errors += 1
                qn = s.get("question_num")
                if qn is not None:
                    q_nums.add(int(qn))

            qs = d.get("questions", {})
            missing_keys = [str(i) for i in range(1, 26) if str(i) not in qs]
            if missing_keys:
                print(f"[ERR] {sid}: missing questions metadata keys {missing_keys}")
                errors += 1
            ev_valid = 0
            for qk, qv in qs.items():
                opts = qv.get("options", {})
                if set(opts.keys()) != {"A", "B", "C", "D"} or any(not str(v).strip() for v in opts.values()):
                    print(f"[ERR] {sid} Q{qk}: bad options {opts}")
                    errors += 1
                if qv.get("answer") not in {"A", "B", "C", "D"}:
                    print(f"[ERR] {sid} Q{qk}: bad answer {qv.get('answer')}")
                    errors += 1
                exp = qv.get("explanation")
                if not isinstance(exp, dict):
                    print(f"[ERR] {sid} Q{qk}: missing explanation dict")
                    errors += 1
                else:
                    for req_k in ("translation", "location", "answer_detail"):
                        if not str(exp.get(req_k, "")).strip():
                            print(f"[ERR] {sid} Q{qk}: empty explanation.{req_k}")
                            errors += 1
                    ans_det = str(exp.get("answer_detail", "")).strip()
                    if ans_det and ans_det[0] != qv.get("answer"):
                        print(f"[ERR] {sid} Q{qk}: answer_detail {ans_det[:10]!r} != answer {qv.get('answer')!r}")
                        errors += 1
                ev_id = qv.get("evidence_seg_id")
                ev_time = qv.get("evidence_time")
                if ev_id not in seg_by_id:
                    print(f"[ERR] {sid} Q{qk}: invalid evidence_seg_id {ev_id!r}")
                    errors += 1
                else:
                    seg_start = float(seg_by_id[ev_id]["start"])
                    if ev_time is None or abs(float(ev_time) - seg_start) > 1e-6:
                        print(f"[ERR] {sid} Q{qk}: evidence_time {ev_time!r} != seg[{ev_id}].start {seg_start}")
                        errors += 1
                    else:
                        ev_valid += 1

            missing_spoken = [q for q in range(1, 26) if q not in q_nums]
            if missing_spoken:
                print(f"[WARN] {sid}: missing spoken question_num tags {missing_spoken}")
                warnings += 1

            srt_text = sp.read_text(encoding="utf-8")
            srt_blocks = [b for b in srt_text.strip().split("\n\n") if b.strip()]
            if len(srt_blocks) != len(segs):
                print(f"[ERR] {sid}: SRT block count {len(srt_blocks)} != segments {len(segs)}")
                errors += 1

            print(
                f"[OK] {sid:13s} | dur={dur:6.1f}s | segs={len(segs):3d} | srt={len(srt_blocks):3d} | q_tags={len(q_nums)}/25 | ev={ev_valid}/25 | audio={audio_rel}"
            )

    print(f"Summary: 12 sets checked, total_segments={total_segs}, errors={errors}, warnings={warnings}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
