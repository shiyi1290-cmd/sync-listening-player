"""Parse optional exam sheets and attach them to timed transcripts."""
from __future__ import annotations

import copy
import json
import math
import pathlib
import re

if __package__:
    from .document_text import DOCUMENT_EXTS, extract_document
else:
    from document_text import DOCUMENT_EXTS, extract_document

ALLOWED_QUESTION_EXTS = {".txt", ".md", ".json"} | DOCUMENT_EXTS
_INVALID = "未识别到有效的选择题（每题需包含题号及至少 A/B 两个选项），请对照格式示例检查内容"
_LETTERS = "ABCDEFGH"
_WIDTH = str.maketrans("ＡＢＣＤＥＦＧＨ", _LETTERS)
_TAGS = {
    "answer": "正确答案|参考答案|答案|Answer|Ans",
    "stem": "题干|Question Stem",
    "translation": "题干翻译|中文翻译|翻译|Translation",
    "answer_detail": "答案详解",
    "analysis": "解析|详解|说明|Explanation|Analysis",
    "location": "原文定位|定位句|定位|Evidence|Location",
    "signal": "信号词|信号|Signal",
    "paraphrase": "同义替换|替换|Paraphrase",
    "distractors": "排除|干扰项|Distractors",
}
_FIELD = {label.lower(): key for key, labels in _TAGS.items() for label in labels.split("|")}
_LABELS = "|".join(sorted(_FIELD, key=len, reverse=True))
_TAG = re.compile(rf"【\s*({_LABELS})\s*[:：]?\s*】\s*[:：]?|(?<![a-z])({_LABELS})\s*[:：]", re.I)
_SECTION = re.compile(r"(?:Section\s+[A-C]\b|Part\s+(?:\d+|I{1,3})\b|第[一二三四五六七八九十\d]+部分)", re.I)
_GROUP = re.compile(r"(?:Questions\s+\d+\s+(?:to|through)\s+\d+\s+are\s+based\b"
                    r"|(?:Conversation|Passage|News Report|Recording)\s+(?:\d+|One|Two|Three|Four|Five)\b"
                    r"|(?:长对话|短文|讲座)\s*[一二三四五六七八九十\d]+)", re.I)
_NUMBER = re.compile(r"^(?:(?:Question|Q|[问問])\s*(\d+)|第\s*(\d+)\s*题|"
                     r"[(（\[]\s*(\d+)\s*[)）\]]|(\d+)\s*[.．、)）:：])\s*[.．、:：]?\s*", re.I)
_OPTION = re.compile(r"(?<!\S)(?:[(（\[]([A-H])[)）\]]|([A-H])[.．)）、:：])\s*")
_ANSWER = re.compile(r"^[(（\[【]?\s*([A-Z])(?![a-z])\s*[)）\]】]?", re.I)
_KEY_HEADER = re.compile(r"^(?:参考答案与解析|答案与解析|参考答案|答案|Answer Key|Answers|Keys|解析|Explanations?)"
                         r"(?:\s*[:：]\s*|\s+|$)", re.I)
_RANGE = re.compile(r"(?<!\d)(\d+)\s*[-~～–—]\s*(\d+)\s*[:：]?\s*([A-Z](?:[\s,，]*[A-Z])*)", re.I)
_PAIR = re.compile(r"(?:\bQ?\s*(\d+)\s*[.、:：)）]|[(（](\d+)[)）])\s*([A-Z])(?=$|[\s,，;；])", re.I)
_KEY_TABLE = re.compile(
    r"^[ \t]*(?:题号[：:]?\s*)?(\d{1,4}(?:\s+\d{1,4}){1,99})[ \t]*[\r\n]+"
    r"(?:答案[：:]?\s*)?([A-H](?:\s+[A-H]){1,99})[ \t\r]*$", re.I | re.M)
_CLOCK = re.compile(r"(?<!\d)(?:\d{1,4}:)?\d{1,4}:[0-5]\d(?:\.\d+)?(?!\d)")


def _clean(value) -> str:
    return value.replace("**", "").replace("__", "").strip() if isinstance(value, str) else ""


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "utf-16", "gb18030"):
        # BOM-less UTF-16 can silently reinterpret an even-length GB18030 file.
        if encoding == "utf-16" and not (data.startswith((b"\xff\xfe", b"\xfe\xff")) or b"\0" in data):
            continue
        try:
            text = data.decode(encoding)
        except UnicodeError:
            continue
        if "\0" not in text:
            return text
    raise ValueError("题目文件编码无法识别，请另存为 UTF-8 后重试")


def _seconds(value):
    if type(value) in (int, float) and value >= 0:
        try:
            return float(value) if math.isfinite(value) else None
        except OverflowError:
            return None
    if isinstance(value, str) and _CLOCK.fullmatch(value.strip()):
        total = 0.0
        for part in value.strip().split(":"):
            total = 60 * total + float(part)
        return total
    return None


def _empty(section="", group=""):
    return dict(section=section, group=group, stem="", options={}, answer="", explanation={},
                evidence_seg_id=None, evidence_time=None)


def _unique_object(pairs):
    # Don't let the JSON decoder silently discard an earlier question or option.
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"题目 JSON 中有重复的题号、选项或字段：{key}")
        result[key] = value
    return result


def _parse_json(text):
    try:
        items = json.loads(text, object_pairs_hook=_unique_object)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError(f"题目 JSON 格式错误：{exc}") from exc
    if isinstance(items, dict):
        items = items.get("questions", items)
    if not isinstance(items, (dict, list)):
        raise ValueError(_INVALID)
    result = {}
    for index, item in (items.items() if isinstance(items, dict) else enumerate(items, 1)):
        if not isinstance(item, dict):
            raise ValueError(f"题目 JSON 中的第 {index} 项格式不正确")
        if isinstance(items, list):
            index = next((item[k] for k in ("number", "num", "question_num", "id", "no") if k in item), index)
        number = str(index).strip()
        options = item.get("options")
        if not number.isdecimal() or int(number) <= 0:
            raise ValueError(f"题号 {number} 无效，请使用正整数")
        number = str(int(number))
        if number in result:
            raise ValueError(f"发现重复的第 {number} 题，请检查题号")
        if not isinstance(options, (dict, list)) or not 2 <= len(options) <= len(_LETTERS):
            raise ValueError(f"第 {number} 题的选项格式不正确，请使用 A 至 H")
        q = _empty(_clean(item.get("section")), _clean(item.get("group")))
        q["stem"] = _clean(item.get("stem"))
        for key, value in (options.items() if isinstance(options, dict) else zip(_LETTERS, options)):
            key = _clean(key).translate(_WIDTH).upper()
            value = _clean(value).translate(_WIDTH)
            prefix = _OPTION.match(value)
            if prefix:
                label = prefix[1] or prefix[2]
                if isinstance(options, list):
                    key = label
                elif label != key:
                    raise ValueError(f"第 {number} 题选项 {key} 与内容的标记 {label} 不一致")
                value = value[prefix.end():].strip()
            if len(key) != 1 or key not in _LETTERS or not value:
                raise ValueError(f"第 {number} 题选项无效，请使用 A 至 H 并填写选项内容")
            if key in q["options"]:
                raise ValueError(f"第 {number} 题含重复选项 {key}")
            q["options"][key] = value
        answer = _ANSWER.match(_clean(item.get("answer")).translate(_WIDTH))
        if answer:
            q["answer"] = answer[1].upper()
        elif item.get("answer") not in ("", None):
            raise ValueError(f"第 {number} 题答案无效，请填写选项字母或留空")
        exp = item.get("explanation")
        if isinstance(exp, str):
            exp = {"analysis": exp}
        if isinstance(exp, dict):
            q["explanation"] = {k: _clean(v) for k, v in exp.items()
                                if k in _TAGS and k != "answer" and _clean(v)}
        seg_id = item.get("evidence_seg_id")
        if type(seg_id) is int:
            q["evidence_seg_id"] = seg_id
        q["evidence_time"] = _seconds(item.get("evidence_time"))
        if item.get("evidence_time") not in (None, "") and q["evidence_time"] is None:
            raise ValueError(f"第 {number} 题定位时间无效，请填写秒数或分:秒")
        result[number] = q
    return result


def _set_answer(q, letter):
    if q["answer"] and q["answer"] != letter:
        raise ValueError(f"同一道题的答案 {q['answer']} 和 {letter} 冲突，请检查答案")
    q["answer"] = letter


def _answer_key(line, questions):
    """Return the last question on a complete answer row, never an 'A) ...' option."""
    if not line or not (line[0].isdigit() or line[0] in "(（Qq"):
        return None
    pairs = []
    for pattern in (_RANGE, _PAIR):
        if pattern.sub("", line).strip(" \t,，;；"):
            continue
        for match in pattern.finditer(line):
            if pattern is _RANGE:
                start, stop = int(match[1]), int(match[2])
                letters = re.sub(r"[\s,，]", "", match[3]).upper()
                if stop - start + 1 != len(letters):
                    raise ValueError(f"第 {start} 至 {stop} 题的答案数量与题号范围不一致")
                pairs.extend(enumerate(letters, start))
            else:
                pairs.append((int(match[1] or match[2]), match[3].upper()))
        break
    last = None
    for number, answer in pairs:
        q = questions.get(str(number))
        if q:
            _set_answer(q, answer)
            last = q
    if last and any(str(number) not in questions for number, _ in pairs):
        raise ValueError("集中答案中包含不存在的题号，请对照题目检查")
    return last


def _append(target, key, text):
    if text.strip():
        target[key] = (target.get(key, "") + " " + text.strip()).strip()


def _explain(q, field, text):
    if field == "answer":
        if not text.strip():
            return field
        answer = _ANSWER.match(text.strip())
        if answer:
            _set_answer(q, answer[1].upper())
            text = text.strip()[answer.end():].lstrip(" .。:：,，;；-–—")
        field = "analysis"
    _append(q["explanation"], field, text)
    return field


def _key_table_row(match):
    # PDF often keeps a row on one line; DOCX tables may put every cell on a new line.
    numbers, letters = match[1].split(), match[2].split()
    if len(numbers) != len(letters):
        return match[0]
    return " ".join(f"{n}.{letter}" for n, letter in zip(numbers, letters))


def _parse_text(text):
    questions = {}
    section = group = option = field = ""
    q = None
    in_key = False
    repeated_key = None
    repeated_labels = 0
    for raw in _KEY_TABLE.sub(_key_table_row, text).splitlines():
        line = re.sub(r"^[-*+•]\s*", "", _clean(raw)).translate(_WIDTH)
        heading = line.startswith("#")
        line = line.strip("# \t")
        if not line or line in ("---", "***"):
            continue
        header_text = line.strip("【】")
        header = _KEY_HEADER.match(header_text)
        if header and (heading or q is None or not _TAG.fullmatch(line)):
            rest = header_text[header.end():].strip()
            last = _answer_key(rest, questions)
            if not rest or last:
                repeated_key = None
                q, field, in_key = last, "analysis", True
                continue
        is_section = _SECTION.match(line)
        if is_section or _GROUP.match(line):
            if is_section:
                section, group = line.rstrip(":："), ""
            else:
                group = line.rstrip(":：")
            q = None
            repeated_key = None
            in_key = False
            continue
        if questions and (last := _answer_key(line, questions)):
            repeated_key = None
            q, field = last, "analysis"
            continue
        number = _NUMBER.match(line)
        if number:
            key = str(int(next(n for n in number.groups() if n)))
            line = line[number.end():].strip()
            option = field = ""
            repeated_key = key if key in questions and not in_key else None
            repeated_labels = 0
            if in_key or key in questions:
                q = questions.get(key)
                field = "answer"
            elif key != "0":
                q = questions[key] = _empty(section, group)
            else:
                q = None
        elif heading and not _TAG.match(line):
            if raw.lstrip().startswith("##"):
                group = line
            else:
                section, group = line, ""
            q = None
            in_key = False
            continue
        if q is None:
            continue

        # Tags take precedence over option-like text in translations and distractors.
        line = re.sub(r"[(（]\s*((?:解析|说明|详解|Analysis|Explanation)\s*[:：][^()（）]*)[)）]", r" \1 ", line, flags=re.I)
        tags = list(_TAG.finditer(line))
        body = line[:tags[0].start()] if tags else line
        # A repeated number can begin a numbered answer/explanation. A new
        # set of choices before its first tag, even split over lines, cannot.
        if repeated_key:
            repeated_labels += len(_OPTION.findall(body))
            if repeated_labels >= 2:
                raise ValueError(f"发现重复的第 {repeated_key} 题，请每次只导入一套题，或检查题号")
            if tags:
                repeated_key = None
        if field:
            field = _explain(q, field, body)
        else:
            pos = 0
            for marker in _OPTION.finditer(body):
                _append(q["options"] if option else q, option or "stem", body[pos:marker.start()])
                option = marker[1] or marker[2]
                if option in q["options"]:
                    raise ValueError(f"第 {key} 题含重复选项 {option}")
                q["options"][option] = ""
                pos = marker.end()
            _append(q["options"] if option else q, option or "stem", body[pos:])
        for i, tag in enumerate(tags):
            field = _FIELD[(tag[1] or tag[2]).lower()]
            end = tags[i + 1].start() if i + 1 < len(tags) else len(line)
            field = _explain(q, field, line[tag.end():end])
    return questions


def parse_questions_content(content: str | bytes, filename: str = "") -> dict[str, dict]:
    suffix = pathlib.Path(filename).suffix.lower()
    if isinstance(content, bytes) and suffix in DOCUMENT_EXTS:
        text = extract_document(content, suffix, questions=True)
    else:
        text = _decode(content) if isinstance(content, bytes) else content
    if not isinstance(text, str) or not (text := text.strip().lstrip("\ufeff").strip()):
        raise ValueError("题目与解析文件为空")
    # [1] is also a valid plain-text question marker.
    if suffix == ".json" or text.startswith("{") or re.match(r"\[\s*(?:\{|\])", text):
        questions = _parse_json(text)
    else:
        questions = _parse_text(text)
    valid = {}
    for key in sorted(questions, key=int):
        q = questions[key]
        options = q["options"]
        if not options and suffix != ".json" and not q["answer"]:
            # Non-listening answer tables and page labels from full exam PDFs.
            continue
        if not {"A", "B"}.issubset(options) or not all(options.values()):
            raise ValueError(f"第 {key} 题的选项不完整，请至少填写 A 和 B，并检查空选项")
        if q["answer"] and q["answer"] not in options:
            raise ValueError(f"第 {key} 题的答案 {q['answer']} 不在该题选项中，请检查答案")
        valid[key] = q
    if not valid:
        raise ValueError(_INVALID)
    return valid


def parse_questions_file(path: pathlib.Path | str) -> dict[str, dict]:
    path = pathlib.Path(path)
    return parse_questions_content(path.read_bytes(), path.name)


_CUE = re.compile(r"\bQuestion\s+(\d+)\b|第\s*(\d+)\s*题|[問问]\s*(\d+)\b|(?<!\d)(\d+)\s*番", re.I)
_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]+")
_QUOTE = re.compile(r'''["“「『‘]([^"”」』’\n]+)["”」』’]|(?<!\w)'([^'\n]+)'(?!\w)''')


def _start(seg):
    speech = seg.get("speech_start")
    return round(float(speech if speech is not None else seg.get("start") or 0.0), 2)


def _features(text):
    text = text.casefold()
    compact = re.sub(r"[\W_]", "", text)
    words = set(re.findall(r"[^\W_]+", _CJK.sub(" ", text)))
    for run in _CJK.findall(text):
        words.update(run[i:i+2] for i in range(len(run) - 1))
    return compact, words


def _score(query, candidate):
    text, words = query
    other, tokens = candidate
    if not text or not other:
        return 0.0
    if text == other:
        return 1.0
    if text in other or (len(other) >= 8 and other in text):
        return 0.8 + 0.2 * min(len(text), len(other)) / max(len(text), len(other))
    return len(words & tokens) / max(1, len(words | tokens))


def _best_match(queries, candidates, threshold, *, unassigned=False):
    best = None
    best_score = 0.0
    for seg, features in candidates:
        if unassigned and seg.get("question_num") is not None:
            continue
        score = max(_score(query, features) for query in queries)
        if score >= threshold and score > best_score:
            best, best_score = seg, score
    return best


def _time_distance(seg, timestamp):
    start = _start(seg)
    end = float(seg.get("end") or seg.get("speech_end") or start)
    return (0 if start <= timestamp <= end else 1, abs(start - timestamp))


def link_questions_to_segments(questions: dict[str, dict], segments: list[dict], *,
                               duration: float | None = None) -> dict[str, dict]:
    """Only question_num is written to the caller's segments. Questions are copied."""
    linked = copy.deepcopy(questions)
    limit = _seconds(duration) or max((float(s.get("end") or 0) for s in segments), default=0)
    by_id = {seg["id"]: seg for seg in segments if seg.get("id") is not None}
    assigned = {seg.get("question_num") for seg in segments}
    candidates = []
    # Reserve explicit spoken numbers before matching any printed stems.
    for seg in segments:
        if seg.get("kind") == "direction":
            continue
        text = seg.get("en") or ""
        candidates.append((seg, _features(text)))
        if seg.get("question_num") is None:
            for cue in _CUE.finditer(text):
                number = int(next(n for n in cue.groups() if n))
                if str(number) in linked and number not in assigned:
                    seg["question_num"] = number
                    assigned.add(number)
                    break

    for key, q in linked.items():
        number = int(key)
        stem = _features(q.get("stem") or "")
        if number not in assigned and len(stem[0]) >= 10:
            seg = _best_match([stem], candidates, 0.72, unassigned=True)
            if seg is not None:
                seg["question_num"] = number
                assigned.add(number)

        location = (q.get("explanation") or {}).get("location") or ""
        timestamp = _seconds(q.get("evidence_time"))
        seg = by_id.get(q.get("evidence_seg_id"))
        if seg is None and timestamp is None and (clock := _CLOCK.search(location)):
            timestamp = _seconds(clock[0])
        if timestamp is not None and limit and timestamp >= limit:
            raise ValueError(f"第 {key} 题的定位时间（{timestamp:g} 秒）超出音频时长（{limit:g} 秒），请检查定位")
        if seg is None:
            if timestamp is not None:
                seg = min((s for s, _ in candidates), key=lambda s: _time_distance(s, timestamp), default=None)
            elif location:
                snippets = [location] + [m[1] or m[2] for m in _QUOTE.finditer(location)]
                queries = [f for f in map(_features, snippets)
                           if (len(f[0]) >= 8 or len(f[1]) >= 3) and f[0] not in {"question", "questions"}]
                if queries:
                    seg = _best_match(queries, candidates, 0.48)
        q["evidence_seg_id"] = seg.get("id") if seg is not None else None
        q["evidence_time"] = _start(seg) if seg is not None and timestamp is None else timestamp
    return linked
