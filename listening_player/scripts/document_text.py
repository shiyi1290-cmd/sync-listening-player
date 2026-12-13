"""Read the main text of uploaded documents locally, without launching an office suite."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
import re
from struct import unpack_from
from xml.etree import ElementTree as ET
from zipfile import ZipFile

DOCUMENT_EXTS = {".docx", ".doc", ".pdf"}
TIMED_EXTS = {".srt", ".vtt"}
TEXT_EXTS = DOCUMENT_EXTS | TIMED_EXTS | {".txt"}
MAX_TEXT_BYTES = 20 * 1024 * 1024
_MAX_PAGES = 300
_OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def import_mode(path):
    if not path:
        return "asr"
    return "subtitle" if Path(path).suffix.lower() in TIMED_EXTS else "aligned"


class DocumentError(ValueError):
    """A user-facing error, safe to return from the upload API."""


class _NoDTD(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise DocumentError("Word 文档包含不支持的 XML 声明，请另存为 DOCX 后重试")


def _xml(archive, name):
    info = archive.getinfo("word/" + name + ".xml")
    if info.file_size > MAX_TEXT_BYTES:
        raise DocumentError("Word 文档解压后正文过大，请分成较小的文件")
    return ET.fromstring(archive.read(info), parser=ET.XMLParser(target=_NoDTD()))


def _list_labels(archive, w):
    """Word stores automatic question numbers outside the visible text runs."""
    lists, styles, counters = {}, {}, {}
    if "word/numbering.xml" in archive.namelist():
        numbering = _xml(archive, "numbering")
        definitions = {n.get(w + "abstractNumId"): n for n in numbering.findall(w + "abstractNum")}
        for num in numbering.findall(w + "num"):
            ref = num.find(w + "abstractNumId")
            definition = definitions.get(ref.get(w + "val")) if ref is not None else None
            if definition is None:
                continue
            for level in definition.findall(w + "lvl")[:9]:
                i = level.get(w + "ilvl", "0")
                if not re.fullmatch("[0-8]", i):
                    continue
                fmt = level.find(w + "numFmt")
                start = num.find(f"{w}lvlOverride[@{w}ilvl='{i}']/{w}startOverride")
                if start is None:
                    start = level.find(w + "start")
                if fmt is not None:
                    value = int(start.get(w + "val")) if start is not None else 1
                    lists[num.get(w + "numId"), i] = fmt.get(w + "val"), value
        if "word/styles.xml" in archive.namelist():
            for style in _xml(archive, "styles").findall(w + "style"):
                props = style.find(f"{w}pPr/{w}numPr")
                if props is not None:
                    styles[style.get(w + "styleId")] = props

    def label(paragraph):
        props = paragraph.find(f"{w}pPr/{w}numPr")
        if props is None:
            style = paragraph.find(f"{w}pPr/{w}pStyle")
            if style is not None:
                props = styles.get(style.get(w + "val"))
        if props is None or (num := props.find(w + "numId")) is None:
            return ""
        level = props.find(w + "ilvl")
        ident = num.get(w + "val")
        index = level.get(w + "val") if level is not None else "0"
        key = ident, index
        fmt, start = lists.get(key, ("", 1))
        if fmt not in {"decimal", "decimalZero", "upperLetter", "lowerLetter"}:
            return ""
        value = counters.get(key, start)
        counters[key] = value + 1
        for child in range(int(index) + 1, 9):
            counters.pop((ident, str(child)), None)
        if fmt.endswith("Letter"):
            return chr(64 + value) + ") " if 1 <= value <= 26 else ""
        return f"{value}. "

    return label


def _docx(data, questions):
    if data.startswith(_OLE_MAGIC):
        raise DocumentError("请先解除 Word 文档的密码保护，或按实际格式另存为 DOCX")
    with ZipFile(BytesIO(data)) as archive:
        root = _xml(archive, "document")
        w = root.tag.removesuffix("document")
        body = root.find(w + "body")
        if body is None:
            raise DocumentError("未找到 Word 正文，请另存为 DOCX 后重试")
        label = _list_labels(archive, w) if questions else None
        special = {w + "tab": "\t", w + "br": "\n", w + "cr": "\n", w + "noBreakHyphen": "-"}
        lines = []
        # Paragraph order includes table cells. Join runs before interpreting tags such as 答案：.
        for p in body.iter(w + "p"):
            line = "".join((node.text or "") if node.tag == w + "t" else special.get(node.tag, "")
                           for node in p.iter()).strip()
            lines.append((label(p) if label and line else "") + line)
        return "\n".join(lines)


def _doc_body(word, table):
    # MS-DOC 2.4.1: follow the CLX piece table, not the physical order of bytes.
    # ccpText is the length of the main story, excluding headers and comments.
    length = unpack_from("<I", word, 0x4C)[0]
    offset, size = unpack_from("<II", word, 0x1A2)
    clx = table[offset:offset+size]
    pos = 0
    while clx[pos] == 1:  # optional formatting records (Prc)
        pos += 3 + unpack_from("<H", clx, pos+1)[0]
    lcb = unpack_from("<I", clx, pos+1)[0]
    if clx[pos] != 2 or lcb < 4 or (lcb-4) % 12 or pos+5+lcb > len(clx) or length > len(word):
        raise ValueError("Invalid Word piece table")
    pieces = clx[pos+5:]
    count = (lcb-4) // 12
    start = 0
    result = []
    for i in range(count):
        if start == length:
            break
        end = min(length, unpack_from("<I", pieces, 4*(i+1))[0])
        fc = unpack_from("<I", pieces, 4*(count+1) + 8*i + 2)[0]
        compressed = bool(fc & 0x40000000)
        address = (fc & 0x3fffffff) // (2 if compressed else 1)
        stop = address + (end-start) * (1 if compressed else 2)
        if end <= start or stop > len(word):
            raise ValueError("Invalid Word text range")
        result.append(word[address:stop].decode("cp1252" if compressed else "utf-16-le", errors="replace"))
        start = end
    if start != length:
        raise ValueError("Incomplete Word text")
    # Retain displayed field results, not instructions or table control characters.
    text = re.sub(r"\x13[^\x13-\x15]*[\x14\x15]", "", "".join(result))
    return re.sub(r"[\x00-\x06\x08\x0e-\x1f]", "", re.sub(r"[\x07\x0b-\x0d]", "\n", text))


def _doc(data):
    try:
        import olefile
    except ImportError as exc:
        raise DocumentError("缺少 DOC 读取组件 olefile，请安装 requirements.txt 或另存为 DOCX") from exc
    with olefile.OleFileIO(BytesIO(data)) as ole:
        if ole.exists("EncryptedPackage"):
            raise DocumentError("Word 文档已加密，请解除密码保护后重试")
        word = ole.openstream("WordDocument").read()
        if word[:2] != b"\xec\xa5":
            raise DocumentError("请将旧版 Word 文档另存为 DOCX 后重试")
        flags = unpack_from("<H", word, 10)[0]
        if flags & 0x0100:
            raise DocumentError("Word 文档已加密，请解除密码保护后重试")
        table = ole.openstream("1Table" if flags & 0x0200 else "0Table").read()
        return _doc_body(word, table)


def _reflow(text):
    """Join obvious PDF line wraps in prose, keeping speaker and bilingual breaks."""
    lines = []
    for raw in text.splitlines():
        line = raw.strip()
        if lines and lines[-1] and line and not re.search(r'[.!?。！？：:…]["”’）)]?$', lines[-1]):
            if re.match(r"[\u3400-\u9fffぁ-ヿ，。、]", line) and re.search(r"[\u3400-\u9fffぁ-ヿ，、]$", lines[-1]):
                lines[-1] += line
                continue
            if line[0].islower() and re.search(r"[a-zA-Z,;-]$", lines[-1]):
                lines[-1] += ("" if lines[-1].endswith("-") else " ") + line
                continue
        lines.append(line)
    return "\n".join(lines)


def _pdf(data, questions):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise DocumentError("缺少 PDF 读取组件 pypdf，请安装 requirements.txt 后重试") from exc
    if b"%PDF-" not in data[:1024]:
        raise DocumentError("不是有效的 PDF 文件，请检查格式或重新导出")
    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted:
        raise DocumentError("PDF 已加密，请解除密码保护后重试")
    if len(reader.pages) > _MAX_PAGES:
        raise DocumentError(f"PDF 超过 {_MAX_PAGES} 页，请单独导出需要的页面")
    pages = []
    total = 0
    for page in reader.pages:
        text = (page.extract_text() or "").strip()
        total += len(text.encode("utf-8"))
        if total > MAX_TEXT_BYTES:
            raise DocumentError("PDF 正文过长，请单独导出需要的页面")
        if text:
            pages.append(text if questions else _reflow(text))
    return "\n".join(pages)


def extract_document(data: bytes, suffix: str, *, questions=False) -> str:
    suffix = suffix.lower()
    if not data or len(data) > MAX_TEXT_BYTES:
        raise DocumentError("文档为空或超过 20 MB")
    try:
        if suffix == ".pdf":
            text = _pdf(data, questions)
        elif suffix == ".docx":
            text = _docx(data, questions)
        elif suffix == ".doc":
            text = _doc(data)
        else:
            raise DocumentError("仅支持 DOC、DOCX 或 PDF 文档")
        text = text.replace("\u00ad", "").replace("\u200b", "").replace("\xa0", " ").strip()
        if not text or (suffix == ".pdf" and not any(c.isalpha() for c in text)):
            raise DocumentError("未读到可用文字。扫描件或图片请先做文字识别（OCR），再导入可复制文字的文档")
        if len(text.encode("utf-8")) > MAX_TEXT_BYTES:
            raise DocumentError("提取的文字超过 20 MB，请分成较小的文件")
        return text
    except DocumentError:
        raise
    except Exception as exc:
        # The document libraries raise several types of exceptions on malformed files.
        raise DocumentError(f"读取 {suffix[1:].upper()} 失败，请检查文件是否损坏、加密或格式不符，或另存为 TXT") from exc
