package cn.synclisten.player;

import android.app.*;
import android.content.Context;
import android.content.Intent;
import android.os.IBinder;
import android.os.PowerManager;
import android.util.Log;
import org.json.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.net.URL;
import java.util.*;
import java.util.concurrent.*;
import javax.net.ssl.HttpsURLConnection;

/** Keep long local transcription off the UI thread, including while the screen is off. */
public final class ImportService extends Service {
    static final String CHANNEL="imports";
    static final int NOTIFICATION=8;
    static final Map<String,Job> jobs=new ConcurrentHashMap<>();
    final ExecutorService worker=Executors.newSingleThreadExecutor();
    private NotificationManager manager;
    private long lastNotice;

    static final class Job {
        final String jobId=Library.id(), setId, title;
        final Library library;
        final boolean fill;
        final JSONObject fields;
        final Map<String,File> files;
        final JSONObject info=new JSONObject();
        Job(Library lib,String existing,JSONObject input,Map<String,File> items) throws Exception {
            library=lib; fields=input; files=items; fill=existing!=null;
            setId=fill?existing:"custom_"+Library.id();
            title=fill?lib.meta(existing).getString("title"):fields.getString("title");
            info.put("status","queued").put("progress",5).put("message","任务已排队")
                .put("title",title).put("set_id",setId).put("job_id",jobId).put("kind",fill?"fill":"import");
        }
        synchronized JSONObject snapshot() throws Exception { return new JSONObject(info.toString()); }
        synchronized void state(String status, int percent,String detail) throws Exception {
            info.put("status",status).put("progress",percent).put("message",detail);
            if("error".equals(status)) info.put("error",detail);
        }
        String document(String field) throws Exception {
            File file=files.get(field);
            if(file==null) return "";
            String text=StudyFiles.read(file);
            if(file.getName().toLowerCase(Locale.ROOT).matches(".*\\.(srt|vtt)") && StudyFiles.subtitles(text).length()==0)
                throw new IllegalArgumentException("字幕没有有效的起止时间，请检查 SRT / VTT 格式。");
            return text;
        }
        void dispose() {
            fields.remove("api_key");
            fields.remove("questions");
            for(File f:files.values()) f.delete();
            files.clear();
        }
    }
    static JSONObject submit(Context context,Job job) throws Exception {
        for(Job j:jobs.values()) {
            String status=j.snapshot().getString("status");
            if(j.setId.equals(job.setId) && ("queued".equals(status)||"running".equals(status)))
                throw new IllegalStateException("这首音频正在处理。");
            if(jobs.size()>=24 && ("done".equals(status)||"error".equals(status))) jobs.remove(j.jobId);
        }
        jobs.put(job.jobId,job);
        try {
            context.startForegroundService(new Intent(context,ImportService.class).putExtra("id",job.jobId));
        } catch(RuntimeException e) { jobs.remove(job.jobId); throw e; }
        return job.snapshot();
    }
    @Override public IBinder onBind(Intent intent){return null;}
    @Override public void onCreate(){
        super.onCreate();
        manager=getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel(CHANNEL,"字幕生成进度",NotificationManager.IMPORTANCE_LOW));
    }
    private Notification notification(String title,String detail,int pct) {
        PendingIntent open=PendingIntent.getActivity(this,1,new Intent(this,MainActivity.class)
            .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        return new Notification.Builder(this,CHANNEL).setSmallIcon(R.drawable.notification)
            .setContentTitle(title).setContentText(detail).setProgress(100,pct,false)
            .setContentIntent(open).setOnlyAlertOnce(true).setOngoing(true).build();
    }
    @Override public int onStartCommand(Intent intent,int flags,int startId) {
        String id=intent==null?null:intent.getStringExtra("id");
        Job job=id==null?null:jobs.get(id);
        if(job==null) {
            stopSelfResult(startId);
            return START_NOT_STICKY;
        }
        startForeground(NOTIFICATION,notification("同步精听播放器","准备处理音频",5));
        worker.execute(()->{
            PowerManager.WakeLock hold=getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"SyncListen:Import");
            try {
                hold.acquire(6L*3600*1000);
                run(job,(pct,detail)->{
                    if(Thread.interrupted()) throw new InterruptedException("处理已中断，请重试。");
                    job.state("running",pct,detail);
                    long now=android.os.SystemClock.elapsedRealtime();
                    if(now-lastNotice>1200) {
                        lastNotice=now;
                        manager.notify(NOTIFICATION,notification(job.title,detail,pct));
                    }
                });
                job.state("done",100,"处理完成");
            } catch(Exception|LinkageError|OutOfMemoryError e) {
                Log.e("SyncListen","Import failed: "+e.getClass().getSimpleName());
                try {
                    String message=e instanceof OutOfMemoryError ? "内存不足，请关闭其他应用后重试。":e.getMessage();
                    job.state("error",0,message==null?"文件处理失败，请检查文件格式。":message);
                } catch(Exception ignored){}
            } finally {
                job.dispose();
                if(hold.isHeld()) hold.release();
                stopSelfResult(startId);
            }
        });
        return START_NOT_STICKY;
    }
    @Override public void onTimeout(int startId,int type) {worker.shutdownNow();stopSelf();}
    @Override public void onDestroy(){worker.shutdown();super.onDestroy();}

    static synchronized File localModel(Context context) throws Exception {
        File dir=new File(context.getFilesDir(),"mt-opus-5222c3a");
        Files.createDirectories(dir.toPath());
        for(String name:context.getAssets().list("mt")){
            File file=new File(dir,name);
            long expected=-1;
            try(android.content.res.AssetFileDescriptor fd=context.getAssets().openFd("mt/"+name)) {
                expected=fd.getLength();
            } catch(IOException ignored) {}
            if(file.isFile() && (expected>0?file.length()==expected:file.length()>0)) continue;
            File tmp=new File(dir,name+".part");
            try(InputStream in=context.getAssets().open("mt/"+name)) {
                Files.copy(in,tmp.toPath(),StandardCopyOption.REPLACE_EXISTING);
            }
            if(expected>0 && tmp.length()!=expected) {
                tmp.delete();
                throw new IOException("离线翻译模型解压不完整，请清理空间后重试。");
            }
            try {
                Files.move(tmp.toPath(),file.toPath(),StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING);
            } catch(java.nio.file.AtomicMoveNotSupportedException e) {
                Files.move(tmp.toPath(),file.toPath(),StandardCopyOption.REPLACE_EXISTING);
            }
        }
        return dir;
    }
    private void run(Job task,Speech.Progress progress) throws Exception {
        JSONObject args=task.fields;
        if(task.fill) {
            JSONObject data=task.library.data(task.setId);
            JSONArray rows=data.getJSONArray("segments");
            if(!"en".equals(data.optString("source_lang")) || !"zh".equals(data.optString("target_lang")))
                throw new IllegalArgumentException("内置模型仅支持英语译为中文。");
            translate(task,rows,"en","zh","local",progress);
            task.library.fill(task.setId,rows);
            return;
        }
        File audio=task.files.get("audio");
        String src=args.optString("source_lang","auto"), dst=args.optString("target_lang","zh");
        String mode=args.optString("translate_mode","none");
        progress.set(6,"读取音频和配套文件");
        if(PcmAudio.needsWave(audio.getName())) {
            progress.set(6,"正在准备兼容音轨");
            audio=PcmAudio.wave(getCacheDir(),task.setId,audio);
        }
        String text=task.document("transcript_file");
        String trans=task.document("translation_file");
        String questions=task.files.containsKey("questions_file")?task.document("questions_file"):args.optString("questions","");
        JSONArray rows=StudyFiles.subtitles(text,src,dst);
        double duration;
        if(rows.length()>0) {
            duration=PcmAudio.measure(audio);
            if(duration<=0) duration=rows.getJSONObject(rows.length()-1).getDouble("end");
            for(int i=0;i<rows.length();i++){
                JSONObject row=rows.getJSONObject(i);
                if(row.getDouble("start")>=duration) throw new IllegalArgumentException("第 "+(i+1)+" 句超出音频时长，请核对字幕和录音。");
                if(row.getDouble("end")>duration) row.put("end",duration);
            }
            if(src.equals("auto")) src=guess(rows);
        } else {
            progress.set(7,"正在启动离线语音识别");
            try(Speech recognizer=new Speech(getAssets(),src,progress)) {
                duration=recognizer.transcribe(audio);
                rows=recognizer.rows;
                if(src.equals("auto")) src=recognizer.language.isEmpty()?guess(rows):recognizer.language;
            }
            if(!text.trim().isEmpty()) StudyFiles.align(rows,text,false);
        }
        StudyFiles.tag(rows);
        if(!trans.trim().isEmpty()) StudyFiles.align(rows,trans,true);
        else if(!mode.equals("none")) {
            if(src.equals(dst)) {
                synchronized(task){task.info.put("translation_note","。识别语种与目标语种相同，已保留原文。");}
            } else {
                try {translate(task,rows,src,dst,mode,progress);}
                catch(InterruptedException e){throw e;}
                catch(Exception|LinkageError|OutOfMemoryError e) {
                    String note="local".equals(mode)?"离线翻译未完成，已保留原文和时间轴，可稍后补译。":"在线翻译未完成，已保留原文和时间轴。";
                    synchronized(task){task.info.put("translation_note","。"+note);}
                }
            }
        }
        progress.set(98,"整理字幕和题目");
        JSONObject qs=new JSONObject();
        if(!questions.trim().isEmpty()) {
            qs=StudyFiles.questions(questions,rows,duration);
            if(qs.length()==0) throw new IllegalArgumentException("没有找到可识别的题目，请检查选项和题号。");
        }
        JSONObject entry=new JSONObject().put("title",task.title).put("set_id",task.setId)
            .put("source_filename",args.getJSONObject("audio").getString("name")).put("duration",duration)
            .put("segments",rows).put("questions",qs).put("pause_skips",Speech.pauses(rows))
            .put("source_lang",src).put("target_lang",dst);
        task.library.add(entry,task.files.get("audio"),args.optString("project_id"));
        synchronized(task) {
            task.info.put("segment_count",rows.length()).put("question_count",qs.length()).put("detected_lang",src);
        }
    }
    static String guess(JSONArray rows) throws Exception {
        int sample=Math.min(rows.length(),64);
        int[] votes=new int[5];
        StringBuilder latin=new StringBuilder();
        for(int i=0;i<sample;i++){
            String s=rows.getJSONObject(i*rows.length()/sample).optString("en");
            int[] letters=new int[5];
            for(int j=0;j<s.length();j++) {
                char c=s.charAt(j);
                if(c>=0x3040 && c<=0x30ff) letters[1]++;
                else if(c>=0xac00 && c<=0xd7a3) letters[2]++;
                else if(c>=0x3400 && c<=0x9fff) letters[3]++;
                else if(c>=0x400 && c<=0x4ff) letters[4]++;
                else if(Character.isLetter(c)) letters[0]++;
            }
            if(letters[1]>0) {letters[1]+=letters[3]; letters[3]=0;}
            int main=0;
            for(int j=1;j<5;j++) if(letters[j]>letters[main])main=j;
            if(letters[main]>0)votes[main]++;
            if(main==0) latin.append(s).append(' ');
        }
        int main=0;
        for(int i=1;i<5;i++) if(votes[i]>votes[main]) main=i;
        if(main!=0) return new String[]{"en","ja","ko","zh","ru"}[main];
        String text=latin.toString().toLowerCase(Locale.ROOT);
        int fr=0,de=0,es=0,en=0;
        for(int i=0;i<text.length();i++) {
            char c=text.charAt(i);
            if("äöüß".indexOf(c)>=0) de+=2;
            else if("ñ¿¡".indexOf(c)>=0) es+=2;
            else if("çœêèâîûùàëï".indexOf(c)>=0) fr+=2;
            else if("áíóú".indexOf(c)>=0) es++;
            else if(c=='é') { fr++; es++; }
        }
        for(String word:text.split("[^\\p{L}]+")) {
            if(word.isEmpty()) continue;
            String token=" "+word+" ";
            int weight=word.length()<=2 || word.equals("que")?1:2;
            if(" bonjour bonsoir merci monde vous nous avec dans pour une les des est pas que qui sur mais cest je tu il elle le la et au aux du ce un ".contains(token)) fr+=weight;
            if(" guten morgen abend hallo danke bitte nicht und ich sie wir ist sind das der die ein eine den dem mit für auf von zu aber auch wie ".contains(token)) de+=weight;
            if(" buenos buenas días dias hola gracias por favor para con una uno las los del que qué cómo como está esta estoy muy pero más sin sobre todo usted nosotros el la y de en es no me ".contains(token)) es+=weight;
            if(" the and is are was were have has with this that from for not but you your they hello good morning please thank would could should about what when where who how to of in it on at ".contains(token)) en+=weight;
        }
        int best=Math.max(fr,Math.max(de,es));
        if(best<2 || best<=en) return "en";
        if(fr==best && fr>de && fr>es) return "fr";
        if(de==best && de>fr && de>es) return "de";
        return es>fr && es>de?"es":"en";
    }
    private void translate(Job task,JSONArray rows,String src,String dst,String mode,Speech.Progress progress) throws Exception {
        int count=0;
        for(int i=0;i<rows.length();i++) if(rows.getJSONObject(i).optString("zh").trim().isEmpty()) count++;
        if(count==0) return;
        boolean local=mode.equals("local");
        if(local && !(src.equals("en") && dst.equals("zh"))) {
            synchronized(task){task.info.put("translation_note","。检测到非英语音频，已保留识别原文。内置翻译仅支持英译中。");}
            return;
        }
        int floor=task.fill?5:70;
        progress.set(floor,local?"载入手机离线翻译模型":"准备使用所选翻译服务");
        try(Translator translator=local?new Translator(localModel(this)):null) {
            int done=0,missing=0;
            for(int i=0;i<rows.length();i++) {
                JSONObject row=rows.getJSONObject(i);
                if(!row.optString("zh").trim().isEmpty()) continue;
                progress.set(floor+(97-floor)*done/count,(local?"离线翻译":"在线翻译")+" · "+(done+1)+" / "+count+" 句");
                String sentence=row.getString("en");
                String zh=local?translator.translate(sentence):online(task.fields,sentence,src,dst);
                if(zh.trim().isEmpty()) missing++;
                row.put("zh",zh.trim()); done++;
            }
            synchronized(task){task.info.put("missing_translations",missing).put("translated_count",done-missing);}
        }
    }

    /** HTTPS only, only after explicit selection. Neither API credentials nor audio go into the catalog. */
    private static String online(JSONObject args,String text,String src,String dst) throws Exception {
        String endpoint=args.getString("api_base").trim().replaceAll("/+$","");
        if(!endpoint.endsWith("/chat/completions")) endpoint+="/chat/completions";
        URL url=new URL(endpoint);
        if(!"https".equals(url.getProtocol()) || url.getUserInfo()!=null) throw new IllegalArgumentException("在线翻译需要 HTTPS 服务地址。");
        HttpsURLConnection c=(HttpsURLConnection)url.openConnection();
        try{
            c.setConnectTimeout(20000);c.setReadTimeout(60000);c.setInstanceFollowRedirects(false);
            c.setRequestMethod("POST");c.setDoOutput(true);
            c.setRequestProperty("Content-Type","application/json");
            c.setRequestProperty("Authorization","Bearer "+args.getString("api_key"));
            JSONArray messages=new JSONArray()
                .put(new JSONObject().put("role","system").put("content","Translate the subtitle from "+src+" to "+dst+". Return only the translation."))
                .put(new JSONObject().put("role","user").put("content",text));
            JSONObject payload=new JSONObject().put("model",args.getString("api_model")).put("messages",messages);
            try(OutputStream out=c.getOutputStream()){out.write(payload.toString().getBytes(StandardCharsets.UTF_8));}
            if(c.getResponseCode()!=200) throw new IOException("翻译服务返回 HTTP "+c.getResponseCode());
            try(InputStream in=c.getInputStream()){
                return new JSONObject(MainActivity.text(in)).getJSONArray("choices").getJSONObject(0).getJSONObject("message").getString("content");
            }
        } finally {c.disconnect();}
    }
}
