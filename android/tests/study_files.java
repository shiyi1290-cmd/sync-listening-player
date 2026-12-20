package cn.synclisten.player;

import org.json.*;
import java.io.File;
import java.util.*;

/** Runs on the host JVM with Android's JSON API or json.org's compatible implementation. */
class StudyCheck {
    static int passed;
    static void check(boolean ok, String test) {
        if (!ok) throw new AssertionError(test);
        passed++;
    }
    static String read(String name) throws Exception {
        return StudyFiles.read(new File("android/build/docs", name));
    }
    static void reject(String key, JSONArray rows) throws Exception {
        try { StudyFiles.questions(key, rows); }
        catch (Exception e) { passed++; return; }
        throw new AssertionError("Should reject " + key);
    }
    public static void main(String[] args) throws Exception {
        JSONArray rows = StudyFiles.subtitles("\ufeffWEBVTT\n\nintro\n00:01.000 --> 00:03.000 align:start\n<i>Good</i> morning!\n早上好！\n\n2\n00:05.000 --> 00:08.500\n明天见！\nSee you tomorrow!\n");
        check(rows.length()==2 && rows.getJSONObject(0).getString("en").equals("Good morning!"), "VTT text");
        check(rows.getJSONObject(1).getDouble("end")==8.5 && rows.getJSONObject(1).getString("zh").equals("明天见！"), "VTT inverse order");
        check(StudyFiles.subtitles("Nothing here").length()==0, "plain");
        check(StudyFiles.subtitles("00:00:01,500 --> 00:00:04,000\nHello\nmom.").getJSONObject(0).getString("en").equals("Hello mom."), "wrap");
        check(read("gb.txt").equals("译文") && read("utf16.txt").equals("原文"), "GB18030 and UTF16");
        StudyFiles.align(rows,"00:00:04,000 --> 00:00:08,000\n改天见！",true);
        check(rows.getJSONObject(1).getString("zh").equals("改天见！"), "translation overlap");
        StudyFiles.align(rows,"Good morning!\n大家早！\nSee you tomorrow.\n明天再见。",false);
        check(rows.length()==2 && rows.getJSONObject(0).getString("zh").equals("大家早！") && rows.getJSONObject(1).getDouble("start")==5, "source alignment");
        StudyFiles.align(rows,"早！\n拜拜！",true);
        check(rows.getJSONObject(1).getString("zh").equals("拜拜！"),"translation plain");
        JSONObject q = StudyFiles.questions(read("numbered.docx"),rows);
        check(q.getJSONObject("4").getString("answer").equals("B"), "DOCX list style and runs");
        check(q.getJSONObject("4").getInt("evidence_seg_id")==2, "time evidence");
        check(q.getJSONObject("4").getString("stem").equals("Where?"), "word stem");
        check(q.getJSONObject("4").getJSONObject("options").getString("B").equals("School"),"table and break");
        String doc = read("legacy.doc");
        check(doc.equals("1. A) Yes B) No\n答案：A"),"DOC CLX: " + doc);
        check(StudyFiles.questions(doc, rows).getJSONObject("1").getString("answer").equals("A"),"legacy");
        String exam = "Section A\nConversation 1\n1. A) Y B) N\nQuestions 2 to 3 are based on a talk.\n2. A) X B) Z\n";
        for (String key : new String[]{"1 2\nA B","题号\n1\n2\n答案\nA\nB","参考答案：1-2 AB","Answers 1.A 2.B","1. A\n2. B"}) {
            q = StudyFiles.questions(exam + key, rows);
            check(q.getJSONObject("1").getString("answer").equals("A") && q.getJSONObject("2").getString("answer").equals("B"), "key " + key + " -> "+q);
            check(q.getJSONObject("1").getJSONObject("options").getString("B").equals("N"),"group");
        }
        q = StudyFiles.questions("1. A) Yes B) No 答案：B\n定位：He said “See you tomorrow!”\n解析：A) 错 B) 对", rows);
        check(q.getJSONObject("1").getInt("evidence_seg_id")==2 && q.getJSONObject("1").getJSONObject("explanation").getString("analysis").equals("A) 错 B) 对"),"quote + tags");
        q = StudyFiles.questions("[{\"id\":2,\"options\":[\"a\",\"b\"],\"answer\":\"a\",\"evidence_time\":\"00:02\"}]", rows);
        check(q.getJSONObject("2").getString("answer").equals("A") && q.getJSONObject("2").getInt("evidence_seg_id")==1, "json");
        reject("1. A) Yes B) No 答案：C",rows);
        reject("1. A) a B) b\n1. A) b B) a",rows);
        reject("1. A) a B) b\n1. A 2. B",rows);
        reject("1. A) a B) b C)",rows);
        reject("1. A) a A) b B) c",rows);
        reject("1. A) a B) b 定位：00:16",rows);
        reject("[{\"options\":[\"a\",\"b\"],\"evidence_time\":-2}]",rows);
        reject("[{\"number\":\"01\",\"options\":[\"a\",\"b\"]},{\"id\":1,\"options\":[\"x\",\"y\"]}]",rows);
        reject("{\"1\":{\"options\":{\"A\":\"x\",\"B\":\"y\",\"B\":\"z\"}}}",rows);
        reject("{\"1\":{\"options\":[\"a\",\"b\"]},\"1\":{\"options\":[\"x\",\"y\"]}}",rows);
        reject("{\"1\":{\"options\":[\"a\",\"b\"]}} trailing",rows);
        StringBuilder longText = new StringBuilder();
        JSONArray longRows = new JSONArray();
        for (int i=0; i<300; i++) {
            longText.append("English lesson ").append(i).append(". ");
            longRows.put(new JSONObject().put("en","English lesson " + i).put("start", i*3).put("end",i*3+2));
        }
        StudyFiles.align(longRows, longText.toString(), false);
        check(longRows.length()==300 && longRows.getJSONObject(227).getDouble("start")==681, "large anchor alignment");
        System.out.println("Study import checks: " + passed + " passed");
        if (args.length > 0 && args[0].equals("--pdf")) {
            String pdf = read("text.pdf");
            check(StudyFiles.questions(pdf, rows).getJSONObject("1").getString("answer").equals("B"),"PDF: " + pdf);
            System.out.println("Android PDFBox, desktop JVM with Android resource stubs: passed");
        }
    }
}
