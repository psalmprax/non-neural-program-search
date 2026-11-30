"""Tests of the context mixer as a compressor (study 19): what is written can be decoded again, and its size is the
model's code length. Uses program text of this machine's standard library; python3 test_codec.py [bytes]."""
import bz2, glob, lzma, os, sys, sysconfig, time
import numpy as np
import ctxmix as CX

TEXT = dict(nbits=8, orders=10, text=True, local_orders=(1, 2, 3, 4, 5, 6), local_text=(0, 1, 7), match=(4, 10), limit_g=255, limit_l=30,
            lr=0.02, opt="adagrad", apm=True, node_mixer=True)


def local_text(n):
    root = sysconfig.get_paths()["stdlib"]
    files = sorted(p for p in glob.glob(os.path.join(root, "*.py")))
    data = b"".join(open(p, "rb").read() for p in files)
    return data[:n]


def with_boundaries(sym, term):
    """The symbol stream with -1 where the compressor starts a new stream (after every terminator inside a stream)."""
    out, start, t = [-1], 0, list(term)
    for i, s in enumerate(sym):
        out.append(int(s))
        if t and i + 1 - start >= len(t) and list(sym[i + 1 - len(t):i + 1]) == t and i < len(sym) - 1:
            out.append(-1)
            start = i + 1
    return np.array(out, dtype=np.int32)


def main(n=1_500_000):
    data = local_text(n)
    sym = np.frombuffer(data, dtype=np.uint8).astype(np.int32)
    term = b"\nclass "
    ok = True
    for name, t, delayed in (("one stream, learning at once", b"", False), ("streams end at a marker, learning at once", term, False),
                             ("streams end at a marker, added to the tables when they end", term, True)):
        t0 = time.time()
        blob = CX.ContextMixer(**TEXT).compress(data, terminator=t, delayed=delayed)
        t1 = time.time()
        back = CX.ContextMixer(**TEXT).decompress(blob, terminator=t, delayed=delayed)
        t2 = time.time()
        same = bool(np.array_equal(back, sym))
        m = CX.ContextMixer(**TEXT)                       # the model's own code length for the same procedure
        m._build(n=len(sym))
        S = with_boundaries(sym, np.frombuffer(t, dtype=np.uint8))
        nats = m.fit(S, delayed=True) if delayed else m._run(S, None, 3)
        ideal = nats.sum() / np.log(2) / 8
        m.close()
        good = same and abs(len(blob) - 12 - ideal) < 0.0005 * ideal + 8
        ok &= good
        print(f"{name}: {len(data):,} -> {len(blob):,} bytes ({8*len(blob)/len(data):.4f} bits per character); model code length {ideal:,.1f} bytes; "
              f"decoded identical: {same}; {t1-t0:.1f}s to compress, {t2-t1:.1f}s to decompress  {'OK' if good else 'FAILED'}", flush=True)
    filt = [{"id": lzma.FILTER_LZMA2, "preset": 9 | lzma.PRESET_EXTREME}]
    print(f"for scale: xz -9e {len(lzma.compress(data, format=lzma.FORMAT_RAW, filters=filt)):,} bytes, bzip2 -9 {len(bz2.compress(data, 9)):,} bytes")
    # a damaged file must not decode to the same text
    bad = bytearray(blob)
    bad[len(bad) // 2] ^= 1
    back = CX.ContextMixer(**TEXT).decompress(bytes(bad), terminator=term, delayed=True)
    flipped = not np.array_equal(back, sym)
    print("one flipped bit changes the decoded text:", flipped)
    ok = ok and flipped                                       # checked, not only printed (30 November)
    print("ok" if ok else "FAILED")
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if main(int(sys.argv[1]) if len(sys.argv) > 1 else 1_500_000) else 1)
