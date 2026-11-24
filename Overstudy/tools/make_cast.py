"""Derive the nine-person cast from one CC0-style PS1 character.

The hand-built cast read as "one person in different shirts" and its anatomy was
weaker than any shipped PSX character we measured, so the cast is now built from
yugg0's *Male Character | PS1/PSX* (952 tris, one 256px atlas) by recolouring the
atlas regions and varying the build - the same duplication route the reference
packs themselves use.

The atlas is painted, not region-mapped, so the recolour is done by colour
classification rather than by UV rectangle: the shirt is the dominant saturated
hue, trousers and hair are the dark desaturated pixels, skin is the warm midtone.

Usage: python3 tools/make_cast.py <base.glb> <outdir>
"""
import colorsys
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paint_glb as pg
import texprobe


def hue_bucket(h, deg, span=40.0):
    d = abs(((h * 360.0) - deg + 180.0) % 360.0 - 180.0)
    return d <= span


# name, height, width, shirt hue (deg) or None, trouser value x, hair (sat, val), skin x
ROLES = [
    ('student',     1.64, 0.96, 226.0, 1.00, None,            1.00),  # blue shirt
    ('teacher',     1.70, 1.02,  30.0, 0.92, None,            1.00),  # ochre
    ('kid',         1.30, 0.90, 120.0, 0.95, None,            1.04),  # green
    ('parent',      1.72, 1.06, 280.0, 0.88, None,            1.00),  # violet
    ('guard',       1.78, 1.10,  20.0, 0.72, None,            0.98),  # dark security red
    ('invigilator', 1.68, 1.00,   0.0, 0.90, None,            1.00),  # grey-red
    ('shopkeeper',  1.66, 1.04, 165.0, 0.94, None,            1.02),  # teal
    ('old_man',     1.66, 0.98,  60.0, 0.96, (0.05, 0.72),    1.00),  # grey hair
    ('crowd',       1.69, 1.03, 208.0, 0.86, None,            0.96),  # crowd: muted blue-grey
]


def dominant_shirt(pixels, n):
    """The shirt hue is whatever saturated colour covers the most pixels."""
    counts = {}
    for i in range(0, n, 4 * 7):            # sample sparsely, the atlas is 256px
        r, g, b = pixels[i] / 255.0, pixels[i + 1] / 255.0, pixels[i + 2] / 255.0
        h, s, v = colorsys.rgb_to_hsv(r, g, b)
        if s < 0.35 or v < 0.15:
            continue
        key = int((h * 360.0) // 20) * 20
        counts[key] = counts.get(key, 0) + 1
    return max(counts, key=counts.get) if counts else 0


def recolour(pixels, n, shirt_deg, trouser_v, hair, skin_x):
    base_h = dominant_shirt(pixels, n)
    out = bytearray(pixels)
    for i in range(0, n, 4):
        r, g, b = pixels[i] / 255.0, pixels[i + 1] / 255.0, pixels[i + 2] / 255.0
        h, s, v = colorsys.rgb_to_hsv(r, g, b)
        if hue_bucket(h, base_h, 26.0) and s > 0.30 and v > 0.12:
            nh = shirt_deg / 360.0
            # Muted, not neon: a base whose shirt/legs are highly saturated
            # produced lime-green legs once the hue was shifted, which reads as
            # a colour mistake rather than as clothing.
            ns = min(0.42, s * 0.85)
            nv = v
        elif hair and v < 0.30 and s < 0.35:
            nh, ns, nv = hair[0], hair[1], hair[1] * 0.9 + v * 0.4
        elif s < 0.22 and 0.05 < v < 0.40:
            nh, ns, nv = h, s, min(1.0, v * trouser_v)
        else:
            nh, ns, nv = h, s, min(1.0, v * skin_x)
        nr, ng, nb = colorsys.hsv_to_rgb(nh, ns, nv)
        # Global mute. Some base atlases keep large fully-saturated blocks (a
        # lime shoe region, an orange trim); recolouring the shirt hue does not
        # touch them and they arrive in game as neon feet against a dark room.
        oh, os_, ov = colorsys.rgb_to_hsv(nr, ng, nb)
        nr, ng, nb = colorsys.hsv_to_rgb(oh, min(os_, 0.45), min(ov, 0.66))
        out[i] = int(nr * 255)
        out[i + 1] = int(ng * 255)
        out[i + 2] = int(nb * 255)
    return bytes(out)


def scale_mesh(js, binc, h_factor, w_factor):
    """Scale positions in place so each role has its own build."""
    binc = bytearray(binc)
    for mesh in js['meshes']:
        for prim in mesh['primitives']:
            acc = js['accessors'][prim['attributes']['POSITION']]
            bv = js['bufferViews'][acc['bufferView']]
            off = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
            data = bytearray(binc[off:off + acc['count'] * 12])
            for k in range(acc['count']):
                x, y, z = struct.unpack_from('<3f', data, k * 12)
                struct.pack_into('<3f', data, k * 12, x * w_factor, y * h_factor, z * w_factor)
            binc[off:off + len(data)] = data
            acc['min'] = [acc['min'][0] * w_factor, acc['min'][1] * h_factor, acc['min'][2] * w_factor]
            acc['max'] = [acc['max'][0] * w_factor, acc['max'][1] * h_factor, acc['max'][2] * w_factor]
    return bytes(binc)


def main():
    base, outdir = sys.argv[1], sys.argv[2]
    js, binc = pg.load_glb(base)
    img = js['images'][0]
    bv = js['bufferViews'][img['bufferView']]
    off = bv.get('byteOffset', 0)
    open('/tmp/_cast_atlas.png', 'wb').write(binc[off:off + bv['byteLength']])
    w, h, ch, rows = texprobe.decode_png('/tmp/_cast_atlas.png')
    flat = b''.join(rows)
    if ch == 3:                       # png_bytes writes RGBA, so widen here
        pixels = bytearray(w * h * 4)
        for i in range(w * h):
            pixels[i * 4:i * 4 + 3] = flat[i * 3:i * 3 + 3]
            pixels[i * 4 + 3] = 255
    elif ch == 4:
        pixels = bytearray(flat)
    else:
        raise SystemExit('unsupported channels %d' % ch)
    n = w * h * 4
    base_h = dominant_shirt(pixels, n)
    print('CAST base shirt hue %d deg, atlas %dx%d' % (base_h, w, h))

    for name, height, width, shirt_deg, trouser_v, hair, skin_x in ROLES:
        j, b = pg.load_glb(base)
        raw = recolour(pixels, n, shirt_deg, trouser_v, hair, skin_x)
        # png_bytes compresses whatever it is handed, so the per-row filter byte
        # has to be part of the data: without it every row is one byte short.
        stride = w * 4
        png = pg.png_bytes(b''.join(b'\x00' + raw[r:r + stride] for r in range(0, n, stride)), w, h)
        pad = b'\x00' * ((4 - len(b) % 4) % 4)
        b += pad
        j['bufferViews'].append({'buffer': 0, 'byteOffset': len(b), 'byteLength': len(png)})
        b += png
        j['images'].append({'bufferView': len(j['bufferViews']) - 1,
                            'mimeType': 'image/png', 'name': 'atlas:' + name})
        j['textures'].append({'sampler': 0, 'source': len(j['images']) - 1})
        for mat in j['materials']:
            pbr = mat.setdefault('pbrMetallicRoughness', {})
            pbr['baseColorFactor'] = [1.0, 1.0, 1.0, 1.0]
            pbr['baseColorTexture'] = {'index': len(j['textures']) - 1}
            pbr['metallicFactor'] = 0.0
            pbr['roughnessFactor'] = 0.95
        b = scale_mesh(j, b, height / 1.75, width)
        j['buffers'] = [{'byteLength': len(b) + ((4 - len(b) % 4) % 4)}]
        dst = os.path.join(outdir, 'person_%s.glb' % name)
        pg.write_glb(dst, j, b)
        print('CAST %-12s h=%.2f %6d bytes' % (name, height, os.path.getsize(dst)))


if __name__ == '__main__':
    main()
