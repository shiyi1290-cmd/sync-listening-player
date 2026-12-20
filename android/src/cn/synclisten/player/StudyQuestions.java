package cn.synclisten.player;

import org.json.*;
import java.util.*;
import java.util.regex.*;

/** The shape consumed by app.js is shared with scripts/question_parser.py. */
final class StudyQuestions {
    private static final Pattern NUMBER = Pattern.compile("(?i)^(?:(?:question|q|[问問])\\s*(\\d+)|第\\s*(\\d+)\\s*题|[(（\\[]\\s*(\\d+)\\s*[)）\\]]|(\\d+)\\s*[.．、)）:：])\\s*[.．、:：]?\\s*");
    private static final Pattern OPTION = Pattern.compile("(?<!\\S)(?:[(（\\[]([A-H])[)）\\]]|([A-H])[.．)）、:：])\\s*");
    private static final Pattern SECTION = Pattern.compile("(?i)^(?:section\\s+[A-C]\\b|part\\s+(?:\\d+|I{1,3})\\b|第[一二三四五六七八九十\\d]+部分)");
    private static final Pattern GROUP = Pattern.compile("(?i)^(?:Questions\\s+\\d+\\s+(?:to|through)\\s+\\d+\\s+are\\s+based\\b|(?:Conversation|Passage|News Report|Recording)\\s+(?:\\d+|One|Two|Three|Four|Five)\\b|(?:长对话|短文|讲座)\\s*[一二三四五六七八九十\\d]+)");
    private static final Pattern HEADER = Pattern.compile("(?i)^(?:参考答案与解析|答案与解析|参考答案|答案|Answer Key|Answers|Keys|解析|Explanations?)(?:\\s*[:：]\\s*|\\s+|$)");
    private static final Pattern RANGE = Pattern.compile("(?i)(\\d+)\\s*[-~～–—]\\s*(\\d+)\\s*[:：]?\\s*([A-Z](?:[\\s,，]*[A-Z])*)");
    private static final Pattern ENTRY = Pattern.compile("(?i)(?:Q?\\s*(\\d+)\\s*[.、:：)）]|[(（](\\d+)[)）])\\s*([A-Z])(?=$|[\\s,，;；])");
    private static final Pattern TABLE = Pattern.compile("(?im)^[ \\t]*(?:题号[：:]?\\s*)?(\\d{1,4}(?:\\s+\\d{1,4}){1,99})[ \\t]*\\n+(?:答案[：:]?\\s*)?([A-H](?:\\s+[A-H]){1,99})[ \\t]*$");
    private static final Pattern ANSWER = Pattern.compile("(?i)^[(（\\[【]?\\s*([A-Z])(?![a-z])\\s*[)）\\]】]?");
    private static final Pattern CLOCK = Pattern.compile("(?<!\\d)(?:\\d{1,4}:)?\\d{1,4}:[0-5]\\d(?:\\.\\d+)?(?!\\d)");
    private static final Pattern CUE = Pattern.compile("(?i)\\bQuestion\\s+(\\d+)\\b|第\\s*(\\d+)\\s*题|[問问]\\s*(\\d+)\\b|(?<!\\d)(\\d+)\\s*番");
    private static final Pattern QUOTE = Pattern.compile("[\"“「『‘]([^\"”」』’\\n]+)[\"”」』’]");
    private static final Map<String,String> LABELS = new LinkedHashMap<>();
    private static final Pattern TAG;
    static {
        labels("answer_detail", "答案详解");
        labels("answer", "正确答案|参考答案|答案|Answer|Ans");
        labels("translation", "题干翻译|中文翻译|翻译|Translation");
        labels("stem", "题干|Question Stem");
        labels("analysis", "解析|详解|说明|Explanation|Analysis");
        labels("location", "原文定位|定位句|定位|Evidence|Location");
        labels("signal", "信号词|信号|Signal");
        labels("paraphrase", "同义替换|替换|Paraphrase");
        labels("distractors", "排除|干扰项|Distractors");
        String names = String.join("|", LABELS.keySet());
        TAG = Pattern.compile("(?i)【\\s*(" + names + ")\\s*[:：]?\\s*】\\s*[:：]?|(?<![a-z])(" + names + ")\\s*[:：]");
    }
    private static void labels(String key, String names) {
        for (String name : names.split("\\|")) LABELS.put(name.toLowerCase(Locale.ROOT), key);
    }
    private static String first(Matcher m) {
        for (int i = 1; i <= m.groupCount(); i++) if (m.group(i) != null) return m.group(i);
        return "";
    }
    private static String clean(Object text) {
        if (!(text instanceof String)) return "";
        String s = ((String) text).replace("**", "").replace("__", "").trim();
        for (int i = 0; i < 8; i++) s = s.replace((char)('Ａ'+i), (char)('A'+i));
        return s;
    }
    private static IllegalArgumentException error(String message) { return new IllegalArgumentException(message); }
    private static int number(Object raw) {
        String s = String.valueOf(raw).trim();
        if (!s.matches("\\d{1,8}") || Integer.parseInt(s) <= 0) throw error("请使用有效的正整数题号");
        return Integer.parseInt(s);
    }
    private final TreeMap<Integer,JSONObject> items = new TreeMap<>();

    private JSONObject add(int n, String section, String group) throws Exception {
        if (items.containsKey(n)) throw error("发现重复的第 " + n + " 题");
        JSONObject q = new JSONObject().put("section", section).put("group", group).put("stem", "")
                .put("options", new JSONObject()).put("answer", "").put("explanation", new JSONObject())
                .put("evidence_seg_id", JSONObject.NULL).put("evidence_time", JSONObject.NULL);
        items.put(n, q);
        return q;
    }
    private static void append(JSONObject obj, String key, String s) throws Exception {
        if (!s.trim().isEmpty()) obj.put(key, (obj.optString(key) + " " + s.trim()).trim());
    }
    private static void answer(JSONObject q, String letter) throws Exception {
        String value = letter.toUpperCase(Locale.ROOT);
        if (!q.optString("answer").isEmpty() && !q.optString("answer").equals(value)) throw error("同一道题的答案有冲突");
        q.put("answer", value);
    }
    private static String explain(JSONObject q, String field, String body) throws Exception {
        body = body.trim();
        if (field.equals("answer")) {
            if (body.isEmpty()) return field;
            Matcher m = ANSWER.matcher(body);
            if (m.find()) {
                answer(q, m.group(1));
                body = body.substring(m.end()).replaceFirst("^[ .。:：,，;；\\-–—]+", "");
            }
            field = "analysis";
        }
        append(q.getJSONObject("explanation"), field, body);
        return field;
    }

    private static void option(JSONObject q, String key, String value) throws Exception {
        JSONObject options = q.getJSONObject("options");
        if (!key.matches("[A-H]")) throw error("选项应使用 A 至 H");
        if (options.has(key)) throw error("同一道题出现重复选项 " + key);
        options.put(key, value);
    }

    // Android's JSONObject silently keeps the last duplicate key. Detect it before parsing so
    // that importing a second question or choice never silently replaces the first one.
    private static void uniqueKeys(String text) throws Exception {
        ArrayDeque<Set<String>> fields = new ArrayDeque<>();
        for (int i = 0; i < text.length(); i++) {
            char ch = text.charAt(i);
            if (ch == '{') fields.push(new HashSet<String>());
            else if (ch == '}' && !fields.isEmpty()) fields.pop();
            else if (ch == '"') {
                int start = i;
                while (++i < text.length() && text.charAt(i) != '"') if (text.charAt(i) == '\\') i++;
                int j = i + 1;
                while (j < text.length() && Character.isWhitespace(text.charAt(j))) j++;
                if (j < text.length() && text.charAt(j) == ':' && !fields.isEmpty()) {
                    String key = (String) new JSONTokener(text.substring(start, i+1)).nextValue();
                    if (!fields.peek().add(key)) throw error("题目 JSON 中有重复的题号、选项或字段：" + key);
                }
            }
        }
    }
    private void json(String text) throws Exception {
        uniqueKeys(text);
        JSONTokener tokener = new JSONTokener(text);
        Object data = tokener.nextValue();
        if (tokener.nextClean() != 0) throw error("题目 JSON 末尾含有多余内容");
        if (data instanceof JSONObject && ((JSONObject)data).has("questions")) data = ((JSONObject)data).get("questions");
        if (data instanceof JSONArray) {
            JSONArray list = (JSONArray) data;
            for (int i = 0; i < list.length(); i++) {
                JSONObject q = list.getJSONObject(i);
                int n = i + 1;
                for (String key : new String[]{"number", "num", "question_num", "id", "no"}) {
                    if (q.has(key)) { n = number(q.get(key)); break; }
                }
                jsonItem(n, q);
            }
        } else if (data instanceof JSONObject) {
            JSONObject obj = (JSONObject) data;
            for (Iterator<String> it = obj.keys(); it.hasNext();) {
                String key = it.next();
                jsonItem(number(key), obj.getJSONObject(key));
            }
        } else throw error("题目 JSON 需要提供题目数组或题号对象");
    }

    private void jsonItem(int n, JSONObject raw) throws Exception {
        JSONObject q = add(n, clean(raw.opt("section")), clean(raw.opt("group")));
        q.put("stem", clean(raw.opt("stem")));
        Object choices = raw.opt("options");
        if (choices instanceof JSONArray) {
            JSONArray list = (JSONArray) choices;
            for (int i = 0; i < list.length(); i++) {
                String s = clean(list.get(i));
                Matcher prefix = OPTION.matcher(s);
                if (prefix.lookingAt()) option(q, first(prefix), s.substring(prefix.end()).trim());
                else option(q, String.valueOf((char)('A'+i)), s);
            }
        } else if (choices instanceof JSONObject) {
            JSONObject obj = (JSONObject) choices;
            for (Iterator<String> it = obj.keys(); it.hasNext();) {
                String k = it.next(), key = clean(k).toUpperCase(Locale.ROOT), s = clean(obj.get(k));
                Matcher prefix = OPTION.matcher(s);
                if (prefix.lookingAt()) {
                    if (!first(prefix).equals(key)) throw error("第 " + n + " 题选项与标记不一致");
                    s = s.substring(prefix.end()).trim();
                }
                option(q, key, s);
            }
        } else throw error("第 " + n + " 题缺少选项");
        String letter = clean(raw.opt("answer"));
        if (!letter.isEmpty()) {
            Matcher a = ANSWER.matcher(letter);
            if (!a.find()) throw error("第 " + n + " 题答案无效");
            answer(q, a.group(1));
        }
        Object exp = raw.opt("explanation");
        if (exp instanceof String) q.getJSONObject("explanation").put("analysis", clean(exp));
        if (exp instanceof JSONObject) for (String key : LABELS.values()) {
            String s = clean(((JSONObject)exp).opt(key));
            if (!key.equals("answer") && !s.isEmpty()) q.getJSONObject("explanation").put(key, s);
        }
        if (raw.opt("evidence_seg_id") instanceof Number) q.put("evidence_seg_id", raw.getInt("evidence_seg_id"));
        Object time = raw.opt("evidence_time");
        if (time != null && time != JSONObject.NULL && !time.equals("")) {
            double t = time instanceof Number ? ((Number)time).doubleValue() :
                    CLOCK.matcher(clean(time)).matches() ? StudyFiles.time(clean(time)) : -1;
            if (!Double.isFinite(t) || t < 0) throw error("第 " + n + " 题定位时间无效");
            q.put("evidence_time", t);
        }
    }

    private JSONObject key(String line) throws Exception {
        if (line.isEmpty() || items.isEmpty()) return null;
        for (Pattern pattern : new Pattern[]{RANGE, ENTRY}) {
            Matcher m = pattern.matcher(line);
            if (!m.replaceAll("").matches("[ ,，;；\\t]*")) continue;
            m.reset();
            JSONObject last = null;
            boolean unknown = false;
            while (m.find()) {
                int n = number(first(m));
                String letters = m.group(3).replaceAll("[\\s,，]", "");
                if (pattern == RANGE && number(m.group(2)) - n + 1 != letters.length()) throw error("答案数量与题号范围不一致");
                for (int i = 0; i < letters.length(); i++) {
                    JSONObject q = items.get(n+i);
                    if (q == null) { unknown = true; continue; }
                    answer(q, letters.substring(i,i+1));
                    last = q;
                }
            }
            if (unknown && last != null) throw error("集中答案中存在未导入的题号");
            return last;
        }
        return null;
    }

    private static String tables(String text) {
        Matcher m = TABLE.matcher(text);
        StringBuffer out = new StringBuffer();
        while (m.find()) {
            String[] nums = m.group(1).split("\\s+"), values = m.group(2).split("\\s+");
            if (nums.length != values.length) continue;
            StringBuilder row = new StringBuilder();
            for (int i = 0; i < nums.length; i++) row.append(nums[i]).append('.').append(values[i]).append(' ');
            m.appendReplacement(out, row.toString().trim());
        }
        m.appendTail(out);
        return out.toString();
    }

    private void plain(String text) throws Exception {
        String section = "", group = "", option = "", field = "";
        JSONObject q = null;
        int repeated = 0, labels = 0;
        boolean inKeys = false;
        for (String raw : tables(text).split("\n")) {
            String line = clean(raw).replaceFirst("^[-*+•]\\s*", "");
            boolean heading = line.startsWith("#");
            line = line.replaceAll("^#+|#+$", "").trim();
            if (line.isEmpty() || line.equals("---")) continue;
            String body = line.replaceAll("^【|】$", "");
            Matcher header = HEADER.matcher(body);
            if (header.find() && (heading || q == null || !TAG.matcher(line).matches())) {
                String rest = body.substring(header.end()).trim();
                JSONObject last = key(rest);
                if (rest.isEmpty() || last != null) {
                    q = last; field = "analysis"; inKeys = true; repeated = 0; continue;
                }
            }
            boolean sec = SECTION.matcher(line).find();
            if (sec || GROUP.matcher(line).find() || (heading && !TAG.matcher(line).lookingAt() && !NUMBER.matcher(line).find())) {
                if (sec || (heading && !raw.trim().startsWith("##"))) { section = line; group = ""; }
                else group = line;
                q = null; inKeys = false; repeated = 0; continue;
            }
            JSONObject last = key(line);
            if (last != null) { q = last; field = "analysis"; repeated = 0; continue; }
            Matcher num = NUMBER.matcher(line);
            if (num.find()) {
                int n = number(first(num));
                line = line.substring(num.end()).trim();
                option = ""; field = ""; labels = 0;
                repeated = items.containsKey(n) && !inKeys ? n : 0;
                if (inKeys || items.containsKey(n)) { q = items.get(n); field = "answer"; }
                else q = add(n, section, group);
            }
            if (q == null) continue;
            Matcher tag = TAG.matcher(line);
            boolean found = tag.find();
            body = found ? line.substring(0, tag.start()) : line;
            Matcher marker = OPTION.matcher(body);
            if (repeated > 0) {
                while (marker.find()) labels++;
                if (labels >= 2) throw error("发现重复的第 " + repeated + " 题，请检查题号");
                if (found) repeated = 0;
                marker.reset();
            }
            if (!field.isEmpty()) field = explain(q, field, body);
            else {
                int at = 0;
                while (marker.find()) {
                    append(option.isEmpty() ? q : q.getJSONObject("options"), option.isEmpty() ? "stem" : option, body.substring(at, marker.start()));
                    option = first(marker);
                    option(q, option, "");
                    at = marker.end();
                }
                append(option.isEmpty() ? q : q.getJSONObject("options"), option.isEmpty() ? "stem" : option, body.substring(at));
            }
            while (found) {
                String name = LABELS.get(first(tag).toLowerCase(Locale.ROOT));
                int at = tag.end();
                found = tag.find();
                field = explain(q, name, line.substring(at, found ? tag.start() : line.length()));
            }
        }
    }

    static JSONObject parse(String text, JSONArray rows, double duration) throws Exception {
        StudyQuestions parser = new StudyQuestions();
        String s = text.replace("\ufeff", "").replace("\r\n", "\n").replace('\r', '\n').trim();
        boolean json = s.startsWith("{") || Pattern.compile("^\\[\\s*(?:\\{|\\])").matcher(s).find();
        if (json) parser.json(s); else parser.plain(s);
        JSONObject valid = new JSONObject();
        for (Map.Entry<Integer,JSONObject> item : parser.items.entrySet()) {
            JSONObject q = item.getValue(), options = q.getJSONObject("options");
            String answer = q.optString("answer");
            if (!json && options.length() == 0 && answer.isEmpty()) continue;
            if (!options.has("A") || !options.has("B")) throw error("第 " + item.getKey() + " 题至少需要 A、B 两个选项");
            for (Iterator<String> k = options.keys(); k.hasNext();)
                if (options.getString(k.next()).trim().isEmpty()) throw error("第 " + item.getKey() + " 题有空选项");
            if (!answer.isEmpty() && !options.has(answer)) throw error("第 " + item.getKey() + " 题的答案不在选项中");
            valid.put(String.valueOf(item.getKey()), q);
        }
        if (valid.length() == 0) throw error("未识别到选择题，请检查题号和选项标记");
        link(valid, rows, duration);
        return valid;
    }

    private static final class Features {
        final String compact;
        final Set<String> words;
        Features(String s) {
            List<String> tokens = StudyFiles.tokens(s);
            compact = String.join("", tokens);
            words = new HashSet<>(tokens);
        }
        double score(Features other) {
            if (compact.isEmpty() || other.compact.isEmpty()) return 0;
            int a = compact.length(), b = other.compact.length();
            if (other.compact.contains(compact) || (b >= 8 && compact.contains(other.compact)))
                return .8 + .2 * Math.min(a,b) / Math.max(a,b);
            int matches = 0;
            for (String token : words) if (other.words.contains(token)) matches++;
            return (double) matches / (words.size() + other.words.size() - matches);
        }
    }
    private static double start(JSONObject r) { return r.optDouble("speech_start", r.optDouble("start", 0)); }

    private static void link(JSONObject items, JSONArray rows, double duration) throws Exception {
        Set<Integer> assigned = new HashSet<>();
        Map<Integer,JSONObject> byId = new HashMap<>();
        Map<JSONObject,Features> passage = new LinkedHashMap<>();
        double limit = 0;
        for (int i = 0; i < rows.length(); i++) {
            JSONObject r = rows.getJSONObject(i);
            limit = Math.max(limit, r.optDouble("end", 0));
            if (!r.isNull("id")) byId.put(r.getInt("id"), r);
            if (!r.isNull("question_num")) assigned.add(r.getInt("question_num"));
            if (!"direction".equals(r.optString("kind"))) passage.put(r, new Features(r.optString("en")));
        }
        if (duration > 0) limit = duration;
        for (JSONObject r : passage.keySet()) {
            if (!r.isNull("question_num")) continue;
            Matcher cue = CUE.matcher(r.optString("en"));
            if (cue.find() && items.has(first(cue))) {
                int n = number(first(cue));
                if (assigned.add(n)) r.put("question_num", n);
            }
        }
        for (Iterator<String> it = items.keys(); it.hasNext();) {
            String key = it.next();
            int n = Integer.parseInt(key);
            JSONObject q = items.getJSONObject(key);
            JSONObject seg = q.isNull("evidence_seg_id") ? null : byId.get(q.getInt("evidence_seg_id"));
            String location = q.getJSONObject("explanation").optString("location");
            double time = q.optDouble("evidence_time", -1);
            Matcher clock = CLOCK.matcher(location);
            if (seg == null && time < 0 && clock.find()) time = StudyFiles.time(clock.group());
            if (limit > 0 && time >= limit) throw error("第 " + key + " 题的定位时间超出音频时长");
            Features stem = new Features(q.optString("stem"));
            List<Features> snippets = new ArrayList<>();
            if (!location.isEmpty()) {
                snippets.add(new Features(location));
                Matcher quote = QUOTE.matcher(location);
                while (quote.find()) snippets.add(new Features(first(quote)));
            }
            double highest = .71999, best = .47999, gap = Double.MAX_VALUE;
            JSONObject spoken = null, match = null;
            for (Map.Entry<JSONObject,Features> e : passage.entrySet()) {
                JSONObject r = e.getKey();
                if (!assigned.contains(n) && r.isNull("question_num") && stem.compact.length() >= 10) {
                    double score = stem.score(e.getValue());
                    if (score > highest) { spoken = r; highest = score; }
                }
                if (seg != null) continue;
                if (time >= 0) {
                    double d = Math.abs(time - start(r));
                    if (start(r) <= time && time <= r.optDouble("end")) d -= limit + 1;
                    if (d < gap) { gap = d; match = r; }
                } else for (Features snippet : snippets) {
                    if (snippet.compact.length() < 8 && snippet.words.size() < 3) continue;
                    double score = snippet.score(e.getValue());
                    if (score > best) { best = score; match = r; }
                }
            }
            if (spoken != null) { spoken.put("question_num", n); assigned.add(n); }
            if (seg == null) seg = match;
            q.put("evidence_seg_id", seg == null ? JSONObject.NULL : seg.get("id"));
            if (time < 0 && seg != null) time = start(seg);
            q.put("evidence_time", time >= 0 ? time : JSONObject.NULL);
        }
    }
}
