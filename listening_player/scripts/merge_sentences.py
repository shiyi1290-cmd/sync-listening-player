"""Merge mid-sentence fragmented segments into complete natural sentences across all 12 CET-6 sets."""
import json
import pathlib
import re

PLAYER_DIR = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = PLAYER_DIR / "data"
REVIEW_DIR = PLAYER_DIR / "meta" / "merged_review"

DATES = ("2026-06", "2025-12", "2025-06", "2024-12", "2024-06", "2023-12")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")
TERM_PUNCT_RE = re.compile(r'[.!?。！？]["\'”’\)\]]*$')
Q_HEAD_RE = re.compile(r"^Question\s+\d+\.?$", re.I)
GROUP_HEAD_RE = re.compile(r"^(?:Conversation|Passage|Recording)\s+(?:One|Two|Three|1|2|3)\.?$", re.I)
PART_HEADS = {"Part 2.", "Section A.", "Section B.", "Section C."}


def join_zh(prev_zh: str, cur_zh: str, prev_en: str, is_q_head: bool) -> str:
    pz = prev_zh.strip()
    cz = cur_zh.strip()
    if not pz:
        return cz
    if not cz:
        return pz
    if is_q_head:
        pz_clean = re.sub(r"[。：:.]+$", "", pz)
        return f"{pz_clean}：{cz}"
    # If prev_en ended without sentence-final punctuation, strip trailing Chinese period before joining
    if not TERM_PUNCT_RE.search(prev_en.strip()):
        pz = re.sub(r"。+$", "", pz)
        if pz and not pz.endswith(("，", "、", "：", "；", "“", "（")):
            return f"{pz}{cz}"
        return f"{pz}{cz}"
    return f"{pz} {cz}" if CJK_RE.search(pz) is None else f"{pz}{cz}"


def merge_set(data_path: pathlib.Path, review_path: pathlib.Path):
    data = json.loads(data_path.read_text(encoding="utf-8"))
    segs = data["segments"]
    merged = []
    merged_flags = []

    for s in segs:
        if not merged:
            merged.append(dict(s))
            merged_flags.append(False)
            continue

        prev = merged[-1]
        same_ctx = (
            prev.get("section") == s.get("section")
            and prev.get("group") == s.get("group")
            and prev.get("kind") == s.get("kind")
            and prev.get("speaker") == s.get("speaker")
            and prev.get("question_num") == s.get("question_num")
        )
        gap = float(s["start"]) - float(prev["end"])
        prev_en = prev["en"].strip()
        cur_en = s["en"].strip()
        combined_dur = float(s["end"]) - float(prev["start"])

        has_cjk = bool(CJK_RE.search(prev_en))
        ends_sent = bool(TERM_PUNCT_RE.search(prev_en))
        is_q_head = prev.get("kind") == "question" and bool(Q_HEAD_RE.match(prev_en))
        is_part_head = prev.get("kind") == "direction" and prev_en in PART_HEADS
        is_group_head = bool(GROUP_HEAD_RE.match(prev_en))

        should_merge = (
            same_ctx
            and gap < 2.5
            and not has_cjk
            and not is_group_head
            and combined_dur <= 24.0
            and ((not ends_sent) or is_q_head or is_part_head)
        )

        if should_merge:
            prev["end"] = s["end"]
            prev["en"] = f"{prev_en} {cur_en}"
            prev["zh"] = join_zh(prev.get("zh", ""), s.get("zh", ""), prev_en, is_q_head)
            merged_flags[-1] = True
        else:
            merged.append(dict(s))
            merged_flags.append(False)

    # Renumber monotonically 1..N
    review_items = []
    for idx, (seg, was_merged) in enumerate(zip(merged, merged_flags), 1):
        seg["id"] = idx
        if was_merged:
            review_items.append(
                {
                    "id": idx,
                    "start": seg["start"],
                    "end": seg["end"],
                    "section": seg.get("section"),
                    "group": seg.get("group"),
                    "kind": seg.get("kind"),
                    "question_num": seg.get("question_num"),
                    "speaker": seg.get("speaker"),
                    "en": seg["en"],
                    "zh": seg["zh"],
                }
            )

    data["segments"] = merged
    data_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    review_path.write_text(json.dumps(review_items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return len(segs), len(merged), len(review_items)


def main():
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    tot_before = 0
    tot_after = 0
    tot_review = 0
    for date in DATES:
        for form in (1, 2):
            sid = f"{date}_set{form}"
            b, a, r = merge_set(DATA_DIR / f"{sid}.json", REVIEW_DIR / f"{sid}.json")
            tot_before += b
            tot_after += a
            tot_review += r
            print(f"{sid:13s}: {b:3d} -> {a:3d} segs ({r:3d} merged items to review)")
    print(f"TOTAL: {tot_before} -> {tot_after} segs ({tot_review} merged sentences)")


if __name__ == "__main__":
    main()
