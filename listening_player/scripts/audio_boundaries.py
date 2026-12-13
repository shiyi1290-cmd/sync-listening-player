"""Estimate speech intervals on the decoded waveform. Never retime official cues."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re

import av
import numpy as np

PLAYER = Path(__file__).resolve().parents[1]
SR = 16000
HOP = SR // 100


def decode_audio_16k_mono(path: Path, max_seconds: float | None = None):
    """Decode mp3/m4a to 16kHz mono float32 numpy array using PyAV."""
    resampler = av.AudioResampler(format="flt", layout="mono", rate=SR)
    chunks = []
    total_samples = 0
    max_samples = int(max_seconds * SR) if max_seconds is not None else None
    exact_duration = None

    with av.open(str(path)) as container:
        stream = next(s for s in container.streams if s.type == "audio")
        if container.duration is not None:
            exact_duration = float(container.duration) / av.time_base
        elif stream.duration is not None and stream.time_base is not None:
            exact_duration = float(stream.duration * stream.time_base)

        for frame in container.decode(stream):
            for out_f in resampler.resample(frame):
                arr = out_f.to_ndarray().reshape(-1).astype(np.float32, copy=False)
                if arr.size:
                    chunks.append(arr)
                    total_samples += arr.size
            if max_samples is not None and total_samples >= max_samples:
                break

        for out_f in resampler.resample(None):
            arr = out_f.to_ndarray().reshape(-1).astype(np.float32, copy=False)
            if arr.size:
                chunks.append(arr)
                total_samples += arr.size

    audio = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)
    if max_samples is not None and audio.size > max_samples:
        audio = audio[:max_samples]
    decoded_duration = audio.size / SR
    duration = exact_duration if (max_seconds is None and exact_duration) else decoded_duration
    return audio, round(float(duration), 3)


class Waveform:
    def __init__(self, audio):
        # Work in small batches to avoid a second track-sized array.
        n = len(audio) // HOP
        frames = audio[:n * HOP].reshape(n, HOP)
        rms, zcr = np.empty(n), np.empty(n)
        for i in range(0, n, 4096):
            x = frames[i:i + 4096]
            rms[i:i + len(x)] = np.sqrt(np.mean(x * x, axis=1))
            signs = x < 0
            zcr[i:i + len(x)] = np.mean(signs[:, 1:] != signs[:, :-1], axis=1)
        if n < 5:
            raise ValueError("音频太短，无法分析语音边界")
        floor, voice = np.percentile(rms, [10, 90])
        threshold = max(1e-6, voice * .035, min(floor * 5.2, voice * .35))
        # Retain weak unvoiced consonants and abrupt attacks. Suppress isolated clicks.
        rising = rms > 2.4 * np.r_[rms[0], rms[:-1]]
        weak = (rms > max(.40 * threshold, min(3.8 * floor, threshold))) & ((zcr > .12) | rising)
        active = np.convolve(((rms >= threshold) | weak).astype(int), [1, 1, 1], "same") >= 2
        # Follow quieter tails/attacks connected to a strong frame (up to 60 ms).
        shoulder = rms >= max(.38 * threshold, min(3.4 * floor, threshold))
        for _ in range(6):
            active |= shoulder & (np.r_[False, active[:-1]] | np.r_[active[1:], False])
        edges = np.flatnonzero(np.diff(np.r_[False, ~active, False].astype(int)))
        self.gaps = edges.reshape(-1, 2)
        self.gaps = self.gaps[np.diff(self.gaps, axis=1).ravel() >= 6]
        self.rms = rms
        self.smooth = np.convolve(rms, np.ones(5) / 5, mode="same")
        self.threshold = threshold

    def valley(self, t):
        i = round(t * 100)
        lo, hi = max(0, i - 14), min(len(self.rms), i + 15)
        if lo >= hi:
            return t
        local = self.smooth[lo:hi]
        cost = local + abs(np.arange(lo, hi) - i) * (np.median(local) + self.threshold) / 20
        return (lo + int(cost.argmin())) / 100

    def gap_at(self, end, start, lo, hi):
        """Choose both sides of one pause jointly, even for touching Whisper cues."""
        # A timestamp inside a pause is stronger evidence than a nearby word break.
        a, b = end * 100, start * 100
        mid = (a + b) / 2
        left = self.gaps[:, 1].searchsorted(mid - 115)
        right = self.gaps[:, 0].searchsorted(mid + 115, side="right")
        best, score = None, float("inf")
        for x, y in self.gaps[left:right]:
            if x < lo * 100 or y > hi * 100 or abs(y - b) > 130 or abs(x - a) > 130:
                continue
            dist = max(0, x - mid, mid - y)
            if dist > 20 and y - x < 20:
                continue
            cost = dist + .20 * (abs(x - a) + abs(y - b)) - .60 * min(y - x, 75)
            if cost < score:
                best, score = (x / 100, y / 100), cost
        return best

    def edge(self, t, onset):
        # Independent edge for track endpoints or an untranscribed interval.
        positions = self.gaps[:, int(onset)]
        i = positions.searchsorted(t * 100)
        candidates = []
        for j in range(max(0, i - 5), min(i + 6, len(positions))):
            x, y = self.gaps[j]
            delta = abs(positions[j] - t * 100)
            if delta <= 120 and (delta < 20 or y - x >= 20):
                candidates.append((delta - .55 * min(150, y - x), positions[j]))
        return min(candidates)[1] / 100 if candidates else self.valley(t)

    def quiet(self, end, start):
        # Ignore only the two transition frames. Check the whole interior, not
        # just its mean: a missing spoken word must veto even a 13-second skip.
        a, b = round(end * 100) + 2, round(start * 100) - 2
        if b > len(self.rms) or a >= b:
            return False
        before = self.rms[max(0, a-42):a]
        after = self.rms[b:b+42]
        if not np.any(before >= self.threshold) or not np.any(after >= self.threshold):
            return False
        x = self.rms[a:b]
        return bool(np.percentile(x, 90) < self.threshold and
                    x.max() < 2 * self.threshold and
                    self.smooth[a:b].max() < self.threshold)


def analyze(audio, duration, segments, *, subtitle=False, retime=False):
    if not segments:
        return []
    wave = Waveform(audio)
    starts = [float(s["start"]) for s in segments]
    ends = [float(s["end"]) for s in segments]
    starts[0] = wave.edge(starts[0], True)
    ends[-1] = wave.edge(ends[-1], False)
    for i in range(1, len(segments)):
        a, b = ends[i - 1], starts[i]
        min_length = min(.22, .5 * (a - segments[i-1]["start"]))
        lo = starts[i-1] + min_length
        hi = segments[i]["end"] - .12
        pair = wave.gap_at(a, b, lo, hi)
        if pair:
            ends[i - 1], starts[i] = pair
        elif b - a > .35:
            ends[i - 1], starts[i] = wave.edge(a, False), wave.edge(b, True)
        else:
            ends[i - 1] = starts[i] = max(lo, wave.valley((a + b) / 2))

    # Work in integer milliseconds so rounding cannot create overlaps.
    prev = 0
    limit = int(duration * 1000 + 1e-6)
    if limit < len(segments):
        raise ValueError("句子数超过音频时间轴可容纳的毫秒数")
    for i, s in enumerate(segments):
        a, b = starts[i], ends[i]
        if subtitle:
            if abs(a - s["start"]) > .12:
                a = s["start"]
            if abs(b - s["end"]) > .12:
                b = s["end"]
        if a >= b or b <= s["start"] or a >= s["end"]:
            a, b = s["start"], s["end"]
        last = limit - (len(segments) - i - 1)
        onset = max(prev, min(last - 1, round(a * 1000)))
        prev = max(onset + 1, min(last, round(b * 1000)))
        s["speech_start"], s["speech_end"] = onset / 1000, prev / 1000
        if retime:
            s["start"], s["end"] = s["speech_start"], s["speech_end"]

    skips = []
    for cur, nxt in zip(segments, segments[1:]):
        end, start = cur["speech_end"], nxt["speech_start"]
        question = cur.get("kind") == "question"
        gap = round(start - end, 3)
        if gap < (2.6 if question else 3.8) or not wave.quiet(end, start):
            continue
        trigger = round(end + .22, 3)
        jump = round(max(trigger + .05, start - .35), 3)
        if jump - trigger >= 1.2:
            skips.append(dict(from_id=cur["id"], to_id=nxt["id"], trigger_at=trigger,
                              jump_to=jump, speech_end=end, next_speech_start=start,
                              gap=round(gap, 2), reason="question_pause" if question else "long_pause"))
    return skips


def update(path):
    original = path.read_bytes()
    data = json.loads(original)
    rel = Path(data["audio_rel"])
    root = PLAYER if rel.parts[0] == "uploads" else PLAYER.parent / "真题与听力"
    audio_path = (root / rel).resolve()
    if not audio_path.is_relative_to(root.resolve()):
        raise ValueError("无效的音频路径")
    audio, _ = decode_audio_16k_mono(audio_path)
    data["pause_skips"] = analyze(audio, data["duration"], data["segments"],
                                  subtitle=data.get("import_mode") == "subtitle")
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n")
        if path.read_bytes() != original:
            raise RuntimeError("分析期间数据已更改，请重试")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    print(path.stem, len(data["segments"]), "segments,", len(data["pause_skips"]), "skips", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all-official", action="store_true")
    group.add_argument("--set-id")
    args = parser.parse_args()
    folder = PLAYER / "data"
    if args.all_official:
        for path in sorted(folder.glob("????-??_set[12].json")):
            update(path)
    elif re.fullmatch(r"\d{4}-\d{2}_set[12]|custom_[a-z0-9_-]{3,64}", args.set_id):
        update(folder / (args.set_id + ".json"))
    else:
        parser.error("无效的 set_id")
