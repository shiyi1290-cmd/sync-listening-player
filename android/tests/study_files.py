"""Run from the repo root with JAVA_HOME and Android build dependencies available."""
from pathlib import Path
from zipfile import ZipFile
import os
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parents[1]
BUILD = HERE / "build/docs"
DEPS = HERE / "deps/docs"


def fixtures():
    (BUILD / "gb.txt").write_bytes("译文".encode("gb18030"))
    (BUILD / "utf16.txt").write_bytes("原文".encode("utf-16"))
    number = ('<w:abstractNum w:abstractNumId="7"><w:lvl w:ilvl="0"><w:numFmt w:val="decimal"/>'
              '</w:lvl></w:abstractNum><w:num w:numId="2"><w:abstractNumId w:val="7"/>'
              '<w:lvlOverride w:ilvl="0"><w:startOverride w:val="4"/></w:lvlOverride></w:num>')
    style = ('<w:style w:styleId="ListNumber"><w:pPr><w:numPr><w:numId w:val="2"/>'
             '</w:numPr></w:pPr></w:style>')
    body = ('<w:body><w:p><w:pPr><w:pStyle w:val="ListNumber"/></w:pPr>'
            '<w:r><w:t>Where?</w:t><w:br/><w:t>A) Home</w:t></w:r></w:p>'
            '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>B) School</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
            '<w:p><w:r><w:t>答</w:t></w:r><w:r><w:t>案：B</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>定位：00:05</w:t></w:r></w:p></w:body>')
    with ZipFile(BUILD / "numbered.docx", "w") as doc:
        for part, text in [("numbering", number), ("styles", style), ("document", body)]:
            doc.writestr(f"word/{part}.xml", f'<w:{part} xmlns:w="urn:word">{text}</w:{part}>')
    # CFB header + FAT + directory + two regular streams. Text pieces are not physically sequential.
    data = bytearray(19 * 512)
    struct.pack_into("<Q", data, 0, 0xe11ab1a1e011cfd0)
    struct.pack_into("<HHHHH", data, 24, 0x3e, 3, 0xfffe, 9, 6)
    struct.pack_into("<IIIIIIII", data, 44, 1, 1, 0, 4096, 0xfffffffe, 0, 0xfffffffe, 0)
    struct.pack_into("<109i", data, 76, 0, *([-1] * 108))
    fat = [-3, -2, *range(3, 10), -2, *range(11, 18), -2]
    struct.pack_into("<128i", data, 512, *fat, *([-1] * (128 - len(fat))))
    for i, name, first in [(0, "Root Entry", -2), (1, "WordDocument", 2), (2, "0Table", 10)]:
        p = 1024 + i * 128
        label = (name + "\0").encode("utf-16-le")
        data[p:p+len(label)] = label
        struct.pack_into("<HBBiii", data, p+64, len(label), 5 if i == 0 else 2, 1, -1,
                         2 if i == 1 else -1, 1 if i == 0 else -1)
        struct.pack_into("<ii", data, p+116, first, 0 if i == 0 else 4096)
    first, second = "1. A) Yes B) No\r", "答案：A"
    n = len(first + second)
    word = 3 * 512
    data[word+600:word+600+len(first)] = first.encode()
    extra = (second + "页脚").encode("utf-16-le")
    data[word+512:word+512+len(extra)] = extra
    pieces = struct.pack("<IIIHIHHIH", 0, len(first), n+2, 0, 0x40000000 | 1200, 0, 0, 512, 0)
    table = b"\x02" + struct.pack("<I", len(pieces)) + pieces
    struct.pack_into("<H", data, word, 0xa5ec)
    struct.pack_into("<I", data, word+0x4c, n)
    struct.pack_into("<II", data, word+0x1a2, 0, len(table))
    data[11*512:11*512+len(table)] = table
    (BUILD / "legacy.doc").write_bytes(data)


def pdf_stubs():
    # The PDF parser, text stripper, font resources and test PDF are real. No Android system here.
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    page_writer = PdfWriter()
    for s in ("1. A) Yes B) No", "Answer: B"):
        page = page_writer.add_blank_page(width=480, height=240)
        font = DictionaryObject({NameObject(k): NameObject(v) for k, v in [
            ("/Type", "/Font"), ("/Subtype", "/Type1"), ("/BaseFont", "/Helvetica")]})
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F"): font})})
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F 12 Tf 10 150 Td <{s.encode().hex()}> Tj ET".encode())
        page[NameObject("/Contents")] = page_writer._add_object(stream)
    page_writer.write(BUILD / "text.pdf")
    files = []
    for name, code in {
        "PDFBoxResourceLoader": """package com.tom_roush.pdfbox.android;
public class PDFBoxResourceLoader {
 public static boolean isReady(){return true;}
 public static java.io.InputStream getStream(String path) throws java.io.IOException {
  return new java.io.FileInputStream(new java.io.File("android/build/docs/assets",path));
 }
}""",
        "Log": "package android.util; public class Log {" + "".join(
            f"public static int {k}(String a,String b){{return 0;}}"
            f"public static int {k}(String a,String b,Throwable e){{return 0;}}"
            for k in "vdiew") + "}",
        "PointF": """package android.graphics; public class PointF {
 public float x,y; public PointF(){} public PointF(float x,float y){set(x,y);}
 public void set(float x,float y){this.x=x;this.y=y;}
}""",
        "Paint": """package android.graphics; public class Paint {
 public enum Cap {BUTT,ROUND,SQUARE} public enum Join {MITER,ROUND,BEVEL}
}""",
        "Path": """package android.graphics; public class Path {
 public Path(){} public Path(Path other){}
 public void moveTo(float x,float y){} public void lineTo(float x,float y){} public void close(){}
}""",
        "RectF": """package android.graphics; public class RectF {
 public float left,right,top,bottom; public RectF(){}
 public RectF(float l,float t,float r,float b){left=l;right=r;top=t;bottom=b;}
 public float width(){return right-left;} public float height(){return bottom-top;}
}""",
    }.items():
        f = BUILD / (name + ".java")
        f.write_text(code, encoding="utf-8")
        files.append(f)
    return files


def run():
    BUILD.mkdir(exist_ok=True, parents=True)
    fixtures()
    pdf = "--pdf" in sys.argv
    with ZipFile(DEPS / "pdfbox-android-2.0.27.0.aar") as z:
        (BUILD / "pdfbox.jar").write_bytes(z.read("classes.jar"))
        if pdf:
            for member in z.namelist():
                if member.startswith("assets/"):
                    z.extract(member, BUILD)
    stubs = pdf_stubs() if pdf else []
    java = Path(os.environ["JAVA_HOME"]) / "bin"
    cp = os.pathsep.join(os.path.relpath(BUILD / f) for f in ("out", "pdfbox.jar", "json.jar"))
    files = sorted((HERE / "src/cn/synclisten/player").glob("Study*.java"))
    subprocess.run([java / "javac", "-J-Duser.language=en", "-source", "8", "-target", "8",
                    "-Xlint:-options", "-encoding", "utf8", "-classpath", cp, "-d", BUILD / "out",
                    *files, HERE / "tests/study_files.java", *stubs], check=True)
    result = subprocess.run([java / "java", "-Dfile.encoding=UTF-8", "-Duser.language=en", "-classpath", cp, "cn.synclisten.player.StudyCheck",
                             *(["--pdf"] if pdf else [])], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print(result.stdout.decode("utf-8", "replace").strip())
    sys.exit(result.returncode)


if __name__ == "__main__":
    run()
