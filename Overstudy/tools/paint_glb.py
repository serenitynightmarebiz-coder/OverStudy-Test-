#!/usr/bin/env python3
"""Bake a painted colour map into already-built GLBs.

gen_models.mjs owns the nine person_*.glb and seven interactable props, and paints
their maps itself. Everything else - 81 Blender-built props, 215 library variants
and 17 room shells - carries real UVs but a flat baseColorFactor, which is not how
the CC0 references are made: Kenney's tiles and the PSX soldier both put the colour
in a 64px map and leave the factor white.

This rewrites those materials in place: it appends a generated PNG to the binary
chunk and points baseColorTexture at it. Geometry, UVs and normals are untouched,
so it cannot open the shared-edge seams in a room shell the way crudify.py would.

The pattern mirrors tilePixel() in gen_models.mjs (same tuned amplitudes). Keep the
two in step if either is retuned - tools/texprobe.py measures the result.

Idempotent: materials that already have a baseColorTexture are skipped, and the
file is marked in asset.extras once painted.

Usage: python3 tools/paint_glb.py [--dry] <glb...|dir...>
"""
import json
import os
import re
import struct
import sys
import zlib

TILE_KINDS = ('plain', 'wood', 'cloth', 'plaster', 'metal')
MARK = 'x-overstudy-painted'


def kind_for(name):
    n = (name or '').lower()
    if any(k in n for k in ('wood', 'desk', 'shelf')):
        return 'wood'
    if any(k in n for k in ('cloth', 'linen', 'fabric', 'shirt', 'pants', 'duvet', 'curtain')):
        return 'cloth'
    if any(k in n for k in ('plaster', 'paper', 'skin', 'wall')):
        return 'plaster'
    if any(k in n for k in ('metal', 'black', 'shoe', 'iron', 'steel')):
        return 'metal'
    return 'plain'


def hash2(x, y, salt):
    v = (x * 12.9898 + y * 78.233 + salt * 37.719)
    v = (v * 43758.5453)
    return v - int(v if v >= 0 else v - 1) if False else (v - (v // 1))


def tile_value(kind, x, y):
    """Grey multiplier, matching tilePixel() in gen_models.mjs."""
    r = hash2(x, y, 1)
    p = hash2(x // 3, y // 3, 2)
    v = 224.0
    if kind == 'wood':
        import math
        v += math.sin(y * 0.26 + math.sin(x * 0.06) * 3.4) * 76
        v += (r - 0.5) * 10 + (p - 0.5) * 8
    elif kind == 'cloth':
        weave = ((x >> 2) + (y >> 2)) & 1
        v += 42 if weave else -38
        v += (r - 0.5) * 12
    elif kind == 'plaster':
        v += (hash2(x // 11, y // 11, 3) - 0.5) * 54 + (r - 0.5) * 8
    elif kind == 'metal':
        import math
        v += math.sin(x * 0.8) * 26 + (r - 0.5) * 14
    else:
        v += (r - 0.5) * 26 + (p - 0.5) * 16
    return min(255.0, max(96.0, v)) / 232.0


def painted_rgba(base, kind, s=64):
    import math
    peak = max(base) or 1.0                     # base is 0-255 here
    hi_mul = min(1.36, 248.0 / peak)
    lo_mul = 0.34
    out = bytearray()
    for y in range(s):
        out.append(0)                       # PNG filter byte: none
        for x in range(s):
            coarse = tile_value(kind, x, y)
            grain = (hash2(x * 1.7, y * 1.3, 7) - 0.5) * 0.16
            t = min(1.0, max(0.0, (coarse - 0.45) / 0.85 + grain + 0.5))
            mul = min(0.34 + (round(t * 27) / 27) * 1.02, hi_mul)
            for c in range(3):
                j = 0.94 + hash2(x * 1.3, y * 0.9, 11 + c) * 0.12
                lo, hi = base[c] * lo_mul, base[c] * hi_mul
                v = base[c] * mul * j
                v = lo + round(((v - lo) / (hi - lo)) * 8) / 8 * (hi - lo)
                v = min(255.0, max(0.0, v))
                out.append(int(round((v / 255.0) * 31) / 31 * 255))
            out.append(255)
    return bytes(out)


def png_bytes(raw, w, h):
    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data
                + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF))
    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9))
            + chunk(b'IEND', b''))


FORCE = False


def force_clear(js):
    ex = js.get('asset', {}).get('extras', {})
    for k in (MARK, 'x-overstudy-uvfix'):
        ex.pop(k, None)


def scale_positions(js, binc, h_factor, w_factor=1.0):
    """Scale every POSITION accessor in place (height and width) and fix the bounds."""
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


def load_glb(path):
    d = open(path, 'rb').read()
    magic, ver, total = struct.unpack_from('<III', d, 0)
    assert magic == 0x46546C67, path
    off, js, binc = 12, None, b''
    while off < total:
        ln, ty = struct.unpack_from('<II', d, off)
        body = d[off + 8:off + 8 + ln]
        if ty == 0x4E4F534A:
            js = json.loads(body)
        elif ty == 0x004E4942:
            binc = body
        off += 8 + ln + ((4 - ln % 4) % 4 if False else 0)
        if ln % 4:
            off += 4 - ln % 4
    return js, binc


def write_glb(path, js, binc):
    jb = json.dumps(js, separators=(',', ':')).encode()
    jb += b' ' * ((4 - len(jb) % 4) % 4)
    binc += b'\x00' * ((4 - len(binc) % 4) % 4)
    out = (struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(jb) + 8 + len(binc))
           + struct.pack('<II', len(jb), 0x4E4F534A) + jb
           + struct.pack('<II', len(binc), 0x004E4942) + binc)
    open(path, 'wb').write(out)


def paint(path, dry=False):
    js, binc = load_glb(path)
    if FORCE:
        force_clear(js)
    if js.get('asset', {}).get('extras', {}).get(MARK):
        return 0
    made, done = {}, 0
    for mat in js.get('materials', []):
        pbr = mat.setdefault('pbrMetallicRoughness', {})
        if 'baseColorTexture' in pbr:
            continue
        base = list(pbr.get('baseColorFactor', [1, 1, 1, 1]))[:3]
        kind = kind_for(mat.get('name'))
        key = (kind, tuple(round(c * 255) for c in base))
        if key not in made:
            made[key] = None
        done += 1
    if not made:
        js.setdefault('asset', {}).setdefault('extras', {})[MARK] = 1
        if not dry:
            write_glb(path, js, binc)
        return 0
    if dry:
        return done
    # append one PNG per (kind, colour)
    for key in made:
        raw = painted_rgba(key[1], key[0])
        img = png_bytes(raw, 64, 64)
        pad = b'\x00' * ((4 - len(binc) % 4) % 4)
        binc += pad
        js.setdefault('bufferViews', []).append(
            {'buffer': 0, 'byteOffset': len(binc), 'byteLength': len(img)})
        binc += img
        js.setdefault('images', []).append(
            {'bufferView': len(js['bufferViews']) - 1, 'mimeType': 'image/png',
             'name': '%s:%d,%d,%d' % (key[0], key[1][0], key[1][1], key[1][2])})
        js.setdefault('textures', []).append(
            {'sampler': 0, 'source': len(js['images']) - 1})
        made[key] = len(js['textures']) - 1
    if 'samplers' not in js:
        js['samplers'] = [{'magFilter': 9728, 'minFilter': 9986, 'wrapS': 10497,
                           'wrapT': 10497}]
    for mat in js.get('materials', []):
        pbr = mat.setdefault('pbrMetallicRoughness', {})
        if 'baseColorTexture' in pbr:
            continue
        base = list(pbr.get('baseColorFactor', [1, 1, 1, 1]))[:3]
        key = (kind_for(mat.get('name')), tuple(round(c * 255) for c in base))
        pbr['baseColorTexture'] = {'index': made[key]}
        pbr['baseColorFactor'] = [1, 1, 1, 1]
    struct_pad = (4 - len(binc) % 4) % 4
    binc += b'\x00' * struct_pad
    js['buffers'] = [{'byteLength': len(binc)}]
    js.setdefault('asset', {}).setdefault('extras', {})[MARK] = 1
    write_glb(path, js, binc)
    return done


TARGET_M_PER_TILE = float(os.environ.get('PAINT_M_PER_TILE', '0.33'))  # ~3 tiles/m, as gen_models.mjs


def _read_accessor(js, binc, idx):
    acc = js['accessors'][idx]
    bv = js['bufferViews'][acc['bufferView']]
    n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[acc['type']]
    base = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
    stride = bv.get('byteStride') or (4 * n)
    need = base + (acc['count'] - 1) * stride + 4 * n
    if need > len(binc):
        raise ValueError('accessor past end of buffer')
    return [struct.unpack_from('<%df' % n, binc, base + i * stride)
            for i in range(acc['count'])]


def _read_indices(js, binc, idx):
    acc = js['accessors'][idx]
    bv = js['bufferViews'][acc['bufferView']]
    fmt, size = {5121: ('<B', 1), 5123: ('<H', 2), 5125: ('<I', 4)}[acc['componentType']]
    base = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
    if base + acc['count'] * size > len(binc):
        raise ValueError('indices past end')
    return [struct.unpack_from(fmt, binc, base + i * size)[0] for i in range(acc['count'])]


def fix_uvs(path, dry=False):
    """Rescale UVs so one tile covers ~0.33 m.

    Blender-authored shells and library props carry sensible UV islands but no
    shared texel density: a wall face typically maps 0..1 across metres of surface,
    so a 64px map smears into flat blocks. The ratio is measured per primitive from
    real edge lengths (median, to shrug off degenerate tris) and applied uniformly.
    """
    js, binc = load_glb(path)
    if FORCE:
        force_clear(js)
    if js.get('asset', {}).get('extras', {}).get('x-overstudy-uvfix'):
        return 0
    patched, scales = [], []
    for mesh in js.get('meshes', []):
        for prim in mesh.get('primitives', []):
            at = prim.get('attributes', {})
            if 'POSITION' not in at or 'TEXCOORD_0' not in at:
                continue
            try:
                pos = _read_accessor(js, binc, at['POSITION'])
                uv = _read_accessor(js, binc, at['TEXCOORD_0'])
            except (ValueError, KeyError):
                continue                 # odd layout: leave this primitive alone
            try:
                idx = [i[0] for i in _read_accessor(js, binc, prim['indices'])] \
                    if 'indices' in prim else list(range(len(pos)))
            except (ValueError, KeyError):
                continue
            ratios = []
            for k in range(0, len(idx) - 2, 3):
                a, b, c = idx[k], idx[k + 1], idx[k + 2]
                for p, q in ((a, b), (b, c), (c, a)):
                    wl = sum((pos[p][i] - pos[q][i]) ** 2 for i in range(3)) ** 0.5
                    ul = ((uv[p][0] - uv[q][0]) ** 2 + (uv[p][1] - uv[q][1]) ** 2) ** 0.5
                    if wl > 1e-5 and ul > 1e-5:
                        ratios.append(wl / ul)
            if not ratios:
                continue
            ratios.sort()
            m_per_uv = ratios[len(ratios) // 2]
            scale = m_per_uv / TARGET_M_PER_TILE
            if 0.75 < scale < 1.34:
                continue                    # already close enough - do not churn
            scales.append(scale)
            acc = js['accessors'][at['TEXCOORD_0']]
            bv = js['bufferViews'][acc['bufferView']]
            n2 = 2
            base = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
            stride = bv.get('byteStride') or (4 * n2)
            patched.append((acc['bufferView'], base, stride, acc['count'], scale))
    if not scales:
        js.setdefault('asset', {}).setdefault('extras', {})['x-overstudy-uvfix'] = 1
        if not dry:
            write_glb(path, js, binc)
        return 0
    if dry:
        return len(scales)
    buf = bytearray(binc)
    for _, base, stride, count, scale in patched:
        for i in range(count):
            u, v = struct.unpack_from('<ff', buf, base + i * stride)
            struct.pack_into('<ff', buf, base + i * stride, u * scale, v * scale)
    js.setdefault('asset', {}).setdefault('extras', {})['x-overstudy-uvfix'] = 1
    write_glb(path, js, bytes(buf))
    return len(scales)


def upgrade_tile_size(path, dry=False):
    """Re-render our own painted maps at the current tile size.

    Images we generate are named '<kind>:<r>,<g>,<b>', which records exactly the
    hue they were painted from, so a bigger tile can be regenerated from the file
    itself without re-deriving the material. Foreign maps (the car and foliage
    packs) do not match that name and are left untouched.
    """
    js, binc = load_glb(path)
    new_for = {}
    for idx, im in enumerate(js.get('images', [])):
        m = re.match(r'^(plain|wood|cloth|plaster|metal):(\d+),(\d+),(\d+)$', im.get('name', ''))
        if not m:
            continue
        # already at the current size (a previous run got this far) - leave it
        bv = js['bufferViews'][im['bufferView']]
        off = bv.get('byteOffset', 0)
        if binc[off:off + 4] == b'\x89PNG' and struct.unpack('>I', binc[off + 16:off + 20])[0] >= 128:
            continue
        rgb = tuple(int(m.group(i)) for i in (2, 3, 4))
        raw = painted_rgba(rgb, m.group(1))
        img = png_bytes(raw, 128, 128)
        if dry:
            new_for[idx] = None
            continue
        pad = b'\x00' * ((4 - len(binc) % 4) % 4)
        binc += pad
        js.setdefault('bufferViews', []).append(
            {'buffer': 0, 'byteOffset': len(binc), 'byteLength': len(img)})
        binc += img
        js['images'].append({'bufferView': len(js['bufferViews']) - 1,
                             'mimeType': 'image/png', 'name': im['name']})
        js['textures'].append({'sampler': 0, 'source': len(js['images']) - 1})
        new_for[idx] = len(js['textures']) - 1
    if not new_for:
        return 0
    if dry:
        return len(new_for)
    # repoint every texture that referenced an old painted image
    old_to_tex = {}
    for t_i, tex in enumerate(js.get('textures', [])):
        old_to_tex.setdefault(tex.get('source'), t_i)
    remap = {}
    for old_img, new_tex in new_for.items():
        if old_img in old_to_tex:
            remap[old_to_tex[old_img]] = new_tex
    for mat in js.get('materials', []):
        pbr = mat.setdefault('pbrMetallicRoughness', {})
        bt = pbr.get('baseColorTexture')
        if bt and bt.get('index') in remap:
            bt['index'] = remap[bt['index']]
    js['buffers'] = [{'byteLength': len(binc) + ((4 - len(binc) % 4) % 4)}]
    write_glb(path, js, binc)
    return len(new_for)


def main():
    args = [a for a in sys.argv[1:]]
    global FORCE
    FORCE = '--force' in args
    args = [a for a in args if a != '--force']
    dry = '--dry' in args
    uvfix = '--fixuv' in args
    upgrade = '--upgrade' in args
    args = [a for a in args if a != '--upgrade']
    args = [a for a in args if a != '--fixuv']
    args = [a for a in args if a != '--dry']
    files = []
    for a in args:
        if os.path.isdir(a):
            files += sorted(os.path.join(a, f) for f in os.listdir(a) if f.endswith('.glb'))
        else:
            files.append(a)
    total = painted = 0
    for f in files:
        n = upgrade_tile_size(f, dry) if upgrade else (fix_uvs(f, dry) if uvfix else paint(f, dry))
        total += 1
        if n:
            painted += 1
    print('%d files, %d would be / were painted%s' % (total, painted, ' (dry)' if dry else ''))


if __name__ == '__main__':
    main()
