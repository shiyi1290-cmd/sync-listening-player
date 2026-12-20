package cn.synclisten.player;

import java.io.EOFException;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;

/**
 * WebView may seek the intercepted stream itself, even on 206 responses.
 * Move to the requested byte once: its initial skip or our first read, not both.
 */
final class AudioRange extends FilterInputStream {
    private final long start, limit;
    private long position;

    AudioRange(InputStream input,long start,long end) {
        super(input);
        this.start=start;
        limit=end+1;
    }

    @Override public long skip(long bytes) throws IOException {
        if(bytes<=0 || position>=limit) return 0;
        long moved=super.skip(Math.min(bytes,limit-position));
        position+=moved;
        return moved;
    }

    private void ensureStart() throws IOException {
        while(position<start) if(skip(start-position)==0) throw new EOFException();
    }

    @Override public int read() throws IOException {
        ensureStart();
        if(position>=limit) return -1;
        int b=super.read();
        if(b>=0) position++;
        return b;
    }

    @Override public int read(byte[] buf,int off,int count) throws IOException {
        if(count==0) return 0;
        ensureStart();
        if(position>=limit) return -1;
        int n=super.read(buf,off,(int)Math.min(count,limit-position));
        if(n>0) position+=n;
        return n;
    }

    @Override public int available() throws IOException {
        return (int)Math.min(limit-position,super.available());
    }
}
