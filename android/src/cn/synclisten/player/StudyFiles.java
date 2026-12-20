package cn.synclisten.player;

import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.text.Normalizer;
import java.util.*;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Mobile equivalent of the desktop's document, subtitle and question import contracts. */
final class StudyFiles {
    private static final String STAMP = "((?:\\d{1,4}:)?\\d{1,2}:[0-5]\\d(?:[.,]\\d{1,3})?)";
    private static final Pattern TIMELINE = Pattern.compile("^\\s*" + STAMP + "\\s*-->\\s*" + STAMP + "(?:\\s.*)?$");
    private static final Pattern END = Pattern.compile("(?:[。！？!?]+|\\.+(?=\\s|$|[\"'”’）)]))[\"'”’」』）)\\]]*");
    private static final Pattern ABBR = Pattern.compile("(?i)\\b(?:mr|mrs|ms|dr|prof|sr|mme|m|st|e\\.g|i\\.e|question\\s+\\d{1,2})\\.$");
    private static final String EAST = "\\u3400-\\u9fffぁ-ヿ가-힣";
    private static final Pattern TOKEN = Pattern.compile("[" + EAST + "]|[\\p{L}\\p{M}\\p{N}&&[^" + EAST + "]]+");

    static String read(File file) throws Exception { return StudyDocuments.read(file); }
    static JSONObject questions(String text, JSONArray segments) throws Exception {
        return questions(text, segments, 0);
    }
    static JSONObject questions(String text, JSONArray segments, double duration) throws Exception {
        return StudyQuestions.parse(text, segments, duration);
    }
    static double time(String s) {
        double t = 0;
        for (String p : s.replace(',', '.').split(":")) t = 60 * t + Double.parseDouble(p);
        return t;
    }
    private static String clean(String text) {
        return text.replace("\ufeff", "").replace("\r\n", "\n").replace('\r', '\n').trim();
    }
    private static String unescape(String text) {
        return text.replaceAll("<[^>\\n]*>", "").replace("&lt;", "<").replace("&gt;", ">")
                .replace("&nbsp;", " ").replace("&quot;", "\"").replace("&#39;", "'").replace("&amp;", "&").trim();
    }
    private static String script(String line) {
        int han = 0, latin = 0;
        for (int i = 0; i < line.length(); i++) {
            char ch = line.charAt(i);
            if (ch >= 'ぁ' && ch <= 'ヿ') return "ja";
            if (ch >= '가' && ch <= '힣') return "ko";
            if (ch >= '\u0400' && ch <= '\u04ff') return "ru";
            if (ch >= '\u3400' && ch <= '\u9fff') han++;
            if ((ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z')) latin++;
        }
        if (han > 0 && (latin <= 3 || han * 3 >= latin)) return "zh";
        return latin > 0 ? "latin" : "";
    }
    private static String family(String code) {
        return ("en".equals(code) || "fr".equals(code) || "de".equals(code) || "es".equals(code)) ? "latin" : code;
    }
    private static String append(String a, String b) {
        if (a.isEmpty() || b.isEmpty()) return a + b;
        String lang = script(b);
        return a + (("ja".equals(lang) || "zh".equals(lang)) ? "" : " ") + b;
    }
    /** CET recordings can repeat a Chinese announcement, with punctuation, on the second line. */
    private static boolean repeatedAnnouncement(List<String> lines) {
        if (lines.size() != 2 || !"zh".equals(script(lines.get(0))) || !"zh".equals(script(lines.get(1)))) return false;
        String a = String.join("", tokens(lines.get(0))), b = String.join("", tokens(lines.get(1)));
        if (a.length() < 3 || a.length() * 2 < b.length() || a.length() > b.length()) return false;
        int i = 0;
        for (int j = 0; i < a.length() && j < b.length(); j++) if (a.charAt(i) == b.charAt(j)) i++;
        return i == a.length();
    }

    /** Split a genuine script change, not an English line wrap. */
    private static String[] pair(List<String> lines, String source, String target) {
        String first = "", second = "", a = "", b = "";
        for (String line : lines) {
            String lang = script(line);
            if (a.isEmpty()) a = lang;
            if (b.isEmpty() && !lang.isEmpty() && !lang.equals(a)) b = lang;
            if (b.isEmpty()) first = append(first, line);
            else if (lang.isEmpty() || lang.equals(b)) second = append(second, line);
            else return new String[]{String.join(" ", lines), ""};
        }
        if (!b.isEmpty() && (b.equals(family(source)) || (!a.equals(family(source)) && a.equals(family(target)))))
            return new String[]{second, first};
        return new String[]{first, second};
    }

    static JSONArray subtitles(String text) throws Exception { return subtitles(text, "auto", "zh"); }
    static JSONArray subtitles(String text, String source, String target) throws Exception {
        JSONArray result = new JSONArray();
        if (text == null || !text.contains("-->")) return result;
        List<JSONObject> rows = new ArrayList<>();
        for (String block : clean(text).split("\\n[ \\t]*\\n+")) {
            String[] lines = block.trim().split("\n");
            if (lines[0].matches("^(NOTE|STYLE|REGION)(\\s.*)?$")) continue;
            for (int i = 0; i < Math.min(lines.length, 2); i++) {
                Matcher match = TIMELINE.matcher(lines[i]);
                if (!match.matches()) continue;
                double start = time(match.group(1)), end = time(match.group(2));
                List<String> words = new ArrayList<>();
                for (int j = i+1; j < lines.length; j++) {
                    String s = unescape(lines[j]);
                    if (!s.isEmpty()) words.add(s);
                }
                if (start < end && !words.isEmpty()) {
                    String[] parts = repeatedAnnouncement(words) ? words.toArray(new String[2]) : pair(words, source, target);
                    rows.add(new JSONObject().put("start", start).put("end", end)
                            .put("en", parts[0]).put("zh", parts[1]));
                }
                break;
            }
        }
        Collections.sort(rows, new Comparator<JSONObject>() {
            @Override public int compare(JSONObject a, JSONObject b) {
                return Double.compare(a.optDouble("start"), b.optDouble("start"));
            }
        });
        for (int i = 0; i < rows.size(); i++) {
            JSONObject row = rows.get(i);
            if (i > 0) {
                JSONObject prev = result.getJSONObject(result.length() - 1);
                if (prev.getDouble("start") == row.getDouble("start")) {
                    String[] parts = pair(Arrays.asList(prev.getString("en"), row.getString("en")), source, target);
                    prev.put("en", parts[0]).put("zh", append(append(prev.getString("zh"), parts[1]), row.getString("zh")));
                    prev.put("end", Math.max(prev.getDouble("end"), row.getDouble("end")));
                    continue;
                }
                prev.put("end", Math.min(prev.getDouble("end"), row.getDouble("start")));
            }
            result.put(row.put("id", result.length() + 1));
        }
        tag(result);
        return result;
    }

    static void tag(JSONArray rows) throws Exception {
        Pattern sec = Pattern.compile("(?i)^Section\\s+([A-C])\\b");
        Pattern group = Pattern.compile("(?i)^((?:Conversation|Passage|Recording|News Report)\\s+(?:One|Two|Three|Four|Five|\\d+))[.:]?$");
        Pattern q = Pattern.compile("(?i)^(?:Question\\s*|第\\s*|[问問]\\s*)(\\d{1,4})\\b");
        Pattern dir = Pattern.compile("(?i)^(?:Directions\\b|Section\\s+[A-C]\\b|College English Test\\b|Listening Comprehension\\b|" +
                "In this (?:part|section),? you will hear\\b|(?:When|After) you hear a question\\b|At the end of each\\b|" +
                "Questions\\s+\\d+\\b|Now listen\\b|Now the news\\b|Listen carefully\\b|试音|请戴上耳机|听力考试)");
        String section = "听力正文", title = "";
        for (int i = 0; i < rows.length(); i++) {
            JSONObject r = rows.getJSONObject(i);
            String value = r.optString("en").trim();
            Matcher s = sec.matcher(value), g = group.matcher(value), number = q.matcher(value);
            if (s.find()) { section = "Section " + s.group(1).toUpperCase(Locale.ROOT); title = ""; }
            boolean heading = g.matches();
            if (heading) title = g.group(1);
            boolean direction = heading || dir.matcher(value).find();
            if (direction) for (String part : value.split("(?<=[.!?。！？])\\s+")) {
                if (!dir.matcher(part).find() && !group.matcher(part).matches()) direction = false;
            }
            boolean question = number.find();
            r.put("id", i + 1).put("section", section).put("group", title)
                    .put("kind", question ? "question" : direction ? "direction" : "passage")
                    .put("question_num", question ? Integer.parseInt(number.group(1)) : JSONObject.NULL);
            if (!r.has("zh")) r.put("zh", "");
            if (!r.has("speaker")) r.put("speaker", JSONObject.NULL);
        }
    }

    private static List<String> sentences(String text) {
        List<String> out = new ArrayList<>();
        Matcher matcher = END.matcher(text);
        int pos = 0;
        while (matcher.find()) {
            String s = text.substring(pos, matcher.end()).trim();
            if (ABBR.matcher(s).find()) continue;
            if (!s.isEmpty()) out.add(s);
            pos = matcher.end();
        }
        if (pos < text.length() && !text.substring(pos).trim().isEmpty()) out.add(text.substring(pos).trim());
        return out;
    }

    static void align(JSONArray rows, String text, boolean translation) throws Exception {
        if (text == null || clean(text).isEmpty()) return;
        if (rows.length() == 0) throw new IllegalArgumentException("没有可供对齐的语音时间轴");
        JSONArray timed = subtitles(text);
        if (timed.length() > 0) {
            if (translation) attachCues(rows, timed);
            else replace(rows, timed);
            return;
        }
        List<String> lines = new ArrayList<>(), parts = new ArrayList<>();
        for (String s : clean(text).split("\n")) if (!s.trim().isEmpty()) lines.add(s.trim());
        if (translation) {
            if (lines.size() == rows.length()) parts.addAll(lines);
            else for (String line : lines) parts.addAll(sentences(line));
            distribute(rows, parts);
            return;
        }
        boolean pairs = !lines.isEmpty() && lines.size() % 2 == 0;
        for (int i = 0; pairs && i < lines.size(); i += 2)
            pairs = !pair(lines.subList(i, i+2), "auto", "zh")[1].isEmpty();
        List<String> translations = new ArrayList<>();
        for (int i = 0; i < lines.size(); i += pairs ? 2 : 1) {
            if (pairs) {
                String[] both = pair(lines.subList(i, i+2), "auto", "zh");
                parts.addAll(sentences(both[0]));
                translations.addAll(sentences(both[1]));
            } else parts.addAll(sentences(lines.get(i)));
        }
        if (parts.isEmpty()) throw new IllegalArgumentException("未找到有效的正文");
        JSONArray aligned = StudyAlignment.match(parts, rows);
        if (!translations.isEmpty()) distribute(aligned, translations);
        tag(aligned);
        replace(rows, aligned);
    }

    private static void replace(JSONArray rows, JSONArray other) throws Exception {
        while (rows.length() > 0) rows.remove(rows.length() - 1);
        for (int i = 0; i < other.length(); i++) rows.put(other.getJSONObject(i));
    }
    private static void distribute(JSONArray rows, List<String> words) throws Exception {
        int n = rows.length();
        for (int i = 0, k = 0; i < n; i++) {
            long end = ((long) (i + 1) * words.size() + n/2) / n;
            String text = "";
            while (k < end) text = append(text, words.get(k++));
            if (!text.isEmpty()) rows.getJSONObject(i).put("zh", text);
        }
    }
    private static void attachCues(JSONArray rows, JSONArray timed) throws Exception {
        int last = 0;
        for (int i = 0; i < timed.length(); i++) {
            JSONObject cue = timed.getJSONObject(i);
            double a = cue.getDouble("start"), b = cue.getDouble("end"), best = -1, distance = Double.MAX_VALUE;
            int winner = last;
            for (int j = last; j < rows.length(); j++) {
                JSONObject seg = rows.getJSONObject(j);
                double s = seg.getDouble("start"), e = seg.getDouble("end");
                double overlap = Math.max(0, Math.min(b, e) - Math.max(a, s));
                double score = overlap / Math.max(.001, b - a + e - s - overlap), gap = Math.abs(a+b-s-e);
                if (score > best || (score == best && gap < distance)) {
                    best = score; distance = gap; winner = j;
                }
                if (s > b) break;
            }
            JSONObject row = rows.getJSONObject(winner);
            String value = cue.optString("zh").isEmpty() ? cue.getString("en") : cue.getString("zh");
            row.put("zh", append(i > 0 && winner == last ? row.optString("zh") : "", value));
            last = winner;
        }
    }

    static List<String> tokens(String text) {
        String s = Normalizer.normalize(text, Normalizer.Form.NFKC).toLowerCase(Locale.ROOT)
                .replace("'", "").replace("’", "");
        List<String> tokens = new ArrayList<>();
        Matcher match = TOKEN.matcher(s);
        while (match.find()) tokens.add(match.group());
        return tokens;
    }
}
