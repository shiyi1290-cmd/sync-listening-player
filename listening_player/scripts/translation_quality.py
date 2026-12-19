"""Conservative checks for model output. Never filter a user's own translations."""
from collections import defaultdict
import re
import unicodedata

_PREFIX = re.compile(r"^(?:译文|翻译结果|翻译|translation|translated text)\s*[:：]\s*", re.I)
_SCRIPT = {
    "zh": r"[\u3400-\u9fff]", "ja": r"[\u3400-\u9fffぁ-ヿ]",
    "ko": r"[가-힣]", "ru": r"[А-Яа-яЁё]",
}
_LANG = {"en": "English", "zh": "Simplified Chinese (简体中文)", "ja": "Japanese",
         "ko": "Korean", "fr": "French", "de": "German", "es": "Spanish", "ru": "Russian"}


def clean_translation(text: str) -> str:
    text = _PREFIX.sub("", text.strip())
    text = re.split(r"\n\s*(?:译注|译者注|Translator's note)\s*[:：]", text, maxsplit=1, flags=re.I)[0]
    if (text.startswith("“") and text.endswith("”")) or (text.startswith('"') and text.endswith('"')):
        inner = text[1:-1].strip()
        if inner and "“" not in inner and '"' not in inner:
            text = inner
    return re.sub(r"\s+", " ", text).strip()


def _key(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold() if c.isalnum())


def _label(text):
    # Standalone brands, e-mail addresses, numbers and acronyms can be invariant.
    text = text.strip()
    if not any(c.isalpha() for c in text):
        return True
    if re.fullmatch(r"(?:https?://|www\.)\S+|[^\s@]+@[^\s@]+", text):
        return True
    if re.fullmatch(r"[A-Z0-9][A-Z0-9.+_-]{1,11}", text):
        return True
    return bool(re.fullmatch(r"(?:[A-Z][a-zA-Z0-9-]+|[a-z][A-Z][a-zA-Z0-9]+)"
                             r"(?: (?:[A-Z][a-zA-Z0-9-]+)){0,2}", text))


def translation_script_ok(source: str, translated: str, target_lang: str) -> bool:
    answer = translated.strip()
    if not answer:
        return False
    src, dest = _key(source), _key(answer)
    if src == dest:
        return _label(source) and src not in {
            "hello", "thanks", "goodbye", "yes", "no", "okay", "welcome", "noway", "gotit", "iagree",
        }
    if not dest and src:
        return False
    if not any(c.isalpha() for c in source):
        return bool(answer)
    if not re.search(_SCRIPT.get(target_lang, r"[a-zA-ZÀ-ÿ]"), answer):
        return False
    if len(dest) > max(80, 10 * len(src)) or (
        len(dest) >= 18 and re.search(r"(.{2,24})\1{4,}", dest)
        and not re.search(r"(.{2,24})\1{4,}", src)
    ):
        return False
    if target_lang in _SCRIPT and len(src) >= 12 and src in dest and not _label(source):
        return False
    return True


def local_messages(text, source, target, retry=False, previous=""):
    if retry:
        return [{"role": "system", "content": "只翻译用户提供的字幕，保留原意，不要复述原文、解释或添加标签。"},
                {"role": "user", "content": f"请译成{_LANG.get(target, target)}：\n{text}"}]
    if previous:
        language = _LANG.get(target, target).split(" (")[0]
        return [{"role": "system", "content": "You are a professional subtitle translator. Translate only the current line. "
                "Use the previous line for disambiguation. No explanations."},
                {"role": "user", "content": f"Previous line: {previous}\nCurrent line: {text}\n"
                 f"{language} translation of the current line:"}]
    return [{"role": "system", "content": "You are a professional translator. Only return the translated text."},
            {"role": "user", "content": f"Translate from {_LANG.get(source, source)} to {_LANG.get(target, target)}:\n{text}"}]


def translate_once(rows, translator, progress=None, *, use_context=False, **kwargs):
    """Group identical requests, preserving context before filtering and batching."""
    groups = defaultdict(list)
    for i, row in enumerate(rows):
        if not (row.get("zh") or "").strip() and row["en"].strip():
            previous = ""
            # Keep longer, self-contained lines on the original prompt: a small
            # local model can otherwise mix names and details from two sentences.
            if use_context and i and len(row["en"]) <= 64:
                prev = rows[i - 1]
                if (prev.get("group") == row.get("group") and prev.get("section") == row.get("section")
                        and prev.get("kind") != "direction"):
                    previous = prev["en"].strip()[-160:]
            groups[row["en"], previous].append(row)
    if not groups:
        return
    # Prompt context stays on temporary requests, never in the saved transcript.
    unique = [dict(en=text, previous=previous, zh="") for text, previous in groups]
    unique.sort(key=lambda r: len(r["en"]))
    pending = sum(map(len, groups.values()))

    def notify(done, total):
        if progress:
            progress(round(done * pending / max(total, 1)), pending)

    translator(unique, on_progress=notify, **kwargs)
    for request in unique:
        text = request["en"]
        result = request["zh"]
        if not translation_script_ok(text, result, kwargs["target_lang"]):
            result = ""
        for row in groups[text, request["previous"]]:
            row["zh"] = result
