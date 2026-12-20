package cn.synclisten.player;
import org.json.*;
import java.nio.file.*;
import java.io.File;

public final class LibrarySmoke {
    static void check(boolean b) { if(!b) throw new AssertionError("Library test failed"); }
    static JSONObject item(String id, JSONArray rows) throws Exception {
        return new JSONObject().put("title","Test").put("duration",7.0).put("source_lang","en")
            .put("target_lang","zh").put("set_id",id).put("source_filename","test.wav")
            .put("segments",rows).put("questions",new JSONObject());
    }
    public static void main(String[] a)throws Exception{
        File root=Files.createTempDirectory(Paths.get(a[0]),"test-library-").toFile();
        String seed="{\"sets\":[],\"projects\":[]}";
        Library lib=new Library(root,seed);
        String id="custom_"+Library.id();
        JSONArray ids=new JSONArray().put(id);
        File audio=File.createTempFile("audio",".wav",root);
        Files.write(audio.toPath(),new byte[16]);
        JSONArray rows=StudyFiles.subtitles("1\n00:00:01,020 --> 00:00:03,440\nHello there.\n\n2\n00:00:04,100 --> 00:00:06,890\nGo home.");
        rows.getJSONObject(1).put("zh","\u3000");
        lib.add(item(id,rows),audio,"");
        check(lib.audio(id).length()==16);
        String pid=lib.catalog("/api/projects",new JSONObject().put("name","复习").put("set_ids",ids)).getJSONObject("project").getString("id");
        check(lib.meta(id).getString("project_id").equals(pid));
        lib.catalog("/api/projects/rename",new JSONObject().put("name","今日").put("project_id",pid));
        check(lib.meta(id).getString("project_name").equals("今日"));
        lib.catalog("/api/projects/reorder",new JSONObject().put("project_ids",new JSONArray().put(pid)));
        JSONObject qs=lib.questions(id,"1. A) Yes  B) No\n答案：A\n定位：Hello there.");
        check(qs.getInt("question_count")==1 && qs.getInt("evidence_count")==1);
        check(!lib.meta(id).getBoolean("has_translation"));
        JSONObject edit=new JSONObject().put("index",0).put("en","Hello there.").put("previous","");
        try {
            lib.review(id,edit.put("replacement","\u3000"));
            throw new AssertionError("Accepted blank translation");
        } catch(IllegalArgumentException expected) {}
        lib.review(id,edit.put("replacement","\u00a0你好。\u3000"));
        rows.getJSONObject(0).put("zh","自动译文");
        rows.getJSONObject(1).put("zh","回家。");
        lib.fill(id,rows);
        lib=new Library(root,seed);
        check(lib.meta(id).getInt("question_count")==1 && lib.meta(id).getBoolean("has_translation"));
        JSONObject data=lib.data(id);
        check(data.getJSONArray("segments").getJSONObject(0).getString("zh").equals("你好。"));
        check(data.getJSONArray("segments").getJSONObject(1).getString("zh").equals("回家。"));
        check(data.getJSONObject("questions").getJSONObject("1").getString("answer").equals("A"));
        check(Library.srt(data.getJSONArray("segments")).contains("00:00:01,020 --> 00:00:03,440\nHello there.\n你好。"));
        lib.questions(id,null);
        check(lib.meta(id).getInt("question_count")==0);
        lib.catalog("/api/projects/delete",new JSONObject().put("project_id",pid));
        check(lib.meta(id).getString("project_id").isEmpty());
        lib.catalog("/api/sets/delete",new JSONObject().put("set_ids",ids));
        check(!lib.audio(id).exists() && lib.catalog("/api/sets",new JSONObject()).getJSONArray("sets").length()==0);
        System.out.println("Library PASS: add, move, rename, order, attach, Unicode review, fill, reload, SRT, clear, ungroup, delete");
    }
}
