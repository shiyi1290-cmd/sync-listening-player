"""Transcribe all 12 CET-6 listening audio files using PyAV + native Whisper long-form generate."""
import argparse
import json
import pathlib
import re
import time
import warnings

if __package__:
    from .languages import BY_CODE, SOURCES, sentences
    from .audio_boundaries import decode_audio_16k_mono, SR
else:
    from languages import BY_CODE, SOURCES, sentences
    from audio_boundaries import decode_audio_16k_mono, SR
import numpy as np

PLAYER_DIR = pathlib.Path(__file__).resolve().parent.parent
ROOT = PLAYER_DIR.parent
AUDIO_DIR = ROOT / "真题与听力"
RAW_DIR = PLAYER_DIR / "raw"

DATES = ("2026-06", "2025-12", "2025-06", "2024-12", "2024-06", "2023-12")
MODEL_ID = str(PLAYER_DIR / "models" / "whisper-large-v3-turbo")


def discover_sets():
    sets = []
    for date in DATES:
        for form in (1, 2):
            for ext in (".mp3", ".m4a"):
                p = AUDIO_DIR / date / f"第{form}套_听力{ext}"
                if p.exists():
                    y, m = date.split("-")
                    sets.append(
                        {
                            "set_id": f"{date}_set{form}",
                            "date": date,
                            "form": form,
                            "title": f"{y} 年 {int(m)} 月六级听力第 {form} 套",
                            "audio_path": p,
                            "audio_rel": f"{date}/第{form}套_听力{ext}",
                        }
                    )
                    break
    return sets


def detect_vad_regions(audio: np.ndarray, duration: float, *, merge_gap: float = 1.6):
    """Energy-based VAD to split long CET-6 exam pauses and avoid hallucinations."""
    if audio.size == 0:
        return [(0.0, duration)]

    hop = int(0.05 * SR)  # 50 ms
    n_frames = audio.size // hop
    if n_frames < 10:
        return [(0.0, duration)]

    trimmed = audio[: n_frames * hop].reshape(n_frames, hop)
    rms = np.sqrt(np.mean(trimmed * trimmed, axis=1))
    floor, voice = np.percentile(rms, [10, 95])
    thr = max(1e-6, .04 * voice, min(.5 * voice, 2.5 * floor))
    active = rms > thr

    intervals = []
    in_seg = False
    seg_start = 0
    for i, flag in enumerate(active):
        if flag and not in_seg:
            in_seg = True
            seg_start = i
        elif not flag and in_seg:
            in_seg = False
            intervals.append([seg_start * 0.05, i * 0.05])
    if in_seg:
        intervals.append([seg_start * 0.05, n_frames * 0.05])

    if not intervals:
        return [(0.0, duration)]

    # Keep longer pauses as independent decoding regions.
    merged = [intervals[0]]
    for st, en in intervals[1:]:
        if st - merged[-1][1] < merge_gap:
            merged[-1][1] = en
        else:
            merged.append([st, en])

    # Drop noise blips < 0.25s and pad 0.30s
    cleaned = []
    for st, en in merged:
        if (en - st) < 0.25:
            continue
        pst = max(0.0, st - 0.30)
        pen = min(duration, en + 0.30)
        if cleaned and pst <= cleaned[-1][1] + 0.2:
            cleaned[-1][1] = max(cleaned[-1][1], pen)
        else:
            cleaned.append([pst, pen])

    if not cleaned:
        return [(0.0, duration)]


    return [(round(st, 3), round(en, 3)) for st, en in cleaned]


def load_whisper():
    import torch
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if torch.cuda.is_available() else torch.float32
    processor = AutoProcessor.from_pretrained(MODEL_ID)
    try:
        model = AutoModelForSpeechSeq2Seq.from_pretrained(
            MODEL_ID, dtype=dtype, low_cpu_mem_usage=True, attn_implementation="sdpa"
        )
    except TypeError:
        model = AutoModelForSpeechSeq2Seq.from_pretrained(
            MODEL_ID, torch_dtype=dtype, low_cpu_mem_usage=True, attn_implementation="sdpa"
        )
    model.to(device)
    model.eval()
    return processor, model, device, dtype


def clean_text(t: str) -> str:
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\s+([,.!?;:。！？、，；：])", r"\1", t)
    return t


def split_segment_by_sentences(start: float, end: float, text: str):
    """Split a multi-sentence Whisper segment proportionally by character length."""
    text = clean_text(text)
    if not text:
        return []
    text = re.sub(
        r"\b(Conversation\s+(?:One|Two|1|2)|Passage\s+(?:One|Two|1|2)|Recording\s+(?:One|Two|Three|1|2|3))\s+(?=[A-Z])",
        r"\1. ",
        text,
    )
    parts = sentences(text)
    if len(parts) <= 1 or (end - start) < .1 * len(parts):
        return [{"start": round(start, 2), "end": round(max(start + 0.1, end), 2), "en": text}]
    total_chars = sum(max(1, len(p)) for p in parts)
    cur = start
    out = []
    for i, p in enumerate(parts):
        dur = (end - start) * (max(1, len(p)) / total_chars)
        nxt = end if i == len(parts) - 1 else min(end, cur + dur)
        out.append({"start": round(cur, 2), "end": round(max(cur + 0.1, nxt), 2), "en": p})
        cur = nxt
    return out


def detect_language(processor, model, device, dtype, audio, regions):
    """Detect once on up to 30 seconds of the initial VAD-positive regions."""
    import torch

    chunks = []
    remaining = 30 * SR
    for start, end in regions:
        chunk = audio[int(start * SR):int(end * SR)][:remaining]
        chunks.append(chunk)
        remaining -= len(chunk)
        if not remaining:
            break
    sample = np.concatenate(chunks) if chunks else audio[:30 * SR]
    features = processor(sample, sampling_rate=SR, return_tensors="pt").input_features
    with torch.inference_mode():
        token = int(model.detect_language(input_features=features.to(device, dtype=dtype))[0])
    code = processor.tokenizer.convert_ids_to_tokens(token).removeprefix("<|").removesuffix("|>")
    if not re.fullmatch("[a-z]{2,3}", code):
        raise ValueError("未检测到有效语种，请手动指定原文语言")
    return code


def transcribe_audio(processor, model, device: str, dtype, audio: np.ndarray, duration: float,
                     regions, source_lang="auto"):
    import torch

    if source_lang == "auto":
        source_lang = detect_language(processor, model, device, dtype, audio, regions)
    segments = []
    for r_st, r_en in regions:
        i0 = max(0, int(r_st * SR))
        i1 = min(audio.size, int(r_en * SR))
        if i1 - i0 < int(0.15 * SR):
            continue
        sub = audio[i0:i1]
        is_long = (sub.size / SR) > 30.0
        inputs = processor(
            sub,
            sampling_rate=SR,
            return_tensors="pt",
            return_attention_mask=True,
            truncation=not is_long,
            padding="longest" if is_long else "max_length",
        )
        input_features = inputs.input_features.to(device, dtype=dtype)
        attn_mask = inputs.attention_mask.to(device) if "attention_mask" in inputs else None

        with torch.inference_mode():
            out = model.generate(
                input_features,
                attention_mask=attn_mask,
                return_timestamps=True,
                return_segments=True,
                language=source_lang,
                task="transcribe",
            )

        raw_segs = out.get("segments", [[]])[0]
        for seg in raw_segs:
            txt = processor.tokenizer.decode(
                seg["tokens"],
                skip_special_tokens=True,
                clean_up_tokenization_spaces=False,
            )
            st = r_st + float(seg["start"])
            en = min(r_en, r_st + float(seg["end"]))
            if en <= st:
                en = min(r_en, st + 0.2)
            segments.extend(split_segment_by_sentences(st, en, txt))

    final_segs = []
    prev_end = 0.0
    for s in segments:
        st = max(prev_end, s["start"])
        en = max(st + 0.1, s["end"])
        if en > duration:
            en = round(duration, 2)
            st = min(st, max(0.0, en - 0.1))
        prev_end = en
        final_segs.append(
            {"id": len(final_segs) + 1, "start": round(st, 2), "end": round(en, 2), "en": s["en"], "zh": ""}
        )
    return final_segs


def main():
    warnings.filterwarnings("ignore")
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--source-lang", choices=SOURCES, default="auto")
    parser.add_argument("--target-lang", choices=tuple(BY_CODE), default="zh")
    args = parser.parse_args()

    sets = discover_sets()
    assert len(sets) == 12, f"Expected 12 sets, found {len(sets)}"
    processor, model, device, dtype = load_whisper()

    if args.smoke:
        target = sets[0]
        audio, dur = decode_audio_16k_mono(target["audio_path"], max_seconds=90.0)
        regions = detect_vad_regions(audio, dur)
        t0 = time.time()
        segs = transcribe_audio(processor, model, device, dtype, audio, dur, regions, args.source_lang)
        print(f"Smoke OK in {time.time()-t0:.2f}s, segs={len(segs)}")
        for s in segs[:12]:
            print(f"  [{s['id']:02d}] {s['start']:6.2f} -> {s['end']:6.2f} | {s['en']}")
        return

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for idx, info in enumerate(sets, 1):
        out_path = RAW_DIR / f"{info['set_id']}.json"
        if out_path.exists() and not args.force:
            print(f"[{idx}/12] Skip existing {out_path.name}", flush=True)
            continue

        t0 = time.time()
        audio, duration = decode_audio_16k_mono(info["audio_path"])
        regions = detect_vad_regions(audio, duration)
        lang = args.source_lang
        if lang == "auto":
            lang = detect_language(processor, model, device, dtype, audio, regions)
        segs = transcribe_audio(processor, model, device, dtype, audio, duration, regions, lang)
        payload = {
            "set_id": info["set_id"],
            "date": info["date"],
            "form": info["form"],
            "title": info["title"],
            "audio_rel": info["audio_rel"],
            "duration": duration,
            "source_lang": lang,
            "target_lang": args.target_lang,
            "segments": segs,
        }
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(
            f"[{idx}/12] {info['set_id']} done in {time.time()-t0:.1f}s: dur={duration:.1f}s, vad_regions={len(regions)}, segs={len(segs)}",
            flush=True,
        )


if __name__ == "__main__":
    main()
