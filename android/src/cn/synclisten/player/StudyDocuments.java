package cn.synclisten.player;

import com.tom_roush.pdfbox.pdmodel.PDDocument;
import com.tom_roush.pdfbox.pdmodel.encryption.InvalidPasswordException;
import com.tom_roush.pdfbox.text.PDFTextStripper;

import java.io.*;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.*;
import java.nio.file.Files;
import java.util.*;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.Attributes;
import org.xml.sax.InputSource;
import org.xml.sax.helpers.DefaultHandler;

/** Local text extraction; no Office installation, network or temporary plaintext needed. */
final class StudyDocuments {
    private static final int MAX = 20 * 1024 * 1024;

    static String read(File file) throws Exception {
        if (file.length() == 0 || file.length() > MAX) throw new IOException("文档为空或超过 20 MB");
        String name = file.getName().toLowerCase(Locale.ROOT);
        String text;
        try {
            if (name.endsWith(".docx")) text = new WordXml().read(file);
            else if (name.endsWith(".doc")) text = new WordBinary(Files.readAllBytes(file.toPath())).read();
            else if (name.endsWith(".pdf")) text = pdf(file);
            else text = decode(Files.readAllBytes(file.toPath()));
        } catch (InvalidPasswordException e) {
            throw new IOException("PDF 已加密，请解除密码保护后重试");
        } catch (IOException e) {
            throw e;
        } catch (Exception e) {
            throw new IOException("文档格式有误，请另存为 DOCX 或 TXT 后重试", e);
        }
        text = text.replace("\ufeff", "").replace("\u00ad", "").replace("\u200b", "")
                .replace('\u00a0', ' ').replace("\r\n", "\n").replace('\r', '\n').trim();
        if (text.isEmpty()) throw new IOException("未读到文字。扫描件请先做文字识别（OCR）");
        if (text.length() > MAX || text.getBytes(StandardCharsets.UTF_8).length > MAX)
            throw new IOException("提取的文字超过 20 MB，请拆分后导入");
        return text;
    }

    private static String decode(byte[] b) throws Exception {
        if (b.length >= 2 && ((b[0] == -1 && b[1] == -2) || (b[0] == -2 && b[1] == -1)))
            return new String(b, StandardCharsets.UTF_16);
        for (int i = 0; i < Math.min(b.length, 256); i++) {
            if (b[i] == 0) return new String(b, (i & 1) == 1 ? StandardCharsets.UTF_16LE : StandardCharsets.UTF_16BE);
        }
        try {
            return StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(b)).toString();
        } catch (CharacterCodingException e) {
            return Charset.forName("GB18030").newDecoder().decode(ByteBuffer.wrap(b)).toString();
        }
    }

    private static String pdf(File file) throws Exception {
        try (PDDocument doc = PDDocument.load(file)) {
            if (doc.isEncrypted()) throw new IOException("请先解除 PDF 密码保护");
            if (doc.getNumberOfPages() > 300) throw new IOException("PDF 超过 300 页，请单独导出需要的页面");
            PDFTextStripper stripper = new PDFTextStripper();
            StringWriter out = new StringWriter() {
                @Override public void write(String s, int start, int count) {
                    if (getBuffer().length() + count > MAX) throw new IllegalArgumentException("PDF 正文过长");
                    super.write(s, start, count);
                }
            };
            stripper.writeText(doc, out);
            String text = out.toString();
            for (int i = 0; i < text.length(); i++) if (Character.isLetter(text.charAt(i))) return text;
            throw new IOException("PDF 没有可读文字。扫描件请先做文字识别（OCR）");
        }
    }

    /** Read document order (including table cells) and Word's automatic question numbers. */
    private static final class WordXml extends DefaultHandler {
        final Map<String, String> levels = new HashMap<>(), definitions = new HashMap<>(),
                styles = new HashMap<>();
        final Map<String, Integer> starts = new HashMap<>(), counters = new HashMap<>();
        final StringBuilder out = new StringBuilder(), line = new StringBuilder();
        String part, abstractId, num, level, style, listId, listLevel;
        boolean inText;

        String read(File file) throws Exception {
            try (ZipFile zip = new ZipFile(file)) {
                for (String key : new String[]{"numbering", "styles", "document"}) {
                    ZipEntry entry = zip.getEntry("word/" + key + ".xml");
                    if (entry == null) continue;
                    if (entry.getSize() > MAX) throw new IOException("Word 正文解压后超过 20 MB");
                    ByteArrayOutputStream bytes = new ByteArrayOutputStream();
                    try (InputStream in = zip.getInputStream(entry)) {
                        byte[] buf = new byte[16384];
                        for (int n; (n = in.read(buf)) != -1; ) {
                            if (bytes.size() + n > MAX) throw new IOException("Word 正文解压后超过 20 MB");
                            bytes.write(buf, 0, n);
                        }
                    }
                    String xml = decode(bytes.toByteArray()).replace("\ufeff", "");
                    if (xml.contains("<!DOCTYPE")) throw new IOException("Word 文档包含不支持的 XML 声明");
                    part = key;
                    SAXParserFactory factory = SAXParserFactory.newInstance();
                    factory.setNamespaceAware(true);
                    factory.newSAXParser().parse(new InputSource(new StringReader(xml)), this);
                }
            }
            return out.toString();
        }

        private static String value(Attributes a, String key) {
            for (int i = 0; i < a.getLength(); i++) if (key.equals(a.getLocalName(i))) return a.getValue(i);
            return "";
        }

        @Override public void startElement(String uri, String name, String q, Attributes a) {
            String v = value(a, "val");
            if ("numbering".equals(part)) {
                switch (name) {
                    case "abstractNum": abstractId = value(a, "abstractNumId"); break;
                    case "num": num = value(a, "numId"); break;
                    case "lvl": case "lvlOverride": level = value(a, "ilvl"); break;
                    case "numFmt": levels.put(abstractId + ":" + level, v); break;
                    case "start": starts.put("a" + abstractId + ":" + level, Integer.parseInt(v)); break;
                    case "startOverride": starts.put("n" + num + ":" + level, Integer.parseInt(v)); break;
                    case "abstractNumId": definitions.put(num, v); break;
                }
                return;
            }
            switch (name) {
                case "style": case "p":
                    line.setLength(0); style = value(a, "styleId"); listId = ""; listLevel = "0"; break;
                case "pStyle": style = v; break;
                case "numId": listId = v; break;
                case "ilvl": listLevel = v; break;
                case "t": inText = true; break;
                case "br": case "cr": line.append('\n'); break;
                case "tab": line.append('\t'); break;
                case "noBreakHyphen": line.append('-'); break;
            }
        }

        @Override public void characters(char[] ch, int start, int n) {
            if (inText) line.append(ch, start, n);
        }

        private String number() {
            String key = listId.isEmpty() ? styles.get(style) : listId + ":" + listLevel;
            if (key == null) return "";
            String[] parts = key.split(":");
            String abs = definitions.get(parts[0]) + ":" + parts[1];
            String fmt = levels.get(abs);
            if (fmt == null) return "";
            int n = counters.getOrDefault(key, starts.getOrDefault("n" + key, starts.getOrDefault("a" + abs, 1)));
            counters.put(key, n + 1);
            for (int i = Integer.parseInt(parts[1]) + 1; i <= 8; i++) counters.remove(parts[0] + ":" + i);
            if (fmt.endsWith("Letter") && n > 0 && n <= 26) return (char) ('A' - 1 + n) + ") ";
            return fmt.startsWith("decimal") ? n + ". " : "";
        }

        @Override public void endElement(String uri, String name, String q) {
            if ("t".equals(name)) inText = false;
            if ("style".equals(name) && !listId.isEmpty()) styles.put(style, listId + ":" + listLevel);
            if ("p".equals(name) && "document".equals(part)) {
                String s = line.toString().trim();
                if (!s.isEmpty()) out.append(number()).append(s);
                out.append('\n');
            }
        }
    }

    /** MS-CFB streams and the Word 97–2003 CLX piece table. Never read macros or attachments. */
    private static final class WordBinary {
        final ByteBuffer file;
        final int sector, count;
        final int[] fat;
        final Map<String, int[]> entries = new HashMap<>();
        ByteBuffer mini;
        int[] miniFat;

        static ByteBuffer le(byte[] bytes) { return ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN); }
        static IOException invalid() { return new IOException("DOC 结构无效，请用 Word 另存为 DOCX 后重试"); }

        WordBinary(byte[] bytes) throws Exception {
            file = le(bytes);
            if (bytes.length < 512 || file.getLong(0) != 0xe11ab1a1e011cfd0L) throw invalid();
            sector = 1 << file.getShort(30);
            if (sector != 512 && sector != 4096) throw invalid();
            count = bytes.length / sector - 1;
            fat = new int[count];
            int[] ids = new int[file.getInt(44) > 0 && file.getInt(44) <= count ? file.getInt(44) : 0];
            int at = 76, left = 109, next = file.getInt(68);
            for (int i = 0; i < ids.length; i++) {
                if (left == 0) {
                    at = offset(next);
                    next = file.getInt(at + sector - 4);
                    left = sector / 4 - 1;
                }
                ids[i] = file.getInt(at);
                at += 4; left--;
            }
            if ((long) ids.length * (sector / 4) < count) throw invalid();
            for (int i = 0; i < count; i++)
                fat[i] = file.getInt(offset(ids[i / (sector / 4)]) + (i * 4 % sector));
            ByteBuffer dir = chain(file, fat, file.getInt(48), sector, -1);
            for (int d = 0; d + 128 <= dir.limit(); d += 128) {
                int n = dir.getShort(d + 64);
                if (n < 2 || n > 64) continue;
                String name = new String(dir.array(), d, n - 2, StandardCharsets.UTF_16LE);
                entries.put(name, new int[]{dir.getInt(d + 116), dir.getInt(d + 120)});
            }
        }

        int offset(int id) throws Exception {
            if (id < 0 || id >= count) throw invalid();
            return (1 + id) * sector;
        }

        ByteBuffer chain(ByteBuffer source, int[] table, int id, int block, int size) throws Exception {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            BitSet used = new BitSet();
            while (id != -2 && (size < 0 || out.size() < size)) {
                if (id < 0 || id >= table.length || used.get(id)) throw invalid();
                used.set(id);
                int start = source == file ? offset(id) : id * block;
                int bytes = size < 0 ? block : Math.min(block, size - out.size());
                if (start + bytes > source.limit() || out.size() + bytes > MAX) throw invalid();
                out.write(source.array(), start, bytes);
                id = table[id];
            }
            if (size >= 0 && out.size() != size) throw invalid();
            return le(out.toByteArray());
        }

        ByteBuffer stream(String name) throws Exception {
            int[] e = entries.get(name);
            if (e == null || e[1] <= 0 || e[1] > MAX) throw invalid();
            if (e[1] >= 4096) return chain(file, fat, e[0], sector, e[1]);
            if (mini == null) {
                int[] root = entries.get("Root Entry");
                if (root == null || root[1] <= 0 || root[1] > MAX) throw invalid();
                mini = chain(file, fat, root[0], sector, root[1]);
                ByteBuffer t = chain(file, fat, file.getInt(60), sector, -1);
                miniFat = new int[Math.min(t.limit() / 4, (mini.limit() + 63) / 64)];
                t.asIntBuffer().get(miniFat);
            }
            return chain(mini, miniFat, e[0], 64, e[1]);
        }

        String read() throws Exception {
            if (entries.containsKey("EncryptedPackage")) throw new IOException("请先解除 Word 密码保护");
            ByteBuffer word = stream("WordDocument");
            if ((word.getShort(0) & 0xffff) != 0xa5ec) throw invalid();
            int flags = word.getShort(10);
            if ((flags & 0x100) != 0) throw new IOException("请先解除 Word 密码保护");
            ByteBuffer table = stream((flags & 0x200) != 0 ? "1Table" : "0Table");
            int length = word.getInt(0x4c), p = word.getInt(0x1a2), size = word.getInt(0x1a6);
            if (p < 0 || size < 5 || size > table.limit() - p || length < 1 || length > word.limit()) throw invalid();
            int limit = p + size;
            while (table.get(p) == 1) p += 3 + (table.getShort(p + 1) & 0xffff);
            int lcb = table.getInt(p + 1);
            if (table.get(p) != 2 || lcb < 4 || lcb > limit - p - 5 || (lcb - 4) % 12 != 0) throw invalid();
            int n = (lcb - 4) / 12, pos = 0;
            StringBuilder text = new StringBuilder();
            p += 5;
            for (int i = 0; i < n && pos < length; i++) {
                int end = Math.min(length, table.getInt(p + 4 * (i + 1)));
                int fc = table.getInt(p + 4 * (n + 1) + 8 * i + 2);
                boolean packed = (fc & 0x40000000) != 0;
                int start = (fc & 0x3fffffff) / (packed ? 2 : 1);
                int len = (end - pos) * (packed ? 1 : 2);
                if (end <= pos || start > word.limit() - len) throw invalid();
                text.append(new String(word.array(), start, len, packed ? Charset.forName("windows-1252") : StandardCharsets.UTF_16LE));
                pos = end;
            }
            if (pos != length) throw invalid();
            return text.toString().replaceAll("\\x13[^\\x13-\\x15]*[\\x14\\x15]", "")
                    .replaceAll("[\\x07\\x0b-\\x0d]", "\n").replaceAll("[\\x00-\\x06\\x08\\x0e-\\x1f]", "");
        }
    }
}
