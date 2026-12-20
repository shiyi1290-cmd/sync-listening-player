package cn.synclisten.player;

import java.io.*;
import java.util.Arrays;

/** Direct read and WebView-style skip/read must return identical slices, including late seeks. */
public class RangeSmoke {
    private static void check(boolean ok){if(!ok) throw new AssertionError();}
    public static void main(String[] args)throws Exception{
        byte[] data=new byte[40003];
        for(int i=0;i<data.length;i++) data[i]=(byte)(i%251);
        int n=0;
        for(int start:new int[]{0,1,100,20004,39000,40002}) {
            for(int end:new int[]{Math.min(start+30,data.length-1),data.length-1}){
                for(int mode=0;mode<3;mode++){
                    try(AudioRange s=new AudioRange(new ByteArrayInputStream(data),start,end)){
                        if(mode==1)check(s.skip(start)==start);
                        if(mode==2){check(s.skip(start/2)==start/2);check(s.skip(start-start/2)==start-start/2);}
                        check(s.read()==(data[start]&255));
                        check(s.available()==end-start);
                        ByteArrayOutputStream out=new ByteArrayOutputStream();
                        byte[] b=new byte[559];int count;
                        while((count=s.read(b))!=-1) out.write(b,0,count);
                        check(Arrays.equals(Arrays.copyOfRange(data,start+1,end+1),out.toByteArray()));
                        check(s.read()==-1 && s.skip(32768)==0 && s.available()==0);n++;
                    }
                }
            }
        }
        System.out.println("AudioRange PASS: "+n+" initial, bounded, partial and end-of-file reads");
    }
}
