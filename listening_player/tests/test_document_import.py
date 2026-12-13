"""Regression tests for document uploads. Run from the repository root with unittest."""
from io import BytesIO
import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from listening_player import server
from listening_player.scripts import document_text as docs, question_parser as questions, text_align


def docx(body, numbering="", styles=""):
    result = BytesIO()
    with ZipFile(result, "w") as z:
        for part, content in [("document", f"<w:body>{body}</w:body>"),
                              ("numbering", numbering), ("styles", styles)]:
            if content:
                z.writestr(f"word/{part}.xml", f'<w:{part} xmlns:w="urn:word">{content}</w:{part}>')
    return result.getvalue()


def paragraph(text):
    return f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>"


def pdf(*pages, locked=False):
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    writer = PdfWriter()
    for text in pages:
        page = writer.add_blank_page(width=480, height=240)
        if text:
            font = DictionaryObject({NameObject(k): NameObject(v) for k, v in [
                ("/Type", "/Font"), ("/Subtype", "/Type1"), ("/BaseFont", "/Helvetica")]})
            page[NameObject("/Resources")] = DictionaryObject({
                NameObject("/Font"): DictionaryObject({NameObject("/F"): font})})
            stream = DecodedStreamObject()
            stream.set_data(f"BT /F 12 Tf 10 150 Td <{text.encode().hex()}> Tj ET".encode())
            page[NameObject("/Contents")] = stream
    if locked:
        writer.encrypt("test")
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


class DocumentTests(unittest.TestCase):
    def test_docx_runs_breaks_cells_and_numbering(self):
        body = ('<w:p><w:pPr><w:pStyle w:val="ListNumber"/></w:pPr>'
                '<w:r><w:t>Where?</w:t><w:br/><w:t>A) Home</w:t></w:r></w:p>'
                '<w:tbl><w:tr><w:tc>' + paragraph("B) School") + '</w:tc></w:tr></w:tbl>'
                '<w:p><w:r><w:t>答</w:t></w:r><w:r><w:t>案：B</w:t></w:r></w:p>'
                + paragraph("定位：00:05") + paragraph("解析：去学校。"))
        numbering = ('<w:abstractNum w:abstractNumId="7"><w:lvl w:ilvl="0"><w:numFmt w:val="decimal"/>'
                     '</w:lvl></w:abstractNum><w:num w:numId="2"><w:abstractNumId w:val="7"/>'
                     '<w:lvlOverride w:ilvl="0"><w:startOverride w:val="4"/></w:lvlOverride></w:num>')
        styles = ('<w:style w:styleId="ListNumber"><w:pPr><w:numPr><w:numId w:val="2"/>'
                  '</w:numPr></w:pPr></w:style>')
        parsed = questions.parse_questions_content(docx(body, numbering, styles), "练习.DOCX")
        self.assertEqual(parsed["4"]["stem"], "Where?")
        self.assertEqual(parsed["4"]["options"], {"A": "Home", "B": "School"})
        self.assertEqual(parsed["4"]["answer"], "B")
        self.assertEqual(parsed["4"]["explanation"], {"location": "00:05", "analysis": "去学校。"})

    def test_doc_piece_table_mixed_encodings_stops_before_footer(self):
        word = bytearray(1024)
        first, second = "1. A) Yes B) No\r", "答案：A"
        word[600:600+len(first)] = first.encode()
        extra = (second + "页脚").encode("utf-16-le")
        word[512:512+len(extra)] = extra
        total = len(first + second)
        pieces = struct.pack("<III", 0, len(first), total+2)
        pieces += struct.pack("<HIHHIH", 0, 0x40000000 | 1200, 0, 0, 512, 0)
        table = b"\x02" + struct.pack("<I", len(pieces)) + pieces
        struct.pack_into("<I", word, 0x4c, total)
        struct.pack_into("<II", word, 0x1a2, 0, len(table))
        self.assertEqual(docs._doc_body(word, table), first.strip() + "\n" + second)

    def test_document_upload_passes_txt_to_external_worker(self):
        body = b""
        for field, text in [("transcript_file", "Hello."), ("translation_file", "你好。"),
                            ("questions_file", "1. A) Hello B) Bye")]:
            body += (f'--test\r\nContent-Disposition: form-data; name="{field}"; '
                     f'filename="{field}.DOCX"\r\n\r\n').encode() + docx(paragraph(text)) + b"\r\n"
        body += b"--test--\r\n"
        files = {}
        with tempfile.TemporaryDirectory() as tmp, patch.object(server, "JOBS_DIR", Path(tmp)):
            server.MultipartReader(BytesIO(body), len(body), "test").parse("job_test", "custom_test", files)
            self.assertEqual([p.suffix for p in files.values()], [".txt"] * 3)
            self.assertEqual(docs.import_mode(files["transcript_file"]), "aligned")
            self.assertEqual(text_align.parse_file(files["translation_file"])[0]["en"], "你好。")
            self.assertEqual(questions.parse_questions_file(files["questions_file"])["1"]["options"]["A"], "Hello")

    def test_tables_and_groups(self):
        for grid in ["1 2\nA B", "题号\n1\n2\n答案\nA\nB"]:
            parsed = questions.parse_questions_content(
                "[Listening]\n1. A) Y B) N\nQuestions 2 to 3 are based on a talk.\n2. A) X B) Z\n" + grid)
            self.assertEqual(parsed["1"]["options"]["B"], "N")
            self.assertEqual([q["answer"] for q in parsed.values()], ["A", "B"])

    def test_malformed_and_empty(self):
        for suffix in docs.DOCUMENT_EXTS:
            with self.assertRaises(docs.DocumentError):
                docs.extract_document(b"not a document", suffix)
        with self.assertRaisesRegex(docs.DocumentError, "OCR"):
            docs.extract_document(docx(paragraph("")), ".docx")
        with self.assertRaisesRegex(ValueError, "重复"):
            questions.parse_questions_content("1. A) Y B) N\n1. A) X B) Z")

    def test_existing_formats_and_direct_file_read(self):
        self.assertEqual(docs.import_mode(None), "asr")
        with tempfile.TemporaryDirectory() as tmp:
            for ext in ["srt", "vtt"]:
                path = Path(tmp) / ("audio." + ext)
                path.write_text("00:00:01.000 --> 00:00:03.000\nHello.", encoding="utf8")
                self.assertEqual(docs.import_mode(path), "subtitle")
                self.assertEqual(text_align.parse_file(path)[0]["start"], 1)
            src = Path(tmp) / "script.docx"
            src.write_bytes(docx(paragraph("Good morning.") + paragraph("早上好。")))
            row = text_align.parse_file(src, "en", "zh")[0]
            self.assertEqual((row["en"], row["zh"]), ("Good morning.", "早上好。"))
        for content, ext in [('{"1":{"options":["a","b"]}}', ".json"), ("[1] A) a B) b", ".md"),
                             ("1. A) a B) b", ".txt")]:
            self.assertEqual(questions.parse_questions_content(content, "q"+ext)["1"]["options"]["B"], "b")

    def test_question_validation_is_consistent_across_formats(self):
        for text in [
            "1. A) yes B) no 答案：C",
            "1. A) yes B) no\n2. A) yes B) no\n参考答案：1-2 DA",
            "1. A) yes B) no\n2. A) yes B) no\n参考答案：1-2 A",
            "1. A) yes B) no\n1. A 2. B",
            "1. A) yes B) no\n答案：Z",
            "1. A) yes B) no\n2. A) yes",
            "1. A) yes B) no C)",
            "1. A) yes A) again B) no",
            '[{"options":["a","b"],"answer":"C"}]',
            '[{"options":["a","b"]},{"options":[]}]',
            '{"1":{"options":{"A":"x","B":"y","B":"z"}}}',
            '{"1":{"options":["a","b"]},"1":{"options":["x","y"]}}',
            '[{"id":1,"options":["a","b"]},{"number":"01","options":["x","y"]}]',
        ]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                questions.parse_questions_content(text)

    def test_duplicate_stems_vs_numbered_explanations(self):
        sheet = "1. Where?\nA) Here.\nB) There.\n"
        for duplicate in ["1. Who?\nA) Jane.\nB) Tom.", "1. A) Jane. B) Tom. 答案：B"]:
            with self.subTest(duplicate=duplicate), self.assertRaisesRegex(ValueError, "重复"):
                questions.parse_questions_content(sheet + duplicate)
        for key in ["1. B 解析：A) 错 B) 对", "参考答案与解析\n1. 答案：B\n解析：A) 错 B) 对"]:
            q = questions.parse_questions_content(sheet + key)["1"]
            self.assertEqual(q["answer"], "B")
            self.assertEqual(q["explanation"]["analysis"], "A) 错 B) 对")

    def test_timestamp_must_belong_to_audio(self):
        segments = [{"id": 1, "start": 1, "end": 12, "en": "Hello."}]
        for timestamp in ("00:16", "08:00"):
            q = questions.parse_questions_content(f"1. A) yes B) no 定位：{timestamp}")
            with self.assertRaisesRegex(ValueError, "超出音频"):
                questions.link_questions_to_segments(q, segments, duration=16)
        q = questions.parse_questions_content("1. A) yes B) no 定位：00:13")
        linked = questions.link_questions_to_segments(q, segments, duration=16)
        self.assertEqual(linked["1"]["evidence_time"], 13)
        with self.assertRaisesRegex(ValueError, "定位时间"):
            questions.parse_questions_content('[{"options":["a","b"],"evidence_time":-2}]')

    @unittest.skipUnless(importlib.util.find_spec("pypdf"), "requires pypdf")
    def test_pdf_multipage_and_rejections(self):
        parsed = questions.parse_questions_content(pdf("1. A) Yes B) No", "Answer: B"), "q.PDF")
        self.assertEqual(parsed["1"]["answer"], "B")
        with self.assertRaisesRegex(docs.DocumentError, "OCR"):
            docs.extract_document(pdf(""), ".pdf")
        with self.assertRaisesRegex(docs.DocumentError, "加密"):
            docs.extract_document(pdf("Locked", locked=True), ".pdf")


if __name__ == "__main__":
    unittest.main()
