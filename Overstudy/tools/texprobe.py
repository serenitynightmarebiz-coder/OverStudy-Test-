#!/usr/bin/env python3
"""Measure CC0 reference textures so our procedural ones can match them.

Prints per file: pixel size, unique colours at 24-bit, unique colours at the
PS1's 15-bit depth, top-colour share, and mean luminance. The numbers that
matter for matching the look are the 15-bit colour count (a PS1 texture is a
short palette, not a gradient) and the mean luminance (PS1 horror textures are
dark).

Pure standard library: decodes non-interlaced 8-bit PNG via zlib only, because
Pillow is not installable in this sandbox.

Usage: python3 tools/texprobe.py <dir-or-files...>
"""
import glob
import os
import struct
import sys
import zlib


def decode_png(path):
    data = open(path, "rb").read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos, idat, meta = 8, [], None
    while pos < len(data):
        ln = struct.unpack_from(">I", data, pos)[0]
        typ = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            w, h, bd, ct, _, _, il = struct.unpack(">IIBBBBB", body)
            if bd != 8 or il:
                return None                      # only 8-bit, non-interlaced
            meta = (w, h, ct)
        elif typ == b"IDAT":
            idat.append(body)
        elif typ == b"IEND":
            break
        pos += 12 + ln
    if not meta:
        return None
    w, h, ct = meta
    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(ct)
    if ch is None:
        return None
    raw = zlib.decompress(b"".join(idat))
    stride = w * ch
    out, prev = [], bytearray(stride)
    p = 0
    for _ in range(h):
        f = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if f == 1:
            for i in range(ch, stride):
                line[i] = (line[i] + line[i - ch]) & 255
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                b = prev[i]
                c = prev[i - ch] if i >= ch else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        out.append(bytes(line))
        prev = line
    return w, h, ch, out


def probe(path):
    got = decode_png(path)
    if not got:
        return None
    w, h, ch, rows = got
    cols, cols15, lum = {}, {}, 0.0
    n = 0
    for r in rows:
        for i in range(0, len(r), ch):
            R, G, B = r[i], r[i + 1] if ch >= 3 else r[i], r[i + 2] if ch >= 3 else r[i]
            cols[(R, G, B)] = cols.get((R, G, B), 0) + 1
            cols15[(R >> 3, G >> 3, B >> 3)] = 1
            lum += 0.2126 * R + 0.7152 * G + 0.0722 * B
            n += 1
    top = max(cols.values()) / n
    return w, h, len(cols), len(cols15), top, lum / n / 255.0


def main():
    args = sys.argv[1:] or ["."]
    files = []
    for a in args:
        files += sorted(glob.glob(os.path.join(a, "*.png"))) if os.path.isdir(a) else [a]
    print(f"{'file':34s} {'size':11s} {'24bit':>6s} {'15bit':>6s} {'top%':>6s} {'lum':>5s}")
    agg = []
    for f in files:
        r = probe(f)
        if not r:
            continue
        w, h, c24, c15, top, lum = r
        agg.append((c15, lum))
        print(f"{os.path.basename(f)[:34]:34s} {f'{w}x{h}':11s} {c24:6d} {c15:6d}"
              f" {top*100:5.1f}% {lum:5.3f}")
    if agg:
        import statistics as st
        print(f"\n{len(agg)} files | 15-bit colours median "
              f"{st.median(c for c, _ in agg):.0f} "
              f"range {min(c for c, _ in agg)}-{max(c for c, _ in agg)} | "
              f"mean luminance median {st.median(l for _, l in agg):.3f}")


if __name__ == "__main__":
    main()
