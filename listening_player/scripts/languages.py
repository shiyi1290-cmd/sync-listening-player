"""Shared language contract. Imported by the standard-library HTTP server."""
import re

LANGUAGES = [
    dict(code=code, name=name, native=native, short=short, whisper=whisper)
    for code, name, native, short, whisper in (
        ("en", "英语", "English", "英", "english"),
        ("zh", "中文", "简体中文", "中", "chinese"),
        ("ja", "日语", "日本語", "日", "japanese"),
        ("ko", "韩语", "한국어", "韩", "korean"),
        ("fr", "法语", "Français", "法", "french"),
        ("de", "德语", "Deutsch", "德", "german"),
        ("es", "西班牙语", "Español", "西", "spanish"),
        ("ru", "俄语", "Русский", "俄", "russian"),
    )
]
BY_CODE = {item["code"]: item for item in LANGUAGES}
SOURCES = ("auto", *BY_CODE)


def language_name(code):
    if code == "zh":
        return "简体中文"
    return BY_CODE[code]["name"] if code in BY_CODE else f"语言代码 {code}"


def join_text(parts, lang):
    return ("" if lang in ("ja", "zh") else " ").join(x.strip() for x in parts if x.strip())


def sentences(text):
    # Do not split decimal numbers or honorifics. Keep punctuation and closing quotes.
    result, pos = [], 0
    for m in re.finditer(r"""(?:[。！？]+|[!?]+|\.+(?=\s|$|["'”’）)]))["'”’」』）)\]]*""", text):
        piece = text[pos:m.end()].strip()
        if re.search(r"\b(?:Mr|Mrs|Dr|Ms|Prof|Sr|Mme|M|St|e\.g|i\.e)\.$", piece, re.I):
            continue
        if re.fullmatch(r"Question\s+\d{1,2}\.", piece, re.I) and text[m.end():].strip():
            continue
        if piece:
            result.append(piece)
        pos = m.end()
    if text[pos:].strip():
        result.append(text[pos:].strip())
    return result
