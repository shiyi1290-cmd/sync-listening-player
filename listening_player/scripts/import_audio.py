"""Offline/API pipeline to import a new audio file and generate synchronized bilingual JSON + SRT."""
from __future__ import annotations

import argparse
from datetime import datetime
import gc
import json
import os
import pathlib
import re
import sys
import traceback
import urllib.error
import urllib.request
import warnings

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
PLAYER_DIR = SCRIPTS_DIR.parent
MODELS_DIR = PLAYER_DIR / "models"
LOCAL_CACHE_DIR = MODELS_DIR / ".cache"
LOCAL_CACHE_DIR.mkdir(parents=True, exist_ok=True)

for _cache_var in ("HF_HOME", "HUGGINGFACE_HUB_CACHE", "MODELSCOPE_CACHE", "TORCH_HOME", "XDG_CACHE_HOME"):
    os.environ.setdefault(_cache_var, str(LOCAL_CACHE_DIR))

import numpy as np

DATA_DIR = PLAYER_DIR / "data"
SUBTITLES_DIR = PLAYER_DIR / "subtitles"
QWEN_MODEL_DIR = MODELS_DIR / "Qwen2.5-1.5B-Instruct"

sys.path.insert(0, str(SCRIPTS_DIR))
import audio_boundaries
from directions import EXPLICIT_DIRECTION_RE, GROUP_HEAD_RE, protect_narration
import document_text
import export_srt
import question_parser
import text_align
from languages import BY_CODE, SOURCES, join_text, language_name
import transcribe_all as ta
from translation_quality import clean_translation, local_messages, translate_once, translation_script_ok

TERM_PUNCT_RE = re.compile(r'[.!?。！？]["\'”’」』）\)\]]*$')
Q_HEAD_RE = re.compile(r"^Question\s+\d+\.?$", re.I)
PART_HEADS = {"Part 2.", "Section A.", "Section B.", "Section C."}
ORPHAN_STANDALONE_RE = re.compile(r"^(?:Dr|Mr|Mrs|Ms|Prof|St)\.$")
ORPHAN_NUMBER_RE = re.compile(r"^[0-9]{1,2}\.$")
ORPHAN_DISCOURSE_RE = re.compile(r"^(?:Then|Now|Well),$")
ORPHAN_TRAILING_TITLE_RE = re.compile(r" (?:Dr|Mr|Mrs|Ms|Prof)\.$")

HALLUCINATION_RE = re.compile(
    r"^(?:thank you(?:\s+very much)?|thanks(?:\s+for\s+watching|\s+for\s+listening)?|you|so|bye|goodbye|\.+)$",
    re.I,
)

SECTION_RE = re.compile(r"\bSection\s+([ABC])\b", re.I)
GROUP_RE = re.compile(r"\b(Conversation|Passage|Recording)\s+(One|Two|Three|1|2|3)\b", re.I)
QUESTION_CUE_RE = re.compile(r"^(?:Questions?\s+)?Question\s+(\d{1,2})\b", re.I)
DIRECTIONS_RE = re.compile(r"\bDirections\s*:", re.I)

WORD_NUM_MAP = {
    "one": "One",
    "two": "Two",
    "three": "Three",
    "1": "One",
    "2": "Two",
    "3": "Three",
}

def translation_prompt(source_lang, target_lang):
    return (f"你是字幕翻译员。请将{language_name(source_lang)}原文准确、自然地翻译成"
            f"{language_name(target_lang)}。只返回译文，不加解释、编号或额外引号。")


def atomic_write_text(path: pathlib.Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + f".{os.getpid()}.tmp")
    tmp_path.write_text(content, encoding="utf-8")
    os.replace(tmp_path, path)


def write_status(
    status_path: pathlib.Path | None,
    *,
    job_id: str,
    set_id: str,
    title: str,
    status: str,
    stage: str,
    progress: int,
    message: str,
    error: str | None = None,
    segment_count: int | None = None,
    question_count: int | None = None,
    duration: float | None = None,
    metadata: dict | None = None,
) -> None:
    if status_path is None:
        return
    existing = {}
    if status_path.is_file():
        try:
            existing = json.loads(status_path.read_text(encoding="utf-8"))
        except Exception:
            existing = {}

    now_iso = datetime.now().isoformat(timespec="seconds")
    payload = {
        **(metadata or {}),
        "job_id": job_id or existing.get("job_id", ""),
        "set_id": set_id,
        "title": title,
        "status": status,
        "stage": stage,
        "progress": max(0, min(100, int(progress))),
        "message": message,
        "created_at": existing.get("created_at") or now_iso,
        "updated_at": now_iso,
    }
    if error is not None:
        payload["error"] = error
    elif "error" in existing and status == "error":
        payload["error"] = existing["error"]
    if segment_count is not None:
        payload["segment_count"] = segment_count
    if question_count is not None:
        payload["question_count"] = question_count
    if duration is not None:
        payload["duration"] = duration
    if existing.get("source_filename"):
        payload["source_filename"] = existing["source_filename"]
    if existing.get("translate_mode"):
        payload["translate_mode"] = existing["translate_mode"]
    if existing.get("project_id"):
        payload["project_id"] = existing["project_id"]

    atomic_write_text(status_path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def find_quietest_split_time(audio: np.ndarray, st: float, en: float) -> float:
    mid_lo = st + 0.35 * (en - st)
    mid_hi = st + 0.65 * (en - st)
    hop = int(0.05 * ta.SR)
    best_t = 0.5 * (st + en)
    best_rms = float("inf")
    t = mid_lo
    while t + 0.05 <= mid_hi:
        i0 = max(0, int(t * ta.SR))
        chunk = audio[i0 : i0 + hop]
        if chunk.size:
            rms = float(np.sqrt(np.mean(chunk * chunk)))
            if rms < best_rms:
                best_rms = rms
                best_t = t + 0.025
        t += 0.05
    return round(best_t, 3)


def split_region_recursive(
    audio: np.ndarray, st: float, en: float, max_dur: float = 24.0
) -> list[tuple[float, float]]:
    """Recursively split regions longer than max_dur at quietest 50ms midpoints with 0.15s overlap."""
    if en - st <= max_dur:
        return [(round(st, 3), round(en, 3))]
    split_t = find_quietest_split_time(audio, st, en)
    left_end = min(en, split_t + 0.15)
    right_start = max(st, split_t - 0.15)
    if left_end - st >= (en - st) - 0.5 or en - right_start >= (en - st) - 0.5:
        mid = round(0.5 * (st + en), 3)
        left_end = min(en, mid + 0.15)
        right_start = max(st, mid - 0.15)
    return split_region_recursive(audio, st, left_end, max_dur=max_dur) + split_region_recursive(
        audio, right_start, en, max_dur=max_dur
    )


def slice_mean_rms(audio: np.ndarray, st: float, en: float) -> float:
    i0 = max(0, int(st * ta.SR))
    i1 = min(audio.size, int(en * ta.SR))
    if i1 <= i0:
        return 0.0
    sub = audio[i0:i1]
    return float(np.sqrt(np.mean(sub * sub)))


def transcribe_slices(
    audio: np.ndarray,
    duration: float,
    regions: list[tuple[float, float]],
    on_progress=None,
    source_lang="auto",
    transcript=None,
    anchors=None,
    on_language=None,
) -> list[dict]:
    if not audio.size or not np.any(audio):
        raise ValueError("录音中没有声音，请检查音频文件。")
    import torch

    sub_slices: list[tuple[float, float]] = []
    for st, en in regions:
        sub_slices.extend(split_region_recursive(audio, st, en, max_dur=24.0))

    if not sub_slices:
        return []

    processor = None
    model = None
    raw_segments: list[dict] = []

    try:
        processor, model, device, dtype = ta.load_whisper()
        if source_lang == "auto":
            source_lang = ta.detect_language(processor, model, device, dtype, audio, regions)
            if transcript:
                hint = text_align.text_hint(transcript)
                # Unambiguous script beats a brief foreign-language intro.
                if hint in ("ja", "ko", "ru") or (hint == "zh" and source_lang != "ja"):
                    source_lang = hint
        if on_language:
            on_language(source_lang)
        if transcript and "start" in transcript[0]:
            return []
        fine = anchors is not None and hasattr(model.generation_config, "alignment_heads")
        if fine and hasattr(model, "set_attn_implementation"):
            model.set_attn_implementation("eager")
        # Estimate quiet silence floor across whole track for hallucination filtering
        hop = int(0.05 * ta.SR)
        n_frames = audio.size // hop
        silence_thr = 0.004
        if n_frames >= 10:
            trimmed = audio[: n_frames * hop].reshape(n_frames, hop)
            frame_rms = np.sqrt(np.mean(trimmed * trimmed, axis=1))
            silence_thr = max(0.0035, 1.5 * float(np.percentile(frame_rms, 10)))

        total_slices = len(sub_slices)
        for idx, (r_st, r_en) in enumerate(sub_slices, 1):
            # Only compare cues at a real slice boundary; repeated dialogue is legitimate.
            first_in_slice = True
            i0 = max(0, int(r_st * ta.SR))
            i1 = min(audio.size, int(r_en * ta.SR))
            if i1 - i0 < int(0.15 * ta.SR):
                continue

            sub = audio[i0:i1]
            inputs = processor(
                sub,
                sampling_rate=ta.SR,
                return_tensors="pt",
                return_attention_mask=True,
                truncation=True,
                padding="max_length",
            )
            input_features = inputs.input_features.to(device, dtype=dtype)
            attn_mask = inputs.attention_mask.to(device) if "attention_mask" in inputs else None

            with torch.inference_mode():
                options = dict(attention_mask=attn_mask, return_timestamps=True,
                               return_segments=True, language=source_lang, task="transcribe")
                try:
                    out = model.generate(input_features, return_token_timestamps=fine, **options)
                except (ValueError, TypeError, AttributeError, NotImplementedError):
                    if not fine:
                        raise
                    # Older Whisper builds expose only segment timestamps.
                    fine = False
                    out = model.generate(input_features, **options)

            seg_list = out.get("segments", [[]])[0]
            for seg in seg_list:
                txt = processor.tokenizer.decode(
                    seg["tokens"],
                    skip_special_tokens=True,
                    clean_up_tokenization_spaces=False,
                )
                st = r_st + float(seg["start"])
                en = min(r_en, r_st + float(seg["end"]))
                if en <= st:
                    en = min(r_en, st + 0.2)
                if anchors is not None:
                    pieces = []
                    if fine and "token_timestamps" in seg:
                        pending = []
                        for token, ts in zip(seg["tokens"].tolist(), seg["token_timestamps"].tolist()):
                            pending.append(token)
                            decoded = processor.tokenizer.decode(pending, skip_special_tokens=True,
                                                                 clean_up_tokenization_spaces=False)
                            if "�" not in decoded:
                                if decoded:
                                    pieces.append((decoded, r_st + ts))
                                pending.clear()
                    anchors.extend(text_align.token_anchors(txt, st, en, pieces))
                for piece in ta.split_segment_by_sentences(st, en, txt):
                    p_txt = piece["en"].strip()
                    if not p_txt:
                        continue
                    dur_p = piece["end"] - piece["start"]
                    if dur_p < 1.5 and HALLUCINATION_RE.match(p_txt):
                        if slice_mean_rms(audio, piece["start"], piece["end"]) <= silence_thr * 1.4:
                            continue
                    if first_in_slice and raw_segments:
                        last = raw_segments[-1]
                        if last["end"] > piece["start"] and ta.clean_text(last["en"]).casefold() == p_txt.casefold():
                            last["end"] = max(last["end"], piece["end"])
                            first_in_slice = False
                            continue
                    first_in_slice = False
                    raw_segments.append(piece)

            if on_progress is not None:
                on_progress(idx, total_slices)
    finally:
        del model
        del processor
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    # Deduplicate overlap boundary repeats and ensure monotonic non-overlapping bounds
    raw_segments.sort(key=lambda s: (s["start"], s["end"]))
    cleaned: list[dict] = []
    prev_end = 0.0
    for s in raw_segments:
        en_txt = s["en"].strip()
        if not en_txt:
            continue
        if cleaned:
            last = cleaned[-1]
            same_txt = en_txt.lower() == last["en"].lower()
            near_overlap = s["start"] < last["end"] - 0.15
            if same_txt and near_overlap:
                continue
        st = max(prev_end, float(s["start"]))
        en = max(st + 0.1, float(s["end"]))
        if en > duration:
            en = round(duration, 2)
            st = min(st, max(0.0, en - 0.1))
        prev_end = en
        cleaned.append(
            {
                "id": len(cleaned) + 1,
                "start": round(st, 2),
                "end": round(en, 2),
                "en": en_txt,
            }
        )
    return cleaned


def tag_segments(segs: list[dict]) -> list[dict]:
    """Detect CET-6 structural cues if present; otherwise assign clean general passage structure."""
    has_cet6_cues = any(
        SECTION_RE.search(s["en"]) or GROUP_RE.search(s["en"])
        or QUESTION_CUE_RE.match(s["en"].strip()) or DIRECTIONS_RE.match(s["en"].strip())
        for s in segs
    )
    if not has_cet6_cues:
        tagged = []
        for s in segs:
            item = dict(s)
            item["section"] = "听力正文"
            item["group"] = ""
            item["kind"] = "passage"
            item["speaker"] = None
            item["question_num"] = None
            tagged.append(item)
        return tagged

    cur_section = "听力正文"
    cur_group = ""
    in_directions = False
    tagged = []
    for s in segs:
        txt = s["en"].strip()
        sec_m = SECTION_RE.search(txt)
        grp_m = GROUP_RE.search(txt)
        q_m = QUESTION_CUE_RE.match(txt)
        is_group_heading = bool(GROUP_HEAD_RE.match(txt))
        is_explicit_dir = bool(
            EXPLICIT_DIRECTION_RE.search(txt)
            or DIRECTIONS_RE.search(txt)
            or txt in PART_HEADS
            or txt.lower().startswith(("questions ", "now listen", "now the news", "when you hear a question", "directions"))
        )

        if sec_m:
            cur_section = f"Section {sec_m.group(1).upper()}"
            cur_group = ""
            in_directions = True
        elif not cur_group and is_explicit_dir and cur_section == "听力正文":
            cur_section = "Directions"
            in_directions = True

        if grp_m:
            kind_word = grp_m.group(1).capitalize()
            num_word = WORD_NUM_MAP.get(grp_m.group(2).lower(), grp_m.group(2))
            cur_group = f"{kind_word} {num_word}"
            in_directions = False

        if q_m:
            kind = "question"
            in_directions = False
        elif is_group_heading or is_explicit_dir or in_directions:
            kind = "direction"
        else:
            kind = "passage"

        q_num = int(q_m.group(1)) if q_m else None
        item = dict(s)
        item["section"] = cur_section
        item["group"] = cur_group
        item["kind"] = kind
        item["speaker"] = None
        item["question_num"] = q_num
        tagged.append(item)
    protect_narration(tagged)
    return tagged


def merge_complete_sentences(segs: list[dict], duration: float, source_lang="en") -> list[dict]:
    """Merge fragmented sub-sentence chunks into complete natural sentences."""
    if not segs:
        return []

    merged: list[dict] = []
    for s in segs:
        if not merged:
            merged.append(dict(s))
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

        ends_sent = bool(TERM_PUNCT_RE.search(prev_en))
        is_q_head = prev.get("kind") == "question" and bool(Q_HEAD_RE.match(prev_en))
        is_part_head = prev.get("kind") == "direction" and prev_en in PART_HEADS
        is_group_head = bool(GROUP_HEAD_RE.match(prev_en))
        is_orphan = bool(
            ORPHAN_STANDALONE_RE.match(prev_en)
            or ORPHAN_NUMBER_RE.match(prev_en)
            or ORPHAN_DISCOURSE_RE.match(prev_en)
            or ORPHAN_TRAILING_TITLE_RE.search(prev_en)
        )

        if is_q_head and s["kind"] == "passage" and gap < 1.6:
            same_ctx = True
        should_merge = (
            same_ctx
            and gap < 2.5
            and not is_group_head
            and combined_dur <= 24.0
            and ((not ends_sent) or is_q_head or is_part_head or is_orphan)
        )

        if should_merge:
            prev["end"] = round(min(duration, float(s["end"])), 2)
            prev["en"] = join_text([prev_en, cur_en], source_lang)
        else:
            merged.append(dict(s))

    for idx, seg in enumerate(merged, 1):
        seg["id"] = idx
        st = max(0.0, min(duration, float(seg["start"])))
        en = max(st + 0.1, min(duration, float(seg["end"])))
        if en > duration:
            en = round(duration, 2)
            st = min(st, max(0.0, en - 0.1))
        seg["start"] = round(st, 2)
        seg["end"] = round(en, 2)
        seg.setdefault("zh", "")
    return merged


def _resolve_local_translation_dir(model_dir: pathlib.Path | str | None) -> pathlib.Path:
    if model_dir and str(model_dir).strip():
        return pathlib.Path(model_dir).resolve()
    if QWEN_MODEL_DIR.is_dir():
        return QWEN_MODEL_DIR.resolve()
    if MODELS_DIR.is_dir():
        for child in sorted(MODELS_DIR.iterdir(), key=lambda p: p.name.lower()):
            if not child.is_dir() or child.name.startswith("."):
                continue
            cfg_path = child / "config.json"
            if not cfg_path.is_file():
                continue
            try:
                cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
                mtype = str(cfg.get("model_type") or "").lower()
                archs = [str(a) for a in (cfg.get("architectures") or [])]
                if mtype == "whisper" or any("Whisper" in a or "SpeechSeq2Seq" in a for a in archs):
                    continue
                if any(p.suffix.lower() in (".safetensors", ".bin") for p in child.iterdir() if p.is_file()):
                    return child.resolve()
            except Exception:
                continue
    return QWEN_MODEL_DIR.resolve()


def translate_local_qwen(
    segs: list[dict],
    model_dir: pathlib.Path | str | None = None,
    on_progress=None, source_lang="en", target_lang="zh",
) -> None:
    if not segs or source_lang == target_lang:
        return
    resolved_dir = _resolve_local_translation_dir(model_dir)
    if not resolved_dir.is_dir():
        raise FileNotFoundError(f"未找到本地翻译模型目录: {resolved_dir}")

    cfg_path = resolved_dir / "config.json"
    is_seq2seq = False
    if cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            is_seq2seq = bool(cfg.get("is_encoder_decoder"))
        except Exception:
            is_seq2seq = False

    import torch
    from transformers import AutoModelForCausalLM, AutoModelForSeq2SeqLM, AutoTokenizer

    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    if device.startswith("cuda"):
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    else:
        dtype = torch.float32

    tokenizer = None
    model = None
    try:
        tokenizer = AutoTokenizer.from_pretrained(str(resolved_dir))
        if is_seq2seq:
            try:
                model = AutoModelForSeq2SeqLM.from_pretrained(
                    str(resolved_dir),
                    dtype=dtype,
                    low_cpu_mem_usage=True,
                )
            except TypeError:
                model = AutoModelForSeq2SeqLM.from_pretrained(
                    str(resolved_dir),
                    torch_dtype=dtype,
                    low_cpu_mem_usage=True,
                )
            model.to(device)
            model.eval()

            batch_size = 16 if device.startswith("cuda") else 4
            total = len(segs)
            for start_idx in range(0, total, batch_size):
                batch = segs[start_idx : start_idx + batch_size]
                texts = [seg["en"] for seg in batch]
                inputs = tokenizer(texts, return_tensors="pt", padding=True, truncation=True).to(device)
                with torch.inference_mode():
                    out = model.generate(**inputs, max_new_tokens=256)
                decoded = tokenizer.batch_decode(out, skip_special_tokens=True)
                for seg, zh in zip(batch, decoded):
                    seg["zh"] = clean_translation(zh)
                if on_progress is not None:
                    on_progress(min(total, start_idx + len(batch)), total)
            return

        tokenizer.padding_side = "left"
        if tokenizer.pad_token_id is None:
            tokenizer.pad_token_id = tokenizer.eos_token_id

        try:
            model = AutoModelForCausalLM.from_pretrained(
                str(resolved_dir),
                dtype=dtype,
                low_cpu_mem_usage=True,
            )
        except TypeError:
            model = AutoModelForCausalLM.from_pretrained(
                str(resolved_dir),
                torch_dtype=dtype,
                low_cpu_mem_usage=True,
            )
        model.to(device)
        model.eval()

        has_chat_template = bool(getattr(tokenizer, "chat_template", None))

        def translate_batch(batch, *, retry=False):
            prompts = []
            for seg in batch:
                original = seg["en"]
                if has_chat_template:
                    messages = local_messages(original, source_lang, target_lang, retry, seg.get("previous", ""))
                    prompts.append(
                        tokenizer.apply_chat_template(
                            messages, tokenize=False, add_generation_prompt=True
                        )
                    )
                else:
                    prompts.append(f"{translation_prompt(source_lang, target_lang)}\n原文：{original}\n译文：")

            inputs = tokenizer(prompts, return_tensors="pt", padding=True).to(device)
            input_len = inputs["input_ids"].shape[1]
            # Bound runaway decoding on tiny cues without truncating the source.
            max_tokens = min(256, max(48, 3 * max(len(s["en"]) for s in batch) + 24))
            with torch.inference_mode():
                out = model.generate(
                    **inputs,
                    max_new_tokens=max_tokens,
                    do_sample=False,
                    pad_token_id=tokenizer.pad_token_id,
                )

            gen_tokens = out[:, input_len:]
            decoded = tokenizer.batch_decode(gen_tokens, skip_special_tokens=True)
            eos = model.generation_config.eos_token_id
            stops = set(eos if isinstance(eos, (tuple, list)) else [eos])
            for seg, zh, tokens in zip(batch, decoded, gen_tokens):
                capped = len(tokens) == max_tokens and not stops.intersection(tokens.tolist())
                seg["zh"] = "" if capped else clean_translation(zh)

        batch_size = 12 if device.startswith("cuda") else 4
        total = len(segs)
        for start_idx in range(0, total, batch_size):
            batch = segs[start_idx : start_idx + batch_size]
            translate_batch(batch)
            retry = [s for s in batch if not translation_script_ok(s["en"], s["zh"], target_lang)]
            if retry:
                translate_batch(retry, retry=True)
            if on_progress is not None:
                on_progress(min(total, start_idx + len(batch)), total)
    finally:
        del model
        del tokenizer
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


translate_local_model = translate_local_qwen


def _openai_chat_request(api_base: str, api_key: str, api_model: str, messages: list[dict]) -> str:
    url = api_base.rstrip("/")
    if not url.endswith("/chat/completions"):
        url = f"{url}/chat/completions"

    body = json.dumps(
        {
            "model": api_model,
            "temperature": 0.2,
            "messages": messages,
        },
        ensure_ascii=False,
    ).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"翻译 API HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"翻译 API 连接失败: {exc.reason}") from exc

    parsed = json.loads(raw)
    choices = parsed.get("choices") or []
    if not choices:
        raise RuntimeError("翻译 API 返回空结果")
    return str(choices[0].get("message", {}).get("content", "")).strip()


def translate_openai_api(
    segs: list[dict], api_base: str, api_key: str, api_model: str, on_progress=None,
    source_lang="en", target_lang="zh",
) -> None:
    if not segs or source_lang == target_lang:
        return
    if not api_base.strip():
        raise ValueError("使用 OpenAI 兼容翻译时必须提供 API Base URL")
    if not api_key.strip():
        raise ValueError("使用 OpenAI 兼容翻译时必须提供 API Key")

    batch_size = 10
    total = len(segs)

    for start_idx in range(0, total, batch_size):
        batch = segs[start_idx : start_idx + batch_size]
        numbered_lines = "\n".join(f"[{i+1}] {s['en']}" for i, s in enumerate(batch))
        prompt = (
            f"请将以下 {len(batch)} 条{language_name(source_lang)}句子逐条翻译为{language_name(target_lang)}。\n"
            f"请严格返回 JSON 数组格式，长度必须为 {len(batch)}，每个元素为对应句子的译文字符串，不要包含 Markdown 代码块或其它说明。\n\n"
            f"{numbered_lines}"
        )
        content = _openai_chat_request(
            api_base,
            api_key,
            api_model,
            [
                {"role": "system", "content": translation_prompt(source_lang, target_lang)},
                {"role": "user", "content": prompt},
            ],
        )

        translated: list[str] | None = None
        stripped = content.strip()
        if stripped.startswith("```"):
            stripped = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", stripped, flags=re.S).strip()
        try:
            arr = json.loads(stripped)
            if isinstance(arr, list) and len(arr) == len(batch):
                translated = [clean_translation(str(x)) for x in arr]
        except Exception:
            translated = None

        if translated is None:
            # Parse line-by-line fallback if model returned numbered lines
            lines = [ln.strip() for ln in stripped.splitlines() if ln.strip()]
            cleaned_lines = [re.sub(r"^(?:\[\d+\]|\d+[.)、])\s*", "", ln) for ln in lines]
            if len(cleaned_lines) == len(batch):
                translated = [clean_translation(x) for x in cleaned_lines]

        if translated is None:
            # Reliable per-sentence fallback on mismatch
            translated = []
            for seg in batch:
                single = _openai_chat_request(
                    api_base,
                    api_key,
                    api_model,
                    [
                        {"role": "system", "content": translation_prompt(source_lang, target_lang)},
                        {"role": "user", "content": seg["en"]},
                    ],
                )
                translated.append(clean_translation(single))

        for seg, zh in zip(batch, translated):
            seg["zh"] = zh

        if on_progress is not None:
            on_progress(min(total, start_idx + len(batch)), total)


def fill_translations(args: argparse.Namespace) -> int:
    """Run in the existing serial worker; do not decode audio or replace user translations."""
    status_path = pathlib.Path(args.status_file) if args.status_file else None
    info = dict(kind="fill", source_lang=args.source_lang, target_lang=args.target_lang)

    def report(state, percent, message, error=None):
        write_status(status_path, job_id=args.job_id, set_id=args.set_id, title=args.title,
                     status=state, stage="translating" if state == "running" else state,
                     progress=percent, message=message, error=error, metadata=info)

    try:
        if not re.fullmatch(r"custom_[a-z0-9_-]{3,64}", args.set_id) or args.translate_mode != "local":
            raise ValueError("仅支持为导入曲目进行本地补译")
        data_path = DATA_DIR / (args.set_id + ".json")
        sub_path = SUBTITLES_DIR / (args.set_id + ".srt")
        original = data_path.read_bytes()
        data = json.loads(original.decode("utf-8-sig"))
        rows = data["segments"]
        src, tgt = data.get("source_lang"), data.get("target_lang")
        if data.get("set_id") != args.set_id or not src or tgt not in BY_CODE or src == tgt:
            raise ValueError("请检查曲目和语种")
        missing = [s for s in rows if s.get("en", "").strip() and not (s.get("zh") or "").strip()]
        if not missing:
            raise ValueError("没有需要补译的句子")
        report("running", 3, f"正在本地补译 {len(missing)} 句…")
        translate_once(rows, translate_local_model, use_context=True,
                       progress=lambda done, total: report("running", 5 + int(done * 90 / total),
                                                          f"正在本地补译（{done}/{total}）"),
                       model_dir=args.local_model_path, source_lang=src, target_lang=tgt)
        count = sum(bool((s.get("zh") or "").strip()) for s in missing)
        info.update(translated_count=count, missing_translations=len(missing)-count)
        if count:
            data["missing_translations"] = len(missing)-count
            if data_path.read_bytes() != original:
                raise ValueError("曲目内容有更新，请重新补译")
            previous = sub_path.read_bytes() if sub_path.exists() else None
            atomic_write_text(sub_path, export_srt.segments_to_srt(rows))
            try:
                if data_path.read_bytes() != original:
                    raise ValueError("曲目内容有更新，请重新补译")
                atomic_write_text(data_path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
            except Exception:
                if previous is None:
                    sub_path.unlink(missing_ok=True)
                else:
                    tmp = sub_path.with_suffix(".srt.rollback")
                    tmp.write_bytes(previous)
                    os.replace(tmp, sub_path)
                raise
        report("done", 100, f"已补译 {count} 句，仍缺 {len(missing)-count} 句")
        return 0
    except Exception as exc:
        report("error", 0, "补译失败", str(exc))
        return 1


def run_pipeline(args: argparse.Namespace) -> int:
    warnings.filterwarnings("ignore")

    audio_path = pathlib.Path(args.audio).resolve()
    status_path = pathlib.Path(args.status_file).resolve() if args.status_file else None
    data_path = DATA_DIR / f"{args.set_id}.json"

    transcript_path = pathlib.Path(args.transcript_file) if args.transcript_file else None
    mode = document_text.import_mode(transcript_path)
    metadata = dict(source_lang=args.source_lang, target_lang=args.target_lang, import_mode=mode,
                    detected_lang="" if args.source_lang == "auto" else args.source_lang,
                    has_transcript_file=bool(transcript_path), has_translation_file=bool(args.translation_file),
                    has_questions_file=bool(args.questions_file))

    def report(status: str, stage: str, progress: int, message: str, **extra) -> None:
        write_status(
            status_path,
            metadata=metadata,
            job_id=args.job_id,
            set_id=args.set_id,
            title=args.title,
            status=status,
            stage=stage,
            progress=progress,
            message=message,
            **extra,
        )

    try:
        if not audio_path.is_file():
            raise FileNotFoundError(f"找不到音频文件: {audio_path}")

        parsed_questions = question_parser.parse_questions_file(args.questions_file) if args.questions_file else {}
        report("running", "decoding", 8, "正在解码音频文件并读取时长...")
        audio, duration = ta.decode_audio_16k_mono(audio_path)
        if audio.size == 0 or duration <= 0.1:
            raise ValueError("音频文件为空或无法解码有效音轨")

        rows = None
        if transcript_path:
            rows = text_align.parse_file(transcript_path, args.source_lang, args.target_lang,
                                         bilingual=not args.translation_file)
        translations = (text_align.parse_file(args.translation_file, args.target_lang, bilingual=False)
                        if args.translation_file else None)

        def on_language(code):
            metadata["detected_lang"] = code
            report("running", "transcribing", 18, f"原文语言：{language_name(code)}", duration=duration)

        def on_asr_progress(done, total):
            report("running", "transcribing", 18 + int(38 * done / total),
                   f"正在识别语音与时间戳（{done}/{total} 片段）...", duration=duration)

        if mode == "subtitle" and args.source_lang == "auto":
            # A clear timed transcript needs neither the ASR network nor its framework.
            hint = text_align.timed_language(rows)
            if hint:
                metadata["detected_lang"] = hint
                metadata["language_source"] = "subtitle"
        if mode != "subtitle" or not metadata["detected_lang"]:
            report("running", "transcribing", 16, "正在检测语音并加载 Whisper 模型...")
            anchors = [] if mode == "aligned" else None
            # Decode drill repetitions separately after a full second of silence.
            # Whisper may otherwise collapse two readings into a single sentence.
            regions = ta.detect_vad_regions(audio, duration, merge_gap=1.0 if mode == "asr" else 1.6)
            raw = transcribe_slices(audio, duration, regions,
                                    on_asr_progress, args.source_lang, rows, anchors, on_language)
        lang = metadata["detected_lang"]
        report("running", "segmenting", 60, "正在对齐原文与语音边界...", duration=duration)
        if mode == "asr":
            if not raw:
                raise ValueError("未能从该音频中识别出有效语音内容")
            text_align.merge_asr_tail_echo(raw, duration)
            rows = merge_complete_sentences(tag_segments(raw), duration, lang)
            text_align.clamp(rows, duration)
        elif mode == "aligned":
            if not anchors:
                raise ValueError("未识别到可用于原文对齐的语音，请检查音频或指定原文语言")
            rows = tag_segments(text_align.align_script(rows, anchors, duration, stats=metadata))
        else:
            rows = tag_segments(text_align.clamp(rows, duration))

        skips = audio_boundaries.analyze(audio, duration, rows, subtitle=mode == "subtitle", retime=True)
        if translations:
            text_align.attach_translation(rows, translations, args.target_lang)
        questions = (question_parser.link_questions_to_segments(parsed_questions, rows, duration=duration)
                     if parsed_questions else {})
        for row in rows:
            row.pop("para", None)
            row.pop("line", None)
            row.setdefault("zh", "")
        supplied = translations is not None or (mode == "aligned" and any(r["zh"] for r in rows))
        pending = [] if supplied or lang == args.target_lang else [r for r in rows if not r["zh"]]
        pair = dict(source_lang=lang, target_lang=args.target_lang)

        def on_progress(done, total):
            report("running", "translating", 68 + int(25 * done / total),
                   f"正在翻译为{language_name(args.target_lang)}（{done}/{total} 句）...", duration=duration)

        if pending and args.translate_mode != "none":
            report("running", "translating", 66, f"正在翻译 {len(pending)} 句...", duration=duration)
            if args.translate_mode == "local":
                translate_once(rows, translate_local_model, use_context=True, progress=on_progress,
                               model_dir=args.local_model_path, **pair)
            elif args.translate_mode == "openai":
                translate_openai_api(pending, args.api_base or "https://api.openai.com/v1",
                                     os.environ.get("IMPORT_API_KEY", "").strip(),
                                     args.api_model or "gpt-4o-mini", on_progress=on_progress, **pair)
            # Do not discard the audio or silently label a source-language paraphrase as a translation.
            # Supplied translations are never rewritten, and paid API calls are not repeated here.
            missing = [s for s in pending if not translation_script_ok(s["en"], s["zh"], args.target_lang)]
            for s in missing:
                s["zh"] = ""
            metadata["missing_translations"] = len(missing)

        if lang != args.target_lang and (args.translate_mode != "none" or supplied):
            metadata["missing_translations"] = sum(not (r["zh"] or "").strip() for r in rows)
        report("running", "exporting", 96, "正在保存字幕和时间轴...", duration=duration)
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        SUBTITLES_DIR.mkdir(parents=True, exist_ok=True)

        payload = {
            "set_id": args.set_id,
            "is_custom": True,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "title": args.title,
            "source_filename": args.source_filename or audio_path.name,
            "audio_rel": args.audio_rel,
            "duration": duration,
            "translate_mode": args.translate_mode,
            **pair,
            "import_mode": mode,
            **{k: metadata[k] for k in ("alignment_match_ratio", "language_source", "missing_translations")
               if k in metadata},
            "pause_skips": skips,
            "segments": rows,
            "questions": questions,
        }
        atomic_write_text(SUBTITLES_DIR / f"{args.set_id}.srt", export_srt.segments_to_srt(rows))
        atomic_write_text(data_path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")

        report(
            "done",
            "done",
            100,
            f"生成完成：共 {len(rows)} 个完整句子",
            segment_count=len(rows),
            question_count=len(questions),
            duration=duration,
        )
        return 0
    except Exception as exc:
        traceback.print_exc(file=sys.stderr)
        write_status(
            status_path,
            metadata=metadata,
            job_id=args.job_id,
            set_id=args.set_id,
            title=args.title,
            status="error",
            stage="error",
            progress=0,
            message="生成失败",
            error=str(exc),
        )
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Import audio file and generate synchronized bilingual data")
    parser.add_argument("--audio", required=True, help="Path to uploaded audio file")
    parser.add_argument("--set-id", required=True, help="Target custom set_id")
    parser.add_argument("--title", required=True, help="Display title")
    parser.add_argument("--audio-rel", required=True, help="Relative audio path under /audio/, e.g. uploads/foo.mp3")
    parser.add_argument("--source-filename", default="", help="Original uploaded filename")
    parser.add_argument("--job-id", default="", help="Job identifier")
    parser.add_argument("--status-file", default="", help="Path to job status JSON")
    parser.add_argument(
        "--translate-mode",
        choices=("local", "none", "openai"),
        default="none",
        help="Translation mode (default: none)",
    )
    parser.add_argument("--local-model-path", default="", help="Local HuggingFace translation model directory")
    parser.add_argument("--api-base", default="", help="OpenAI-compatible API base URL")
    parser.add_argument("--api-model", default="", help="OpenAI-compatible model name")
    parser.add_argument("--source-lang", choices=SOURCES, default="auto")
    parser.add_argument("--target-lang", choices=tuple(BY_CODE), default="zh")
    parser.add_argument("--transcript-file", default="")
    parser.add_argument("--translation-file", default="")
    parser.add_argument("--questions-file", default="")
    parser.add_argument("--fill-missing", action="store_true", help="Fill only untranslated custom cues")
    args = parser.parse_args()
    return fill_translations(args) if args.fill_missing else run_pipeline(args)


if __name__ == "__main__":
    raise SystemExit(main())
