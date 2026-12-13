"""Parse user scripts and align them to timestamped ASR tokens without replacing their text."""
from __future__ import annotations

from bisect import bisect_left
from collections import Counter
from difflib import SequenceMatcher
from html import unescape
from pathlib import Path
import re
import unicodedata

if __package__:
    from .document_text import DOCUMENT_EXTS, MAX_TEXT_BYTES, TEXT_EXTS, TIMED_EXTS, extract_document
    from .languages import join_text, sentences
else:
    from document_text import DOCUMENT_EXTS, MAX_TEXT_BYTES, TEXT_EXTS, TIMED_EXTS, extract_document
    from languages import join_text, sentences

STAMP = r"(?:\d+:)?\d{1,2}:\d{2}[.,]\d{1,3}"
TIMELINE = re.compile(rf"^\s*({STAMP})\s*-->\s*({STAMP})(?:\s.*)?$")
TOKEN = re.compile(r"[\u3400-\u9fffぁ-ヿ가-힣]|[^\W_\u3400-\u9fffぁ-ヿ가-힣]+", re.UNICODE)


def read_text(path):
    path = Path(path)
    if path.suffix.lower() not in TEXT_EXTS or path.stat().st_size > MAX_TEXT_BYTES:
        raise ValueError("仅支持不超过 20 MB 的 Word（DOCX、DOC）、PDF、TXT、SRT、VTT 文件")
    raw = path.read_bytes()
    if path.suffix.lower() in DOCUMENT_EXTS:
        return extract_document(raw, path.suffix)
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        encoding = "utf-16"
    elif b"\0" in raw[:256]:
        encoding = "utf-16-le" if raw[1:256:2].count(0) > raw[:256:2].count(0) else "utf-16-be"
    else:
        try:
            return raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            encoding = "gb18030"
    return raw.decode(encoding)


def script(text):
    if re.search(r"[ぁ-ヿ]", text):
        return "ja"
    if re.search("[가-힣]", text):
        return "ko"
    if re.search(r"[\u3400-\u9fff]", text):
        return "zh"
    if re.search(r"[А-Яа-яЁё]", text):
        return "ru"
    if re.search(r"[a-zA-ZÀ-ÿ]", text):
        return "latin"
    return ""


def family(code):
    return "latin" if code in {"en", "fr", "es", "de"} else code


def text_hint(rows):
    labels = Counter(script(r["en"]) for r in rows[:50])
    labels.pop("", None)
    if labels["ja"] and labels["ja"] + labels["zh"] > len(rows[:50]) / 2:
        return "ja"
    return labels.most_common(1)[0][0] if labels else ""


def timestamp(value):
    total = 0
    for part in value.replace(",", ".").split(":"):
        total = total * 60 + float(part)
    return round(total, 3)


def cues(text):
    text = re.sub(r"^\ufeff?WEBVTT[^\n]*\n", "", text)
    for block in re.split(r"\n[ \t]*\n+", text.strip()):
        lines = block.strip().splitlines()
        if not lines or re.match(r"^(?:WEBVTT|NOTE|STYLE|REGION)(?:\s|$)", lines[0]):
            continue
        for i, line in enumerate(lines[:2]):
            match = TIMELINE.match(line)
            if match:
                a, b = map(timestamp, match.groups())
                body = [unescape(re.sub(r"<[^>]*>", "", x)).strip() for x in lines[i+1:]]
                body = [x for x in body if x]
                if body and a < b:
                    yield {"start": a, "end": b, "lines": body}
                break


# Use Latin-language hints only for clear bilingual pairs, not for ASR selection.
_LATIN_MARKERS = {
    "en": set("hello thanks thank goodbye the is are was were this that what you your and with for have has from they we not please good how".split()),
    "fr": set("bonjour merci salut bonsoir est sont je tu vous nous une des les avec pour dans sur comment ça très mais pas qui que".split()),
    "de": set("hallo danke guten ich du wir sie wie ist sind das der die ein eine und nicht mit für auf bitte morgen auch".split()),
    "es": set("hola gracias adiós cómo estás buenos días el la los las es son por una para muy qué con pero no que".split()),
}
_LATIN_DIACRITICS = {
    "fr": re.compile(r"[çœæàèùâêîôûëïü]", re.I),
    "de": re.compile(r"[äöüß]", re.I),
    "es": re.compile(r"[ñ¿¡]", re.I),
}


def line_language(text):
    label = script(text)
    if label != "latin":
        return label
    words = set(TOKEN.findall(text.casefold()))
    scores = {}
    for code, markers in _LATIN_MARKERS.items():
        score = len(words & markers)
        pat = _LATIN_DIACRITICS.get(code)
        if pat and pat.search(text):
            score += 2
        scores[code] = score
    ranked = sorted(((s, c) for c, s in scores.items()), reverse=True)
    (best, lang), (second, _) = ranked[:2]
    return lang if best > second else "latin"


def _split_cue_pair(lines):
    """Split a >=2-line cue into (top_text, bottom_text, lang_a, lang_b) if cleanly bilingual."""
    if len(lines) < 2:
        return None
    line_scripts = [script(x) for x in lines]
    # Try splitting at every boundary k in 1..len-1 where top lines share one script/lang and bottom share another
    best = None
    for k in range(1, len(lines)):
        top_scripts = {s for s in line_scripts[:k] if s}
        bot_scripts = {s for s in line_scripts[k:] if s}
        if len(top_scripts) != 1 or len(bot_scripts) != 1:
            continue
        a, b = next(iter(top_scripts)), next(iter(bot_scripts))
        if a == b == "latin":
            a = line_language(" ".join(lines[:k]))
            b = line_language(" ".join(lines[k:]))
            if "latin" in (a, b) or a == b:
                continue
        elif a == b:
            continue
        best = (k, a, b)
        break
    return best


def bilingual_order(cue_lines_list, source, target):
    # Only split when the majority shows a *consistent* pair of languages/scripts.
    labels = Counter()
    for lines in cue_lines_list:
        sp = _split_cue_pair(lines)
        if sp is not None:
            _, a, b = sp
            labels[a, b] += 1
    if not labels:
        return None
    (first, second), count = labels.most_common(1)[0]
    if 2 * count <= len(cue_lines_list):
        return None
    if source != "auto":
        if source in (first, second):
            return int(second == source)
        src_fam = family(source)
        if src_fam in (first, second) and first != second and family(first) != family(second):
            return int(second == src_fam)
    if target in (first, second):
        return int(first == target)
    # Never invert order based on target's script family when target is a third language (e.g. EN+ZH with target=FR)
    if target not in {"en", "fr", "de", "es"} and family(target) in (first, second):
        return int(first == family(target))
    return 0


def parse_file(path, source="auto", target="zh", *, bilingual=True):
    text = read_text(path).replace("\r\n", "\n").replace("\r", "\n").strip()
    rows = []
    if Path(path).suffix.lower() in TIMED_EXTS:
        blocks = sorted(cues(text), key=lambda row: row["start"])
        order = bilingual_order([r["lines"] for r in blocks], source, target) if bilingual else None
        for i, row in enumerate(blocks):
            lines = row.pop("lines")
            sp = _split_cue_pair(lines) if order is not None else None
            # Follow the file's established two-line convention for ambiguous
            # cues (names, identical announcements or two Latin languages).
            # Never infer bilingual layout from two lines alone.
            if order is not None and sp is None and len(lines) == 2:
                sp = (1, script(lines[0]), script(lines[1]))
            if order is not None and sp is not None:
                k, la, lb = sp
                top_txt = join_text(lines[:k], la)
                bot_txt = join_text(lines[k:], lb)
                en, zh = (top_txt, bot_txt) if order == 0 else (bot_txt, top_txt)
            else:
                lang = script("".join(lines)) if source == "auto" else source
                en, zh = join_text(lines, lang), ""
            rows.append(dict(row, en=en, zh=zh, para=i))
    else:
        paragraphs = re.split(r"\n[ \t]*\n+", text)
        lines = [(i, line.strip()) for i, p in enumerate(paragraphs)
                 for line in p.splitlines() if line.strip()]
        order = None
        if bilingual and len(lines) % 2 == 0:
            order = bilingual_order([[a[1], b[1]] for a, b in zip(lines[::2], lines[1::2])], source, target)
        if order is not None:
            for i in range(0, len(lines), 2):
                en, zh = lines[i+order][1], lines[i+1-order][1]
                group = [dict(en=x, zh="", para=i//2) for x in sentences(en)]
                distribute(group, sentences(zh), target)
                rows.extend(group)
        else:
            for number, (para, line) in enumerate(lines):
                rows.extend(dict(en=x, zh="", para=para, line=number) for x in sentences(line))
    if not rows:
        raise ValueError("未找到有效的正文或字幕时间轴")
    return rows


def clamp(rows, duration):
    """Reserve at least one millisecond per cue; preserve subsecond timestamp precision."""
    limit = int(duration * 1000 + 1e-6)
    if limit < len(rows):
        raise ValueError("音频太短，无法容纳所有字幕")
    prev = 0
    for i, row in enumerate(rows):
        last = limit - (len(rows) - i - 1)
        start = max(prev, min(last - 1, round(row["start"] * 1000)))
        end = min(last, round(row["end"] * 1000))
        if i + 1 < len(rows):
            end = min(end, round(rows[i+1]["start"] * 1000))
        prev = max(start + 1, end)
        row.update(start=start/1000, end=prev/1000, id=i+1)
    return rows


def normalize(text):
    text = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    return text.replace("'", "")


def token_anchors(text, start, end, pieces=None):
    """Convert optional (decoded text, token end time) pairs into word/character spans."""
    text = normalize(text)
    if end <= start or not text:
        return []
    points = [(0, start)]
    if pieces:
        joined = ""
        for piece, time in pieces:
            joined += normalize(piece)
            if len(joined) > points[-1][0]:
                points.append((len(joined), max(points[-1][1], min(end, time))))
        if joined != text or points[-1][1] <= start or points[1][1] >= end:
            points = [(0, start)]
    if points[-1][0] < len(text):
        points.append((len(text), end))
    offsets = [x for x, _ in points]

    def at(i):
        j = max(1, bisect_left(offsets, i))
        a, t = points[j-1]
        b, u = points[j]
        return t + (i-a) / (b-a) * (u-t)

    return [(m.group(), at(m.start()), at(m.end())) for m in TOKEN.finditer(text)]


def align_script(rows, anchors, duration):
    """Match in sequence. Interpolate unmatched spans between fixed token endpoints."""
    ref, offsets = [], []
    for row in rows:
        offsets.append(len(ref))
        ref.extend(TOKEN.findall(normalize(row["en"])) or [""])
    offsets.append(len(ref))
    heard = [a[0] for a in anchors]
    matches = SequenceMatcher(None, ref, heard, autojunk=len(heard) > 2000)
    # Two points per token allow an actual acoustic gap between consecutive matches.
    weights = [0]
    for word in ref:
        weights.extend([weights[-1] + max(1, len(word)), weights[-1] + max(1, len(word))])
    times = [None] * (2 * len(ref))
    last = 0.
    for i, j, n in matches.get_matching_blocks():
        for k in range(n):
            _, a, b = anchors[j+k]
            if b <= last or a >= duration:
                continue
            t = 2 * (i+k)
            times[t] = max(last, a)
            times[t+1] = last = min(duration, b)
    if times[0] is None:
        times[0] = 0.
    if times[-1] is None:
        times[-1] = duration
    prev = 0
    for i in range(1, len(times)):
        if times[i] is None:
            continue
        width = max(1, weights[i]-weights[prev])
        for k in range(prev+1, i):
            times[k] = times[prev] + (times[i]-times[prev]) * (weights[k]-weights[prev]) / width
        prev = i
    for row, a, b in zip(rows, offsets, offsets[1:]):
        row.update(start=times[2*a], end=times[2*b-1])
    # A missing sentence between contiguous ASR tokens has no available
    # interval. Borrow time proportionally from the adjacent matched sentences.
    i = 0
    while i < len(rows):
        if rows[i]["end"] - rows[i]["start"] >= .04:
            i += 1
            continue
        lo = max(0, i-1)
        while i < len(rows) and rows[i]["end"] - rows[i]["start"] < .04:
            i += 1
        hi = min(len(rows), i+1)
        start, end = rows[lo]["start"], rows[hi-1]["end"]
        total = sum(len(r["en"]) for r in rows[lo:hi])
        cursor = start
        for row in rows[lo:hi]:
            row["start"] = cursor
            cursor += (end-start) * len(row["en"]) / total
            row["end"] = cursor
    return clamp(rows, duration)


def distribute(rows, translations, lang):
    # Assign each complete sentence exactly once; no dropped or duplicated text.
    for i, row in enumerate(rows):
        a = (i * len(translations) + len(rows)//2) // len(rows)
        b = ((i+1) * len(translations) + len(rows)//2) // len(rows)
        row["zh"] = join_text(translations[a:b], lang)


def attach_translation(rows, translations, lang):
    if "start" in translations[0]:
        ends = [r["end"] for r in rows]
        last = 0
        for cue in translations:
            a, b = cue["start"], cue["end"]
            def score(i):
                x, y = rows[i]["start"], rows[i]["end"]
                overlap = max(0, min(b, y) - max(a, x))
                return overlap / (b-a+y-x-overlap), -abs(a+b-x-y)
            lo = max(last, bisect_left(ends, a)-1)
            hi = min(len(rows), bisect_left(ends, b)+2)
            last = max(range(lo, max(lo+1, hi)), key=score)
            row = rows[last]
            row["zh"] = join_text([row.get("zh", ""), cue["en"]], lang)
        return

    def groups(items, key):
        result = {}
        for item in items:
            result.setdefault(item.get(key, 0), []).append(item)
        return list(result.values())

    if len(rows) != len(translations):
        lines = groups(translations, "line")
        if len(lines) == len(rows):
            for row, line in zip(rows, lines):
                row["zh"] = join_text([part["en"] for part in line], lang)
            return
    left, right = groups(rows, "para"), groups(translations, "para")
    if len(rows) == len(translations) or len(left) != len(right):
        left, right = [rows], [translations]
    for group, translated in zip(left, right):
        distribute(group, [x["en"] for x in translated], lang)
