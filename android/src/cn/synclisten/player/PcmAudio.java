package cn.synclisten.player;

import android.media.AudioFormat;
import android.media.MediaCodec;
import android.media.MediaExtractor;
import android.media.MediaFormat;
import java.io.*;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.AtomicMoveNotSupportedException;
import java.util.Arrays;
import java.nio.file.StandardCopyOption;

/** One native audio decoder for ASR and AAC files unsupported by some WebViews. */
final class PcmAudio {
    interface Sink { void accept(float value) throws Exception; }
    private final int rate;
    private long phase;
    private float prior;
    PcmAudio(int rate){this.rate=rate;}

    static double measure(File file) throws Exception {
        MediaExtractor x=new MediaExtractor();
        try {
            x.setDataSource(file.getPath());
            MediaFormat f=track(x);
            return f.containsKey(MediaFormat.KEY_DURATION)?f.getLong(MediaFormat.KEY_DURATION)/1e6:0;
        } finally {x.release();}
    }
    private static MediaFormat track(MediaExtractor x) {
        for(int i=0;i<x.getTrackCount();i++) {
            MediaFormat f=x.getTrackFormat(i);
            String mime=f.getString(MediaFormat.KEY_MIME);
            if(mime!=null && mime.startsWith("audio/")) { x.selectTrack(i); return f; }
        }
        throw new IllegalArgumentException("文件没有可解码的音轨，请换用 MP3、M4A 或 WAV。");
    }

    void decode(File file, Sink outputSamples) throws Exception {
        MediaExtractor x=new MediaExtractor();
        MediaCodec decoder=null;
        try {
            x.setDataSource(file.getPath());
            MediaFormat fmt=track(x);
            String mime=fmt.getString(MediaFormat.KEY_MIME);
            if("audio/raw".equals(mime)){
                ByteBuffer b=ByteBuffer.allocateDirect(512*1024).order(ByteOrder.LITTLE_ENDIAN);
                while(true) {
                    b.clear(); int n=x.readSampleData(b,0);
                    if(n<0) break;
                    b.position(0); b.limit(n); consume(b,fmt,outputSamples);
                    if(!x.advance()) break;
                }
            } else {
                decoder=MediaCodec.createDecoderByType(mime);
                decoder.configure(fmt,null,null,0); decoder.start();
                MediaCodec.BufferInfo info=new MediaCodec.BufferInfo();
                boolean eof=false;
                MediaFormat output=fmt;
                while(true){
                    if(!eof) {
                        int i=decoder.dequeueInputBuffer(10000);
                        if(i>=0) {
                            ByteBuffer b=decoder.getInputBuffer(i);
                            int size=x.readSampleData(b,0);
                            if(size<0) {
                                decoder.queueInputBuffer(i,0,0,0,MediaCodec.BUFFER_FLAG_END_OF_STREAM);
                                eof=true;
                            } else {
                                decoder.queueInputBuffer(i,0,size,x.getSampleTime(),0);
                                x.advance();
                            }
                        }
                    }
                    int i=decoder.dequeueOutputBuffer(info,10000);
                    if(i==MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) output=decoder.getOutputFormat();
                    if(i<0) continue;
                    try {
                        if(info.size>0) {
                            ByteBuffer b=decoder.getOutputBuffer(i).order(ByteOrder.LITTLE_ENDIAN);
                            b.position(info.offset); b.limit(info.offset+info.size); consume(b,output,outputSamples);
                        }
                    } finally {decoder.releaseOutputBuffer(i,false);}
                    if((info.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM)!=0) break;
                }
            }
        } finally {
            if(decoder!=null) decoder.release();
            x.release();
        }
    }
    private void consume(ByteBuffer b, MediaFormat fmt, Sink sink) throws Exception {
        int hz=fmt.getInteger(MediaFormat.KEY_SAMPLE_RATE), channels=fmt.getInteger(MediaFormat.KEY_CHANNEL_COUNT);
        int enc=fmt.containsKey(MediaFormat.KEY_PCM_ENCODING)?fmt.getInteger(MediaFormat.KEY_PCM_ENCODING):AudioFormat.ENCODING_PCM_16BIT;
        int width=enc==AudioFormat.ENCODING_PCM_FLOAT?4:enc==AudioFormat.ENCODING_PCM_16BIT?2:enc==AudioFormat.ENCODING_PCM_8BIT?1:0;
        if(width==0 || channels<1 || hz<=0) throw new IllegalArgumentException("请把音频转成 16 位 WAV 或 MP3 后再导入。");
        while(b.remaining()>=channels*width) {
            float mono=0;
            for(int c=0;c<channels;c++) mono+=width==4?b.getFloat():width==2?b.getShort()/32768f:((b.get()&255)-128)/128f;
            mono/=channels;
            phase+=rate;
            while(phase>=hz) {
                phase-=hz;
                sink.accept(mono+(prior-mono)*phase/rate);
            }
            prior=mono;
        }
    }

    static boolean needsWave(String filename) {
        return filename.matches("(?i).*\\.(m4a|aac|mp4)$");
    }

    static final class OpenWave {
        final FileInputStream stream;
        final long length;
        OpenWave(FileInputStream s,long l){stream=s;length=l;}
    }

    static synchronized OpenWave openWave(File cache,String id,File original) throws Exception {
        File file=wave(cache,id,original);
        return new OpenWave(new FileInputStream(file),file.length());
    }

    // Publish atomically, so a parallel Range request cannot read an unfinished header.
    static synchronized File wave(File cache, String id, File original) throws Exception {
        File dir=new File(cache,"audio-preview");
        Files.createDirectories(dir.toPath());
        File complete=new File(dir,id+".wav");
        if(complete.isFile()){
            complete.setLastModified(System.currentTimeMillis());
            return complete;
        }
        File tmp=new File(dir,"decode.part");
        final int hz=24000;
        try {
            try (BufferedOutputStream out=new BufferedOutputStream(new FileOutputStream(tmp),131072)) {
                out.write(new byte[44]);
                new PcmAudio(hz).decode(original,sample->{
                    int value=Math.max(-32768,Math.min(32767,Math.round(sample*32768)));
                    out.write(value & 255);
                    out.write((value >>> 8) & 255);
                });
            }
            long n=tmp.length()-44;
            if(n<=0 || n>0x7fffffffL-44) throw new IOException("音频为空或超出预览长度。");
            ByteBuffer head=ByteBuffer.allocate(44).order(ByteOrder.LITTLE_ENDIAN);
            head.putInt(0x46464952).putInt((int)n+36).putInt(0x45564157).putInt(0x20746d66);
            head.putInt(16).putShort((short)1).putShort((short)1).putInt(hz).putInt(2*hz);
            head.putShort((short)2).putShort((short)16).putInt(0x61746164).putInt((int)n);
            try(RandomAccessFile f=new RandomAccessFile(tmp,"rw")){f.write(head.array());}
            try {
                Files.move(tmp.toPath(),complete.toPath(),StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING);
            } catch(AtomicMoveNotSupportedException e) {
                Files.move(tmp.toPath(),complete.toPath(),StandardCopyOption.REPLACE_EXISTING);
            }
        } finally {tmp.delete();}
        File[] previous=dir.listFiles((d,name)->name.endsWith(".wav"));
        if(previous!=null){
            Arrays.sort(previous,(a,b)->Long.compare(b.lastModified(),a.lastModified()));
            long bytes=complete.length();
            int count=1;
            for(File f:previous){
                if(f.equals(complete) || !f.isFile()) continue;
                bytes+=f.length();
                if(++count>4 || bytes>256L*1024*1024) f.delete();
            }
        }
        return complete;
    }
}
