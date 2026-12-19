"""Parse user scripts and align them to timestamped ASR tokens without replacing their text."""
from __future__ import annotations

from bisect import bisect_left
from collections import Counter
from difflib import SequenceMatcher
from html import unescape
from pathlib import Path
import math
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


# Use stronger evidence than line_language: one mistaken vote here would skip
# audio language detection for the entire file. Do not inspect translations.
_TIMED_WORDS = {
    "en": "of will could can would be been their there here at about when where why which this should our lets",
    "fr": "le la vous au aux nous quand demain votre il elle cest ce ne bien être je sont avez pouvez",
    "de": "den dem des zu zur heute werden uns bitte haben einen im am können eine morgen wo ihr",
    "es": "lo del al donde dónde está esta mañana tengo tienes buenos días nosotros se hay un vamos también",
}


def timed_language(rows):
    """Return a strong text hint for a timed transcript, or '' to use Whisper."""
    # Bound the scan and sample throughout, not just a foreign-language intro.
    step = max(1, (len(rows) + 63) // 64)
    text = normalize(" ".join(row.get("en", "")[:320] for row in rows[::step]))
    letters = sum(c.isalpha() for c in text)
    if letters < 4:
        return ""
    han = len(re.findall(r"[\u3400-\u9fff]", text))
    kana = len(re.findall(r"[ぁ-ゖァ-ヺ]", text))
    hangul = len(re.findall(r"[가-힣]", text))
    if hangul >= 4 and hangul >= .8 * letters:
        return "ko"
    if han + kana >= .8 * letters:
        if kana >= 2:
            return "ja"
        # Kanji-only place names are ambiguous; look for Chinese function words.
        if not kana and re.search(r"[的了请請们們你吗嗎这這她他我谢謝不是和在]", text):
            return "zh"
        return ""
    ru = re.findall(r"[а-яё]+", text)
    if len(ru) >= 2 and sum(map(len, ru)) >= max(8, .85 * letters) and not re.search("[іїєґўђјљњћџ]", text):
        return "ru"
    if sum(len(w) for w in re.findall(r"[a-zà-ÿœ]+", text)) < .85 * letters:
        return ""
    words = set(TOKEN.findall(text))
    scores = Counter({lang: len(words & (_LATIN_MARKERS[lang] | set(markers.split())))
                      for lang, markers in _TIMED_WORDS.items()})
    (lang, best), (_, second) = scores.most_common(2)
    return lang if best >= 3 and best >= 2 * second + 1 else ""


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


def _majority_pair(splits):
    # Only a consistent majority can establish a layout for ambiguous cues.
    labels = Counter(split[1:] for split in splits if split is not None)
    if not labels:
        return None
    pair, count = labels.most_common(1)[0]
    return pair if 2 * count > len(splits) else None


def _pair_order(pair, source, target):
    if pair is None:
        return None
    first, second = pair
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


def bilingual_order(cue_lines_list, source, target):
    pair = _majority_pair([_split_cue_pair(lines) for lines in cue_lines_list])
    return _pair_order(pair, source, target)


def _timed_pair(lines, split, layout, source, target):
    if split is None and layout is not None and len(lines) == 2:
        split = (1, script(lines[0]), script(lines[1]))
    if split is None:
        return None
    k, a, b = split
    top, bottom = join_text(lines[:k], a), join_text(lines[k:], b)
    if family(a) != family(b) and source != "auto" and family(source) in (a, b):
        # A known source script identifies the original even when the selected
        # target differs from the translation already present in the file.
        order = int(b == family(source))
    elif layout is None:
        # A minority cue must identify both sides without imposing a layout on other cues.
        src, tgt = (family(source), family(target)) if "latin" in (a, b) else (source, target)
        if src == tgt or tgt not in (a, b) or src not in ("auto", a, b):
            return None
        # A place name like "Los Angeles" alone is not evidence of a Spanish translation.
        if family(a) == family(b) and any(timed_language([{"en": text}]) != lang
                                          for text, lang in ((top, a), (bottom, b))):
            return None
        order = int(a == tgt)
    else:
        # Use the file's actual scripts, not the selected translation language.
        if (a and family(a) == family(b) and family(layout[0]) != family(layout[1])
                and _timing_chars(top) != _timing_chars(bottom)):
            return None
        order = _pair_order(layout, source, target)
        if family(a) != family(b) and (b, a) == layout:
            order = 1 - order
    return (top, bottom) if order == 0 else (bottom, top)


def parse_file(path, source="auto", target="zh", *, bilingual=True):
    text = read_text(path).replace("\r\n", "\n").replace("\r", "\n").strip()
    rows = []
    if Path(path).suffix.lower() in TIMED_EXTS:
        blocks = sorted(cues(text), key=lambda row: row["start"])
        splits = [_split_cue_pair(r["lines"]) for r in blocks] if bilingual else []
        layout = _majority_pair(splits)
        if layout and source == "auto" and "latin" in layout and family(target) == "latin":
            # In a reversed layout, only infer a Latin target when the text
            # actually identifies that language (not e.g. English for French).
            latin = [{"en": " ".join(r["lines"][:sp[0]] if sp[1] == "latin" else r["lines"][sp[0]:])}
                     for r, sp in zip(blocks, splits) if sp and "latin" in sp[1:]]
            if timed_language(latin) == target:
                source = layout[1] if layout[0] == "latin" else layout[0]
        for i, row in enumerate(blocks):
            lines = row.pop("lines")
            pair = _timed_pair(lines, splits[i], layout, source, target) if bilingual else None
            if pair is not None:
                en, zh = pair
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


def merge_asr_tail_echo(rows, duration):
    """Fold a long, verbatim Whisper echo squeezed into the final fraction of a second."""
    if len(rows) < 2:
        return
    prev, tail = rows[-2:]
    span = tail["end"] - tail["start"]
    # At EOF the decoder can repeat the last phrase with only the leftover
    # milliseconds. Keep plausible repeats, short responses and actual pauses.
    if (abs(tail["end"] - duration) <= .05 and abs(tail["start"] - prev["end"]) <= .05
            and 0 < span <= .75 and 4 * span < prev["end"] - prev["start"]
            and tail["en"].casefold() == prev["en"].casefold()
            and len(_timing_chars(tail["en"])) >= max(16, 40 * span)):
        prev["end"] = tail["end"]
        rows.pop()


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


def _timing_chars(text):
    # Whitespace and punctuation can be decoded differently when BPE pieces
    # are joined. Decompose accents so a combining mark can straddle a split.
    return "".join(c for c in unicodedata.normalize("NFKD", normalize(text))
                   if c.isalnum() or unicodedata.combining(c))


def token_anchors(text, start, end, pieces=None):
    """Use fine token times when the decoded *words* agree, even if spacing differs."""
    text = normalize(text)
    if end <= start or not text:
        return []
    words = list(TOKEN.finditer(text))
    points = [(0, start)]
    spans = [(m.start(), m.end()) for m in words]
    if pieces:
        chars = []
        count = 0
        for piece, time in pieces:
            normalized = _timing_chars(piece)
            if not normalized:
                continue
            chars.append(normalized)
            count += len(normalized)
            if math.isfinite(time):
                points.append((count, max(points[-1][1], min(end, time))))
        if (len(points) > 1 and points[-1][0] == count and points[-1][1] > start
                and points[1][1] < end and "".join(chars) == _timing_chars(text)):
            spans = []
            pos = 0
            for word in words:
                stop = pos + len(_timing_chars(word.group()))
                spans.append((pos, stop))
                pos = stop
        else:
            points = [(0, start)]
    if len(points) == 1:
        points.append((len(text), end))
    offsets = [x for x, _ in points]

    def at(i):
        j = max(1, bisect_left(offsets, i))
        a, t = points[j-1]
        b, u = points[j]
        return t + (i-a) / (b-a) * (u-t)

    return [(m.group(), at(a), at(b)) for m, (a, b) in zip(words, spans)]


def _local_matches(ref, heard):
    """Minimum-edit path inside a bounded window, preferring substitutions to drift."""
    # A greedy longest common substring can jump to a different repetition
    # of the same sentence. Store only traceback bytes and two cost rows.
    previous = list(range(len(heard) + 1))
    trace = []
    for i, word in enumerate(ref, 1):
        row = [i]
        directions = bytearray(len(heard))
        for j, other in enumerate(heard):
            cost = previous[j] + (word != other)
            if previous[j+1] + 1 < cost:
                cost = previous[j+1] + 1
                directions[j] = 1
            if row[j] + 1 < cost:
                cost = row[j] + 1
                directions[j] = 2
            row.append(cost)
        trace.append(directions)
        previous = row
    i, j = len(ref), len(heard)
    path = []
    while i and j:
        step = trace[i-1][j-1]
        if not step and ref[i-1] == heard[j-1]:
            path.append((i-1, j-1))
        i -= step != 2
        j -= step != 1
    return reversed(path)


def _match_blocks(ref, heard, left=0, right=0):
    """Split long recordings near shared five-token phrases, then match locally.

    Only inspect a bounded number of possible pivots in the middle third
    of the script. Count their hits in a single pass over the audio tokens.
    This keeps recursion balanced, even with a highly repetitive script.
    """
    n, m = len(ref), len(heard)
    if not n or not m:
        return
    if ref == heard:
        yield left, right, n
        return
    if max(n, m) <= 192:
        for i, j in _local_matches(ref, heard):
            yield left + i, right + j, 1
        return
    if min(n, m) < 12:
        for i, j, count in SequenceMatcher(None, ref, heard, autojunk=False).get_matching_blocks():
            if count:
                yield left + i, right + j, count
        return

    center = (n - 5) // 2
    radius = min(48, (n - 5) // 6)
    candidates = {}
    for i in range(center - radius, center + radius + 1):
        gram = tuple(ref[i:i+5])
        if gram not in candidates or abs(i - center) < abs(candidates[gram] - center):
            candidates[gram] = i
    hits = Counter()
    nearest = {}
    for j in range(m - 4):
        gram = tuple(heard[j:j+5])
        if gram in candidates:
            i = candidates[gram]
            hits[gram] += 1
            distance = abs(i * m - j * n)
            if gram not in nearest or distance < nearest[gram][0]:
                nearest[gram] = distance, j
    if hits:
        # Prefer a unique match. For repeated phrases choose the nearest
        # projected position, not a distant variant with one fewer hit.
        pivot = min(hits, key=lambda g: (hits[g] != 1, nearest[g][0]))
        i, j, size = candidates[pivot], nearest[pivot][1], 5
    else:
        # No safe pivot: split proportionally without fabricating a match.
        i, j, size = n // 2, m // 2, 0
    yield from _match_blocks(ref[:i], heard[:j], left, right)
    if size:
        yield left + i, right + j, size
    yield from _match_blocks(ref[i+size:], heard[j+size:], left+i+size, right+j+size)


def align_script(rows, anchors, duration, stats=None):
    """Match in sequence. Interpolate unmatched spans between fixed token endpoints."""
    if stats is not None:
        stats["alignment_match_ratio"] = 0.0
    if not rows:
        return rows
    ref, offsets = [], []
    for row in rows:
        offsets.append(len(ref))
        ref.extend(TOKEN.findall(normalize(row["en"])) or [""])
    offsets.append(len(ref))
    # Overlapping ASR slices may report the same end times twice. Retain
    # later repetitions of the same word, but never let time go backwards.
    clean = []
    last = 0.
    for word, a, b in anchors:
        if not (math.isfinite(a) and math.isfinite(b)) or a >= duration or b <= max(a, last):
            continue
        clean.append((word, max(last, a), min(duration, b)))
        last = min(duration, b)
    heard = [a[0] for a in clean]
    # Two points per token allow an actual acoustic gap between consecutive matches.
    weights = [0]
    for word in ref:
        weights.extend([weights[-1] + max(1, len(word)), weights[-1] + max(1, len(word))])
    times = [None] * (2 * len(ref))
    matched = 0
    for i, j, n in _match_blocks(ref, heard):
        matched += n
        for k in range(n):
            _, a, b = clean[j+k]
            t = 2 * (i+k)
            times[t] = a
            times[t+1] = b
    if stats is not None:
        stats["alignment_match_ratio"] = matched / len(ref)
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
        total = sum(max(1, len(r["en"])) for r in rows[lo:hi])
        cursor = start
        for row in rows[lo:hi]:
            row["start"] = cursor
            cursor += (end-start) * max(1, len(row["en"])) / total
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
