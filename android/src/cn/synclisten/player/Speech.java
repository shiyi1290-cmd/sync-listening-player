package cn.synclisten.player;

import android.content.res.AssetManager;
import com.k2fsa.sherpa.onnx.*;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;

/** Streaming PCM -> small, pause-bounded Whisper utterances; never load an entire track. */
final class Speech implements AutoCloseable {
    interface Progress { void set(int percent, String detail) throws Exception; }
    final JSONArray rows = new JSONArray();
    private final Progress onProgress;
    private final OfflineRecognizer recognizer;
    private final boolean auto;
    private final Map<String,Double> votes=new HashMap<>();
    private static final int RATE=16000, FRAME=320;
    private final float[] pcm=new float[18*RATE];
    private int used, quiet, lastPause, firstVoice=-1;
    private long base;
    private double duration;
    private double noise=0.001;
    String language;

    Speech(AssetManager assets, String lang, Progress progress) {
        onProgress=progress;
        auto=lang.equals("auto");
        language=auto?"":lang;
        OfflineWhisperModelConfig whisper=new OfflineWhisperModelConfig();
        whisper.setEncoder("asr/base-encoder.int8.onnx");
        whisper.setDecoder("asr/base-decoder.int8.onnx");
        whisper.setLanguage(language);
        whisper.setTask("transcribe");
        OfflineModelConfig model=new OfflineModelConfig();
        model.setWhisper(whisper);
        model.setModelType("whisper");
        model.setTokens("asr/base-tokens.txt");
        model.setNumThreads(Math.min(4,Math.max(1,Runtime.getRuntime().availableProcessors()-1)));
        OfflineRecognizerConfig cfg=new OfflineRecognizerConfig();
        cfg.setModelConfig(model);
        cfg.setFeatConfig(new FeatureConfig(RATE,80,0f));
        recognizer=new OfflineRecognizer(assets,cfg);
    }
    @Override public void close(){ recognizer.release(); }

    double transcribe(File file) throws Exception {
        duration=PcmAudio.measure(file);
        new PcmAudio(RATE).decode(file,sample->{
            pcm[used++]=sample;
            if(used%FRAME==0) analyze();
        });
        if(used>0) emit(used);
        if(rows.length()==0) throw new IllegalArgumentException("没有识别到清晰语音。请检查音量或附上已有的 SRT / VTT 字幕。");
        return base/(double)RATE;
    }
    private double rms(int start,int end) {
        double sum=0;
        for(int j=start;j<end;j++) sum+=(double)pcm[j]*pcm[j];
        return Math.sqrt(sum/Math.max(1,end-start));
    }
    private void analyze() throws Exception {
        double level=rms(used-FRAME,used);
        noise+= (level-noise)*(level<noise?.15:.001);
        if(level>Math.max(.002,Math.min(.013,noise*2.7))) {
            if(firstVoice<0) firstVoice=used-FRAME;
            quiet=0;
        } else quiet+=FRAME;
        if(firstVoice<0 && used>=RATE*2) { shift(used-RATE/5); return; }
        if(firstVoice>=0 && quiet>=RATE*.22) lastPause=used-quiet/2;
        if(firstVoice>=0 && (quiet>=RATE*.68 || (used>=RATE*6 && quiet>=RATE*.38))) {
            emit(used-quiet/2);
        } else if(used==pcm.length) {
            int cut=lastPause>RATE*10 ? lastPause : quietest(RATE*14,RATE*18-FRAME);
            emit(cut);
        }
    }
    private int quietest(int start,int end) {
        double best=Double.MAX_VALUE; int at=start;
        for(int j=start;j<end;j+=FRAME) {
            double e=rms(j,j+FRAME);
            if(e<best){ best=e; at=j; }
        }
        return at;
    }
    private void shift(int n) {
        System.arraycopy(pcm,n,pcm,0,used-n); base+=n; used-=n;
        firstVoice=-1; lastPause=0; quiet=0;
        for(int i=0;i+FRAME<=used;i+=FRAME) if(rms(i,i+FRAME)>.003) {firstVoice=i; break;}
    }
    private void emit(int n) throws Exception {
        if(firstVoice>=0 && firstVoice<n && n-firstVoice>=RATE*.16) {
            int left=Math.max(0,firstVoice-RATE/6), last=n;
            while(last>left+FRAME && rms(last-FRAME,last)<.0025) last-=FRAME;
            int right=Math.min(n,last+RATE/7);
            if(last-firstVoice>=RATE*.12) {
                double now=(base+n)/(double)RATE;
                int p=duration>0?(int)Math.min(69,7+62*now/duration):8;
                onProgress.set(p,"手机正在识别 · "+(int)now+" 秒，已生成 "+rows.length()+" 句");
                OfflineStream stream=recognizer.createStream();
                try {
                    stream.setOption("max_tokens_per_second","10");
                    stream.acceptWaveform(Arrays.copyOfRange(pcm,left,right),RATE);
                    recognizer.decode(stream);
                    OfflineRecognizerResult result=recognizer.getResult(stream);
                    String text=result.getText().trim().replaceAll("\\s+"," ");
                    if(!text.isEmpty() && !text.matches("(?i)^(\\[.*?\\]|\\(.*?\\)|[.。…\\s]+)$")) {
                        if(auto && !result.getLang().isEmpty()) {
                            String code=result.getLang();
                            double seconds=(last-firstVoice)/(double)RATE;
                            double total=votes.getOrDefault(code,0d)+seconds;
                            votes.put(code,total);
                            if(total>votes.getOrDefault(language,0d)) language=code;
                        }
                        split(text,left,right);
                    }
                } finally { stream.release(); }
            }
        }
        shift(n);
    }
    // This quantized model has no word timings. Prefer an observed quiet frame near each boundary.
    private void split(String text,int start,int end) throws Exception {
        if(end<=start) return;
        String[] parts=text.split("(?<=[.!?])\\s+(?=[\\p{Lu}0-9])|(?<=[。！？])\\s*");
        int count=0,total=0;
        for(String part:parts) {
            String line=part.trim();
            if(line.isEmpty()) continue;
            parts[count++]=line;
            total+=line.length();
        }
        int pos=start,chars=0;
        for(int i=0;i<count;i++) {
            String line=parts[i];
            chars+=line.length();
            int remaining=count-i-1;
            int next=end;
            if(remaining>0 && pos<end) {
                int target=start+(int)((long)(end-start)*chars/total);
                if(end-pos<=remaining) {
                    next=pos+1;
                } else {
                    int margin=Math.max(1,Math.min(RATE/5,(end-pos)/(remaining+2)));
                    int min=Math.max(pos+margin,target-RATE/2);
                    int max=Math.min(end-margin*remaining,target+RATE/2);
                    int cut=min+FRAME<max?quietest(min,max-FRAME):target;
                    next=Math.max(pos+1,Math.min(end-remaining,cut));
                }
            }
            double a=(base+pos)/(double)RATE,b=(base+next)/(double)RATE;
            rows.put(new JSONObject().put("id",rows.length()+1).put("start",a).put("end",b).put("en",line).put("zh",""));
            pos=next;
        }
    }
    static JSONArray pauses(JSONArray rows) throws Exception {
        JSONArray pauses=new JSONArray();
        for(int i=1;i<rows.length();i++){
            JSONObject prev=rows.getJSONObject(i-1), cur=rows.getJSONObject(i);
            double a=prev.getDouble("end"), b=cur.getDouble("start");
            if(b-a>4) pauses.put(new JSONObject().put("from_id",prev.getInt("id")).put("to_id",cur.getInt("id"))
                .put("trigger_at",a+.22).put("jump_to",b-.35).put("gap",b-a).put("reason","long_pause"));
        }
        return pauses;
    }
}
