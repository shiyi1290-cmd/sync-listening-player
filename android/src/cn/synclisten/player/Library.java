package cn.synclisten.player;

import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.HashSet;
import java.util.Iterator;
import java.util.Locale;
import java.util.UUID;

/** The index stores metadata, not transcripts. Raw imports live only in app-private storage. */
final class Library {
    private final File root, index;
    private final String initial;

    Library(File root, String initial) throws IOException {
        this.root = root;
        this.initial = initial;
        Files.createDirectories(root.toPath());
        index = new File(root, "library.json");
    }

    static String id() { return UUID.randomUUID().toString().replace("-", ""); }
    static String read(File f) throws IOException {
        return new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8);
    }
    static void write(File f, String text) throws IOException {
        File tmp = new File(f.getParentFile(), f.getName()+".new");
        Files.write(tmp.toPath(), text.getBytes(StandardCharsets.UTF_8));
        Files.move(tmp.toPath(), f.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
    }
    private static JSONObject find(JSONArray a, String key, String id) throws Exception {
        for (int i=0; i<a.length(); ++i) {
            JSONObject obj=a.getJSONObject(i);
            if (id.equals(obj.optString(key))) return obj;
        }
        return null;
    }
    private static JSONObject require(JSONArray a, String key, String id) throws Exception {
        JSONObject item=find(a,key,id);
        if (item==null) throw new IllegalArgumentException("曲目或项目不存在，请重新选择。");
        return item;
    }
    private static void remove(JSONArray a, JSONObject obj) throws Exception {
        for (int i=0; i<a.length(); i++) if (a.get(i)==obj) { a.remove(i); return; }
    }
    private JSONObject open() throws Exception {
        if(!index.exists()) return new JSONObject(initial);
        JSONObject saved=new JSONObject(read(index));
        // A 1.0.0 index may still point to AAC entries. Only update asset metadata;
        // existing imports, project assignments and explicitly removed tracks stay as is.
        JSONArray sets=saved.getJSONArray("sets"), bundled=new JSONObject(initial).getJSONArray("sets");
        for(int i=0;i<sets.length();i++) {
            JSONObject item=sets.getJSONObject(i);
            if(item.optBoolean("is_custom")) continue;
            JSONObject asset=find(bundled,"set_id",item.getString("set_id"));
            if(asset!=null) item.put("source_filename",asset.getString("source_filename"))
                               .put("size_bytes",asset.getLong("size_bytes"));
        }
        return saved;
    }
    private void save(JSONObject c) throws Exception {
        JSONArray projects=c.getJSONArray("projects"), sets=c.getJSONArray("sets");
        for (int i=0;i<projects.length();i++) projects.getJSONObject(i).put("track_count",0);
        for (int i=0;i<sets.length();i++) {
            JSONObject row=sets.getJSONObject(i);
            JSONObject p=find(projects,"id",row.optString("project_id"));
            if(p!=null) p.put("track_count",p.optInt("track_count")+1);
            else row.put("project_id","");
            row.put("project_name",p==null?"":p.getString("name"));
        }
        write(index,c.toString());
    }
    synchronized JSONObject meta(String id) throws Exception {
        return require(open().getJSONArray("sets"),"set_id",id);
    }
    private File local(String id, String suffix) {
        if(!id.matches("custom_[a-f0-9]{32}")) throw new IllegalArgumentException("请选择已导入的曲目。");
        return new File(root,id+suffix);
    }
    File audio(String id) { return local(id,".audio"); }
    synchronized JSONObject data(String id) throws Exception {
        return new JSONObject(read(local(id,".json")));
    }
    static String stripUnicode(String s){
        if(s==null) return "";
        int start=0,end=s.length();
        while(start<end && (Character.isWhitespace(s.charAt(start)) || Character.isSpaceChar(s.charAt(start)))) start++;
        while(end>start && (Character.isWhitespace(s.charAt(end-1)) || Character.isSpaceChar(s.charAt(end-1)))) end--;
        return s.substring(start,end);
    }

    private static void stats(JSONObject item, JSONObject data) throws Exception {
        JSONArray segs=data.getJSONArray("segments");
        JSONObject qs=data.getJSONObject("questions");
        boolean hasTranslation=false, hasAnswers=false;
        for(int i=0;i<segs.length();i++) if(!stripUnicode(segs.getJSONObject(i).optString("zh")).isEmpty()) { hasTranslation=true; break; }
        for (Iterator<String> it=qs.keys();it.hasNext();)
            if(!qs.getJSONObject(it.next()).optString("answer").isEmpty()) {hasAnswers=true;break;}
        item.put("has_translation",hasTranslation).put("segment_count",segs.length())
            .put("has_answers",hasAnswers).put("question_count",qs.length());
    }
    synchronized void add(JSONObject data, File audioFile, String project) throws Exception {
        String id=data.getString("set_id");
        JSONObject catalog=open();
        JSONObject item=new JSONObject().put("set_id",id).put("title",data.getString("title"))
            .put("duration",data.getDouble("duration")).put("source_lang",data.getString("source_lang"))
            .put("target_lang",data.getString("target_lang")).put("source_filename",data.getString("source_filename"))
            .put("ready",true).put("has_audio",true).put("has_srt",true).put("is_custom",true)
            .put("size_bytes",audioFile.length()).put("project_id",project).put("audio_url","/audio/"+id);
        stats(item,data);
        JSONArray rows=catalog.getJSONArray("sets");
        rows.put(item);
        File media=audio(id), transcript=local(id,".json");
        Files.move(audioFile.toPath(),media.toPath());
        try {
            write(transcript,data.toString());
            save(catalog);
        } catch (Exception e) {
            media.delete(); transcript.delete(); throw e;
        }
    }
    private void update(JSONObject data) throws Exception {
        String id=data.getString("set_id");
        JSONObject catalog=open();
        stats(require(catalog.getJSONArray("sets"),"set_id",id),data);
        write(local(id,".json"),data.toString());
        save(catalog);
    }
    synchronized String review(String id, JSONObject edit) throws Exception {
        JSONObject current=data(id);
        JSONArray segments=current.getJSONArray("segments");
        JSONObject row=segments.getJSONObject(edit.getInt("index"));
        if(!"en".equals(current.optString("source_lang")) || !"zh".equals(current.optString("target_lang")) ||
            !row.getString("en").equals(edit.getString("en")) || !row.optString("zh").equals(edit.getString("previous")))
            throw new IllegalArgumentException("字幕有更新，请重新打开曲目后再试。");
        if(edit.has("replacement")){
            String replacement=stripUnicode(edit.getString("replacement"));
            if(replacement.isEmpty() || replacement.length()>4096) throw new IllegalArgumentException("请输入 1 至 4096 个字符。");
            row.put("zh",replacement);
            update(current);
        }
        return row.getString("en");
    }
    synchronized void fill(String id, JSONArray translated) throws Exception {
        // Questions may have been edited while the model was running.
        JSONObject current=data(id);
        JSONArray rows=current.getJSONArray("segments");
        for(int i=0;i<rows.length();i++) {
            JSONObject row=rows.getJSONObject(i), other=translated.getJSONObject(i);
            if(stripUnicode(row.optString("zh")).isEmpty() && row.getString("en").equals(other.getString("en")))
                row.put("zh",other.optString("zh"));
        }
        update(current);
    }
    synchronized JSONObject questions(String id, String text) throws Exception {
        JSONObject current=data(id), old=current.getJSONObject("questions");
        JSONArray segments=current.getJSONArray("segments");
        for(int i=0;i<segments.length();i++) {
            JSONObject row=segments.getJSONObject(i);
            if(!"question".equals(row.optString("kind"))) row.put("question_num",JSONObject.NULL);
        }
        JSONObject qs=text==null ? new JSONObject() : StudyFiles.questions(text, current.getJSONArray("segments"), current.getDouble("duration"));
        if(text!=null && qs.length()==0) throw new IllegalArgumentException("未找到题目，请保留题号及 A、B 等选项标记。");
        JSONArray kept=new JSONArray();
        int evidence=0;
        for (Iterator<String> it=qs.keys();it.hasNext();) {
            String k=it.next();
            JSONObject q=qs.getJSONObject(k);
            if(q.has("evidence_seg_id") && !q.isNull("evidence_seg_id")) evidence++;
            if(old.has(k) && old.getJSONObject(k).toString().equals(q.toString())) kept.put(k);
        }
        update(current.put("questions",qs));
        return new JSONObject().put("questions",qs).put("question_count",qs.length())
            .put("unchanged_question_ids",kept).put("evidence_count",evidence);
    }

    synchronized JSONObject catalog(String route, JSONObject input) throws Exception {
        JSONObject c=open(), reply=new JSONObject();
        if (route.equals("/api/sets")) return c;
        JSONArray projects=c.getJSONArray("projects"), sets=c.getJSONArray("sets"), ids=input.optJSONArray("set_ids");
        String pid=input.optString("project_id");
        if (route.equals("/api/sets/delete")) {
            JSONArray deleted=new JSONArray();
            for (int i=0; i<ids.length(); ++i) {
                String id=ids.getString(i);
                JSONObject row=require(sets,"set_id",id);
                remove(sets,row); deleted.put(id);
            }
            save(c);
            for(int i=0;i<deleted.length();i++) {
                String id=deleted.getString(i);
                if(id.startsWith("custom_")) { audio(id).delete(); local(id,".json").delete(); }
            }
            return reply.put("deleted",deleted).put("failed",new JSONArray());
        }
        if(route.equals("/api/projects/reorder")) {
            JSONArray order=input.getJSONArray("project_ids"), next=new JSONArray();
            HashSet<String> seen=new HashSet<>();
            for(int i=0;i<order.length();i++) if(seen.add(order.getString(i)))
                next.put(require(projects,"id",order.getString(i)));
            if(next.length()!=projects.length() || order.length()!=next.length()) throw new IllegalArgumentException("项目顺序有误。");
            c.put("projects",next);
        } else if(route.equals("/api/projects/delete")) {
            remove(projects,require(projects,"id",pid));
        } else if(route.equals("/api/projects") || route.equals("/api/projects/rename")) {
            String name=input.getString("name").trim();
            if(name.isEmpty() || name.length()>48) throw new IllegalArgumentException("请输入 1 至 48 个字符的项目名。");
            boolean create=route.equals("/api/projects");
            if(create) pid="proj_"+id();
            for(int i=0;i<projects.length();i++) {
                JSONObject p=projects.getJSONObject(i);
                if(!pid.equals(p.getString("id")) && name.equalsIgnoreCase(p.getString("name"))) throw new IllegalArgumentException("项目名称已存在。");
            }
            JSONObject p=create ? new JSONObject().put("id",pid) : require(projects,"id",pid);
            p.put("name",name);
            if(create) projects.put(p);
            reply.put("project",p);
        } else if(!route.equals("/api/sets/move")) throw new IllegalArgumentException("未知的曲库操作。");
        if(ids!=null && (route.equals("/api/projects") || route.equals("/api/sets/move"))) {
            String name=pid.isEmpty()?"":require(projects,"id",pid).getString("name");
            for(int i=0;i<ids.length();i++) require(sets,"set_id",ids.getString(i)).put("project_id",pid);
            reply.put("moved",ids).put("project_name",name);
        }
        save(c);
        return reply;
    }

    static String srt(JSONArray rows) throws Exception {
        StringBuilder b=new StringBuilder();
        for(int i=0;i<rows.length();i++) {
            JSONObject row=rows.getJSONObject(i);
            b.append(i+1).append('\n').append(stamp(row.getDouble("start"))).append(" --> ")
                .append(stamp(row.getDouble("end"))).append('\n').append(row.optString("en").trim()).append('\n');
            if(!row.optString("zh").trim().isEmpty()) b.append(row.getString("zh").trim()).append('\n');
            b.append('\n');
        }
        return b.toString();
    }
    private static String stamp(double t) {
        long ms=Math.round(Math.max(0,t)*1000);
        return String.format(Locale.US,"%02d:%02d:%02d,%03d",ms/3600000,(ms/60000)%60,(ms/1000)%60,ms%1000);
    }
}
