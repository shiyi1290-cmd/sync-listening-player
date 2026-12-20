package cn.synclisten.player;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.*;
import android.webkit.*;
import android.widget.Toast;
import org.json.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.*;
import com.tom_roush.pdfbox.android.PDFBoxResourceLoader;

/** Local-only WebView origin, backed by packaged files and native Android file pickers. */
public final class MainActivity extends Activity {
    private static final String ORIGIN="https://appassets.androidplatform.net";
    private static final int PICK=33,EXPORT=34;
    private static volatile Library shared;
    private Library library;
    private WebView web;
    private final ExecutorService io=Executors.newSingleThreadExecutor();
    private final ExecutorService reviewIo=Executors.newSingleThreadExecutor();
    private volatile boolean askedNotifications;
    private final Map<String,Uri> selected=Collections.synchronizedMap(new LinkedHashMap<String,Uri>() {
        protected boolean removeEldestEntry(Map.Entry<String,Uri> e){return size()>80;}
    });
    private volatile String token="";
    private String exporting;
    private ValueCallback<Uri[]> chooser;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        PDFBoxResourceLoader.init(getApplicationContext());
        try {
            if(shared==null) shared=new Library(new File(getFilesDir(),"library"),asset("catalog.json"));
            library=shared;
        } catch(Exception e) {
            Toast.makeText(this,"曲库打开失败："+e.getMessage(),Toast.LENGTH_LONG).show();finish();return;
        }
        web=new WebView(this);
        setContentView(web);
        if(android.os.Build.VERSION.SDK_INT>=35) {
            getWindow().getDecorView().setOnApplyWindowInsetsListener((v,w)->{
                android.graphics.Insets pad=w.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout()|WindowInsets.Type.ime());
                v.setPadding(pad.left,pad.top,pad.right,pad.bottom);
                return WindowInsets.CONSUMED;
            });
        }
        WebSettings s=web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        web.addJavascriptInterface(new Bridge(),"Device");
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){return true;}
            @Override public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest r){
                try {
                    Uri url=r.getUrl();
                    if(!"https".equals(url.getScheme()) || !"appassets.androidplatform.net".equals(url.getAuthority())) return missing();
                    String path=url.getPath();
                    if(path==null) return missing();
                    if(path.equals("/")) path="/index.html";
                    if(path.matches("/(index\\.html|style\\.css|phone\\.css|app\\.js|phone\\.js|device\\.js|favicon\\.ico)")) {
                        String mime=path.endsWith(".css")?"text/css":path.endsWith(".js")?"application/javascript":path.endsWith(".ico")?"image/x-icon":"text/html";
                        Map<String,String> headers=new HashMap<>();
                        headers.put("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; media-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-src 'none'; form-action 'none'");
                        return new WebResourceResponse(mime,"UTF-8",200,"OK",headers,getAssets().open("web"+path));
                    }
                    if(path.matches("/api/data/[A-Za-z0-9_-]+\\.json")) {
                        String id=path.substring(10,path.length()-5);
                        JSONObject meta=library.meta(id);
                        InputStream in=meta.optBoolean("is_custom") ? new ByteArrayInputStream(library.data(id).toString().getBytes(StandardCharsets.UTF_8))
                            :getAssets().open("data/"+id+".json");
                        return new WebResourceResponse("application/json","UTF-8",200,"OK",Collections.singletonMap("Cache-Control","no-store"),in);
                    }
                    if(path.matches("/audio/[A-Za-z0-9_-]+")) return audio(path.substring(7),r.getRequestHeaders());
                } catch(Exception e) { android.util.Log.w("SyncListen","Resource: "+e.getClass().getSimpleName()); }
                return missing();
            }
        });
        web.setWebChromeClient(new WebChromeClient(){
            @Override public boolean onShowFileChooser(WebView v,ValueCallback<Uri[]> cb,FileChooserParams params) {
                if(chooser!=null) chooser.onReceiveValue(null);
                chooser=cb;
                Intent intent=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
                if(Arrays.toString(params.getAcceptTypes()).contains("audio/"))
                    intent.putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"audio/*","video/*","application/ogg","application/octet-stream"});
                try {startActivityForResult(intent,PICK);}
                catch(android.content.ActivityNotFoundException e){chooser=null;cb.onReceiveValue(null);toast("未找到系统文件选择器。");}
                return true;
            }
            @Override public boolean onConsoleMessage(ConsoleMessage msg){
                if(msg.messageLevel()==ConsoleMessage.MessageLevel.ERROR) android.util.Log.e("SyncListen","Web UI error at "+msg.sourceId()+":"+msg.lineNumber());
                return true;
            }
        });
        web.loadUrl(ORIGIN+"/");
    }
    private static WebResourceResponse missing() {
        return new WebResourceResponse("text/plain","UTF-8",404,"Not Found",Collections.emptyMap(),new ByteArrayInputStream(new byte[0]));
    }

    private static String extension(String name){
        int dot=name.lastIndexOf('.');
        return dot>0 && dot<name.length()-1?name.substring(dot+1).toLowerCase(Locale.ROOT):"";
    }

    private WebResourceResponse audio(String id,Map<String,String> request) throws Exception {
        JSONObject meta=library.meta(id);
        boolean custom=meta.optBoolean("is_custom");
        String file=meta.getString("source_filename");
        File media=custom?library.audio(id):null;
        boolean wave=custom && PcmAudio.needsWave(file);
        String ext=wave?"wav":extension(file);
        String mime=MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext);
        if(ext.equals("m4a")||ext.equals("mp4")) mime="audio/mp4";
        if(ext.equals("wav")) mime="audio/wav";
        if(ext.equals("opus")||ext.equals("ogg")) mime="audio/ogg";
        if(mime==null) mime="application/octet-stream";
        PcmAudio.OpenWave opened=wave?PcmAudio.openWave(getCacheDir(),id,media):null;
        long size=wave?opened.length:custom?media.length():meta.getLong("size_bytes");
        FileInputStream input=wave?opened.stream:custom?new FileInputStream(media):
            getAssets().openFd("audio/"+id+"."+ext).createInputStream();
        boolean handedOff=false;
        try {
            WebResourceResponse response=audioResponse(mime,input,size,request);
            handedOff=response.getStatusCode()!=416;
            return response;
        } finally {
            if(!handedOff) input.close();
        }
    }

    private WebResourceResponse audioResponse(String mime,FileInputStream input,long size,Map<String,String> request) throws Exception {
        long start=0,end=size-1;
        String range=null;
        for(Map.Entry<String,String> entry:request.entrySet()) if(entry.getKey().equalsIgnoreCase("Range")) range=entry.getValue();
        boolean partial=range!=null && range.matches("bytes=[0-9]*-[0-9]*") && !range.equals("bytes=-");
        if(partial) {
            String[] pair=range.substring(6).split("-",-1);
            if(pair[0].isEmpty()) start=Math.max(0,size-Long.parseLong(pair[1]));
            else {
                start=Long.parseLong(pair[0]);
                if(!pair[1].isEmpty()) end=Math.min(end,Long.parseLong(pair[1]));
            }
        }
        if(start<0 || end<start || start>=size) return new WebResourceResponse(mime,null,416,"Range Not Satisfiable",
            Collections.singletonMap("Content-Range","bytes */"+size),new ByteArrayInputStream(new byte[0]));
        Map<String,String> headers=new HashMap<>();
        headers.put("Content-Length",Long.toString(end-start+1));
        headers.put("Accept-Ranges","bytes");headers.put("Cache-Control","no-store");
        if(partial) headers.put("Content-Range","bytes "+start+"-"+end+"/"+size);
        // APK audio entries are deliberately uncompressed. Use bounded reads so a seek never enters another entry.
        InputStream bounded=new AudioRange(input,start,end);
        return new WebResourceResponse(mime,null,partial?206:200,partial?"Partial Content":"OK",headers,bounded);
    }
    @Override protected void onActivityResult(int code,int status,Intent data) {
        super.onActivityResult(code,status,data);
        Uri uri=status==RESULT_OK && data!=null?data.getData():null;
        if(uri!=null && !"content".equals(uri.getScheme())) uri=null;
        if(code==PICK && chooser!=null) {
            if(uri!=null){token=Library.id();selected.put(token,uri);}
            chooser.onReceiveValue(uri==null?null:new Uri[]{uri});chooser=null;
        } else if(code==EXPORT && uri!=null && exporting!=null) {
            String id=exporting; Uri output=uri; exporting=null;
            io.execute(()->{
                try {
                    JSONObject track=library.meta(id).optBoolean("is_custom")?library.data(id):new JSONObject(asset("data/"+id+".json"));
                    String content=Library.srt(track.getJSONArray("segments"));
                    try(OutputStream out=getContentResolver().openOutputStream(output,"wt")){out.write(content.getBytes(StandardCharsets.UTF_8));}
                    toast("已保存 SRT 字幕");
                } catch(Exception e){toast("导出失败："+e.getMessage());}
            });
        }
    }
    private void toast(String message){runOnUiThread(()->Toast.makeText(this,message,Toast.LENGTH_LONG).show());}
    @Override public void onBackPressed(){
        if(web==null){finish();return;}
        web.evaluateJavascript("!!(window.phoneBack && window.phoneBack())",handled->{if(!"true".equals(handled)) moveTaskToBack(true);});
    }
    @Override protected void onPause(){
        if(web!=null)web.evaluateJavascript("window.saveMobileProgress && window.saveMobileProgress()",null);
        super.onPause();
    }
    @Override protected void onDestroy(){
        if(chooser!=null) chooser.onReceiveValue(null);
        io.shutdown();
        reviewIo.shutdown();
        if(web!=null){web.removeJavascriptInterface("Device");web.destroy();web=null;}
        super.onDestroy();
    }
    private String asset(String name)throws Exception{try(InputStream in=getAssets().open(name)){return text(in);}}
    static String text(InputStream in)throws IOException {
        ByteArrayOutputStream out=new ByteArrayOutputStream();byte[] b=new byte[16384];int n;
        while((n=in.read(b))!=-1){out.write(b,0,n);if(out.size()>24*1024*1024) throw new IOException("数据太大");}
        return out.toString("UTF-8");
    }
    private File copy(JSONObject ref,boolean audio)throws Exception {
        Uri uri=selected.get(ref.getString("token"));
        if(uri==null) throw new IllegalArgumentException("文件选择已失效，请重新选择。");
        String name=ref.getString("name");
        String ext=extension(name);
        if(!ext.matches(audio?"mp3|mp4|wav|m4a|flac|ogg|webm|opus|aac":"txt|docx|doc|pdf|md|json|srt|vtt")) throw new IOException("不支持的文件类型。");
        File temp=File.createTempFile("listen-","."+ext,getCacheDir());
        try(InputStream in=getContentResolver().openInputStream(uri);OutputStream out=new FileOutputStream(temp)){
            byte[] buf=new byte[128*1024]; long total=0; int n;
            while((n=in.read(buf))!=-1) {
                total+=n;
                if(total>(audio?250L:20L)*1024*1024) throw new IOException("所选文件过大。");
                out.write(buf,0,n);
            }
            if(total==0) throw new IOException("所选文件为空。");
        } catch(SecurityException|FileNotFoundException e){
            temp.delete();
            throw new IOException("文件已移动、被替换或读取权限已过期，请重新选择文件。");
        } catch(Exception e){temp.delete();throw e;}
        return temp;
    }
    private void askNotifications(){
        String permission="android.permission.POST_NOTIFICATIONS";
        if(android.os.Build.VERSION.SDK_INT>=33 && !askedNotifications &&
                checkSelfPermission(permission)!=android.content.pm.PackageManager.PERMISSION_GRANTED){
            askedNotifications=true;
            runOnUiThread(()->requestPermissions(new String[]{permission},35));
        }
    }

    private JSONObject handle(String method,String path,JSONObject args)throws Exception {
        if(path.matches("/api/boundaries/[A-Za-z0-9_-]+") && method.equals("GET")) return new JSONObject();
        if(path.equals("/api/languages")) return new JSONObject(asset("languages.json"));
        if(path.equals("/api/models/check")) {
            boolean ok=getAssets().list("mt").length>=3;
            return new JSONObject().put("ok",ok).put("path","内置 OPUS-MT 英译中");
        }
        if(path.equals("/api/jobs")){
            JSONArray rows=new JSONArray();
            for(ImportService.Job j:ImportService.jobs.values())rows.put(j.snapshot());
            return new JSONObject().put("jobs",rows);
        }
        if(path.startsWith("/api/jobs/")){
            ImportService.Job job=ImportService.jobs.get(path.substring(10));
            if(job==null)throw new FileNotFoundException("任务不存在。");
            return job.snapshot();
        }
        if(path.matches("/api/review/custom_[a-f0-9]{32}") && method.equals("POST")){
            String en=library.review(path.substring("/api/review/".length()),args);
            if(args.has("replacement"))return new JSONObject().put("saved",true);
            for(ImportService.Job j:ImportService.jobs.values()){
                String status=j.snapshot().getString("status");
                if(status.equals("running") || status.equals("queued"))
                    throw new IllegalStateException("请等当前导入或补译任务完成后再重译。");
            }
            try(Translator translator=new Translator(ImportService.localModel(this))){
                return new JSONObject().put("translation",translator.translate(en));
            }
        }
        if(path.equals("/api/import")){
            Map<String,File> files=new HashMap<>();
            try{
                for(String field:new String[]{"audio","transcript_file","translation_file","questions_file"})
                    if(args.has(field)) files.put(field,copy(args.getJSONObject(field),field.equals("audio")));
                if(!files.containsKey("audio")) throw new IllegalArgumentException("请选择音频。");
                askNotifications();
                return ImportService.submit(this,new ImportService.Job(library,null,args,files));
            } catch(Exception e){for(File f:files.values())f.delete();throw e;}
        }
        if(path.matches("/api/sets/custom_[a-f0-9]{32}/(fill-translations|questions)")){
            String id=path.split("/")[3];
            if(path.endsWith("/fill-translations")){
                askNotifications();
                return ImportService.submit(this,new ImportService.Job(library,id,args,new HashMap<>()));
            }
            if(method.equals("DELETE")) return library.questions(id,null);
            if(args.has("content"))return library.questions(id,args.getString("content"));
            File f=copy(args.getJSONObject("questions_file"),false);
            try{return library.questions(id,StudyFiles.read(f));}finally{f.delete();}
        }
        JSONObject result=library.catalog(path,args);
        if(path.equals("/api/sets/delete")){
            JSONArray deleted=result.getJSONArray("deleted");
            for(int i=0;i<deleted.length();i++){
                String id=deleted.getString(i);
                if(id.startsWith("custom_")) new File(getCacheDir(),"audio-preview/"+id+".wav").delete();
            }
        }
        return result;
    }
    public final class Bridge {
        @JavascriptInterface public String selection(){return token;}
        @JavascriptInterface public void exportSrt(String id){
            runOnUiThread(()->{
                try{
                    String title=library.meta(id).getString("title").replaceAll("[\\\\/:*?\"<>|]","_");
                    exporting=id;
                    startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                        .setType("application/x-subrip").putExtra(Intent.EXTRA_TITLE,title+".srt"),EXPORT);
                }catch(Exception e){toast("请先选择有字幕的曲目。");}
            });
        }
        @JavascriptInterface public void request(int seq,String method,String path,String json){
            String route=path==null?"":path.split("\\?",2)[0];
            ExecutorService executor=io;
            if("POST".equals(method) && route.matches("/api/review/custom_[a-f0-9]{32}")){
                try {
                    if(!new JSONObject(json).has("replacement")) executor=reviewIo;
                } catch(Exception ignored) { /* Report invalid JSON through the normal io handler. */ }
            }
            executor.execute(()->{
                try{reply(seq,200,handle(method,route,new JSONObject(json)).toString());}
                catch(OutOfMemoryError oom){reply(seq,400,"{\"error\":\"手机内存不足，请稍后再试。\"}");}
                catch(Exception|LinkageError e){
                    String msg=e.getMessage()==null?"操作失败，请检查文件。":e.getMessage();
                    reply(seq,e instanceof FileNotFoundException?404:400,"{\"error\":"+JSONObject.quote(msg)+"}");
                }
            });
        }
        private void reply(int id,int status,String result){
            String script="window.deviceReply("+id+","+status+","+JSONObject.quote(result)+")";
            runOnUiThread(()->{if(web!=null)web.evaluateJavascript(script,null);});
        }
    }
}
