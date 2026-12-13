"""Build/expand the offline installer's grouped, symmetric Whisper/Qwen weights.

Only matrix data is quantized. At installation we restore standard, directly
loadable safetensors files. Source model folders are never edited.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import struct
import zlib
import subprocess
import tempfile
import shutil

import numpy as np

GROUP = 64
BLOCK = 1024 * 1024
MAGIC = b'SLPW1'
BITS = {'whisper-large-v3-turbo': 6, 'Qwen2.5-1.5B-Instruct': 5}


def read_exact(handle, count):
    chunk = handle.read(count)
    if len(chunk) != count:
        raise ValueError('Incomplete model')
    return chunk


def blocks(header):
    items = sorted((v for k, v in header.items() if k != '__metadata__'),
                   key=lambda v: v['data_offsets'][0])
    offset = 0
    for v in items:
        start, end = v['data_offsets']
        if start != offset or end < start or v['dtype'] not in ('F16', 'BF16'):
            raise ValueError('Not a supported model layout')
        quant = len(v['shape']) == 2 and v['shape'][1] % GROUP == 0
        for pos in range(start, end, 2 * BLOCK):
            yield v['dtype'], quant, min(2 * BLOCK, end - pos)
        offset = end


def quantize(raw, dtype, bits):
    if dtype == 'BF16':
        x = (np.frombuffer(raw, '<u2').astype('<u4') << 16).view('<f4')
    else:
        x = np.frombuffer(raw, '<f2').astype('<f4')
    x = x.reshape(-1, GROUP)
    maximum = (1 << (bits - 1)) - 1
    scale = np.maximum(np.max(np.abs(x), axis=1, keepdims=True) / maximum, 1e-7)
    q = np.rint(x / scale)
    # Minimize round-off for the block with this choice of integers.
    norm = np.sum(q*q, axis=1, keepdims=True)
    scale = np.divide(np.sum(x*q, axis=1, keepdims=True), norm, out=scale, where=norm > 0)
    scale = scale.astype('<f2')
    if not np.isfinite(scale).all():
        raise ValueError('Invalid matrix values')
    return scale.tobytes() + q.astype('i1').tobytes()


def restore(raw, dtype):
    groups = len(raw) // (GROUP + 2)
    scale = np.frombuffer(raw, '<f2', groups).astype('<f4').reshape(-1, 1)
    q = np.frombuffer(raw, 'i1', offset=2*groups).reshape(-1, GROUP)
    matrix = q * scale
    if dtype == 'BF16':
        word = matrix.view('<u4')
        return ((word + 0x7fff + ((word >> 16) & 1)) >> 16).astype('<u2').tobytes()
    return matrix.astype('<f2').tobytes()


def _compact_windows(path):
    """Compress the verified *installed* payload, never a source model or a whole directory."""
    if os.name != 'nt':
        return False
    tool = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'compact.exe'
    try:
        # WOF can need a second representation while compacting. With little
        # headroom keep the already valid, directly loadable file instead.
        if shutil.disk_usage(path.parent).free < path.stat().st_size + 512 * 1024**2:
            return False
        proc = subprocess.run([str(tool), '/C', '/Q', '/EXE:LZX', str(path)],
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=240, creationflags=subprocess.CREATE_NO_WINDOW)
        return proc.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        # Non-NTFS volumes and older systems can use the normal file just as before.
        return False


def _verified(path, expected):
    with path.open('rb') as fp:
        return hashlib.file_digest(fp, 'sha256').digest() == expected


def transform(source, output, packing, *, optimize=False):
    if packing and source.resolve() == output.resolve():
        raise ValueError('Input and output must differ')
    output.parent.mkdir(exist_ok=True, parents=True)
    # A failed older install must not be able to block this one.
    fd, name = tempfile.mkstemp(dir=output.parent, prefix=output.name + '.', suffix='.partial')
    os.close(fd)
    tmp = Path(name)
    digest = hashlib.sha256()
    try:
        with source.open('rb') as inp, tmp.open('wb') as out:
            if packing:
                bits = BITS[source.parent.name]
                out.write(MAGIC)
            elif read_exact(inp, len(MAGIC)) != MAGIC:
                raise ValueError('Bad model signature')
            prefix = read_exact(inp, 8)
            size = struct.unpack('<Q', prefix)[0]
            if not 0 < size < 4 * 1024 * 1024:
                raise ValueError('Invalid model header')
            meta = read_exact(inp, size)
            out.write(prefix + meta)
            digest.update(prefix + meta)
            for dtype, quant, n in blocks(json.loads(meta)):
                if packing:
                    blob = read_exact(inp, n)
                    if quant:
                        blob = quantize(blob, dtype, bits)
                    encoder = zlib.compressobj(1, zlib.DEFLATED, 15, 8, zlib.Z_HUFFMAN_ONLY)
                    packed = encoder.compress(blob) + encoder.flush()
                    out.write(struct.pack('<I', len(packed)))
                    out.write(packed)
                else:
                    count = struct.unpack('<I', read_exact(inp, 4))[0]
                    if not 0 < count <= 3 * BLOCK:
                        raise ValueError('Invalid block size')
                    expected = n//2 + n//GROUP if quant else n
                    decoder = zlib.decompressobj()
                    blob = decoder.decompress(read_exact(inp, count), expected+1)
                    if not decoder.eof or decoder.unused_data or len(blob) != expected:
                        raise ValueError('Corrupt model block')
                decoded = restore(blob, dtype) if quant else blob
                digest.update(decoded)
                if not packing:
                    out.write(decoded)
            if packing:
                out.write(digest.digest())
            elif read_exact(inp, 32) != digest.digest():
                raise ValueError('Expanded model checksum mismatch')
            if inp.read(1):
                raise ValueError('Extra model data')
            out.flush()
            os.fsync(out.fileno())
        if not packing:
            if optimize:
                _compact_windows(tmp)
            # Compression is optional. If a driver interrupted the conversion,
            # rebuild once without it. Never replace the working model on error.
            try:
                valid = _verified(tmp, digest.digest())
            except OSError:
                valid = False
            if not valid and optimize:
                tmp.unlink(missing_ok=True)
                return transform(source, output, False, optimize=False)
            if not valid:
                raise ValueError('Installed model did not pass the final checksum')
        os.replace(tmp, output)
        print(output.name, output.stat().st_size, digest.hexdigest(), flush=True)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('operation', choices=['pack', 'expand', 'install'])
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path, nargs='?')
    args = parser.parse_args()
    if args.operation == 'install':
        args.output = args.source.with_name('model.safetensors')
    if not args.output:
        parser.error('missing output path')
    transform(args.source, args.output, args.operation == 'pack', optimize=args.operation == 'install')
