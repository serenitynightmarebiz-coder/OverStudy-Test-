// OVERSTUDY model generator - writes GLB 2.0 directly, no dependencies.
//
// Conventions (design/MODEL-PLAN.md):
//   +Y up, +Z front, origin at BASE CENTRE (sits on y=0)
//   props: largest horizontal dimension normalised to ~1.0 (engine scales by
//          radius * 2.2), rooms: real metres, scale 1.0
//   40-400 tris, flat-shaded facets, 1-3 flat materials, no textures/PBR
//
// Usage: node tools/gen_models.mjs [--props] [--rooms] [--all]
// Default: --props (the 7 interactable kinds interact.cpp loads by name).

import fs from 'fs';
import zlib from 'node:zlib';
import path from 'path';

// Resolve from this file, not the CWD: running from inside Overstudy/ used to
// write a second tree at Overstudy/Overstudy/assets/ that nothing loads.
const HERE = path.dirname(new URL(import.meta.url).pathname);
const ROOT = path.resolve(HERE, '../..');          // repo root
const OUT_PROPS = path.join(ROOT, 'Overstudy/assets/models');
const OUT_ROOMS = path.join(ROOT, 'Overstudy/assets/rooms');
const OUT_LIB = path.join(ROOT, 'Overstudy/assets/library');

// ---------------------------------------------------------------- mesh build
// Flat-shaded: every triangle gets its own 3 vertices and a face normal. That is
// what makes facets read on a PS1 model; smoothing would erase the look.
class Mesh {
  constructor() { this.tris = []; this.mats = []; }
  mat(name, r, g, b) {
    let i = this.mats.findIndex((m) => m.name === name);
    if (i < 0) { this.mats.push({ name, c: [r / 255, g / 255, b / 255] }); i = this.mats.length - 1; }
    return i;
  }
  // a triangle with a computed face normal
  tri(a, b, c, mi) {
    const u = [b[0] - a[0], b[1] - a[1], b[2] - a[2]];
    const v = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
    let n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
    const l = Math.hypot(...n) || 1;
    n = [n[0] / l, n[1] / l, n[2] / l];
    this.tris.push({ a, b, c, n, mi });
  }
  // axis-aligned box from min corner, flat-shaded 6 faces (12 tris)
  box(x0, y0, z0, x1, y1, z1, mi) {
    const p = [
      [x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
      [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1],
    ];
    const F = [
      [4, 5, 6, 7], [1, 0, 3, 2],   // +z, -z
      [5, 1, 2, 6], [0, 4, 7, 3],   // +x, -x
      [7, 6, 2, 3], [0, 1, 5, 4],   // +y, -y
    ];
    for (const [a, b, c, d] of F) {
      this.tri(p[a], p[b], p[c], mi);
      this.tri(p[a], p[c], p[d], mi);
    }
  }
  // convex quad, wound a-b-c-d (gable roof planes, silhouettes)
  quad(a, b, c, d, mi) { this.tri(a, b, c, mi); this.tri(a, c, d, mi); }
  // centred box helper
  cbox(cx, cy, cz, w, h, d, mi) {
    this.box(cx - w / 2, cy - h / 2, cz - d / 2, cx + w / 2, cy + h / 2, cz + d / 2, mi);
  }
  // tapered hexahedron: a rect (w0,d0) at y0 and a rect (w1,d1) at y1, each end
  // with its own centre. A PS1 body is a faceted prism, not stacked cubes: the
  // taper is the whole difference between shoulders/waist and a Minecraft slab.
  // Same 12 tris as box(), so it costs nothing.
  taper(cx, y0, y1, w0, d0, w1, d1, mi, x1 = cx, z0 = 0, z1 = 0) {
    const b = [
      [cx - w0 / 2, y0, z0 - d0 / 2], [cx + w0 / 2, y0, z0 - d0 / 2],
      [cx + w0 / 2, y0, z0 + d0 / 2], [cx - w0 / 2, y0, z0 + d0 / 2],
    ];
    const t = [
      [x1 - w1 / 2, y1, z1 - d1 / 2], [x1 + w1 / 2, y1, z1 - d1 / 2],
      [x1 + w1 / 2, y1, z1 + d1 / 2], [x1 - w1 / 2, y1, z1 + d1 / 2],
    ];
    this.quad(b[3], b[2], t[2], t[3], mi);
    this.quad(b[1], b[0], t[0], t[1], mi);
    this.quad(b[2], b[1], t[1], t[2], mi);
    this.quad(b[0], b[3], t[3], t[0], mi);
    this.quad(t[3], t[2], t[1], t[0], mi);
    this.quad(b[0], b[1], b[2], b[3], mi);
  }
  // n-sided prism (cylindert grain = (hae) along +Y, centred on (cx,cz)
  cyl(cx, cz, y0, y1, r0, r1, segs, mi, cap = true) {
    const ring = (y, r) => {
      const o = [];
      for (let i = 0; i < segs; i++) {
        const t = (i / segs) * Math.PI * 2;
        o.push([cx + Math.cos(t) * r, y, cz + Math.sin(t) * r]);
      }
      return o;
    };
    const A = ring(y0, r0), B = ring(y1, r1);
    for (let i = 0; i < segs; i++) {
      const j = (i + 1) % segs;
      this.tri(A[i], B[i], B[j], mi);
      this.tri(A[i], B[j], A[j], mi);
    }
    if (cap) {
      const cA = [cx, y0, cz], cB = [cx, y1, cz];
      for (let i = 0; i < segs; i++) {
        const j = (i + 1) % segs;
        this.tri(cA, A[j], A[i], mi);
        this.tri(cB, B[i], B[j], mi);
      }
    }
  }
  // scale every vertex: used to normalise a prop to ~1.0 horizontal
  scale(s) { for (const t of this.tris) for (const k of ['a', 'b', 'c']) t[k] = t[k].map((v) => v * s); return this; }
  horiz() {
    let x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9;
    for (const t of this.tris) for (const k of ['a', 'b', 'c']) {
      x0 = Math.min(x0, t[k][0]); x1 = Math.max(x1, t[k][0]);
      z0 = Math.min(z0, t[k][2]); z1 = Math.max(z1, t[k][2]);
    }
    return Math.max(x1 - x0, z1 - z0);
  }
  height() {
    let y0 = 1e9, y1 = -1e9;
    for (const t of this.tris) for (const k of ['a', 'b', 'c']) {
      y0 = Math.min(y0, t[k][1]); y1 = Math.max(y1, t[k][1]);
    }
    return y1 - y0;
  }
  tris_n() { return this.tris.length; }
}


// ---------------------------------------------------------------- texture
// A small painted tile set, in place of the single grain map: each surface
// family gets a 64px pattern with its own structure (wood grain runs, woven
// cloth, blotchy plaster, brushed metal), quantised into the measured PS1 band
// of "a few flat shades plus speckle". Tiles stay near-grey on purpose - the
// material's baseColorFactor supplies the hue, so one tile serves every wood
// tone and the palette stays under control.
const TILE_NAMES = ['plain', 'wood', 'cloth', 'plaster', 'metal'];

function tileIndex(kind) {
  const i = TILE_NAMES.indexOf(kind);
  return i < 0 ? 0 : i;
}

// Map a material name onto a tile family. Materials are named in the recipes
// (wood_dark, cloth_dark, linen, metal_dark, skin, shirt, pants ...), so the
// name is enough - no extra field in every recipe.
function tileFor(name) {
  const n = (name || '').toLowerCase();
  if (n.includes('wood') || n.includes('desk') || n.includes('shelf')) return 'wood';
  if (n.includes('cloth') || n.includes('linen') || n.includes('fabric') ||
      n.includes('shirt') || n.includes('pants') || n.includes('duvet')) return 'cloth';
  if (n.includes('plaster') || n.includes('paper') || n.includes('skin')) return 'plaster';
  if (n.includes('metal') || n.includes('black') || n.includes('shoe')) return 'metal';
  return 'plain';
}

function hash2(x, y, salt) {
  const v = Math.sin(x * 12.9898 + y * 78.233 + salt * 37.719) * 43758.5453;
  return v - Math.floor(v);
}

function tilePixel(kind, x, y) {
  const r = hash2(x, y, 1), p = hash2(Math.floor(x / 3), Math.floor(y / 3), 2);
  let v = 224;
  // Amplitudes are large on purpose: these maps multiply an already-dark base
  // colour at 240 internal lines, so a timid +-10% pattern is invisible in game.
  if (kind === 'wood') {
    // growth rings: long horizontal runs with a slow vertical wave
    // ~22px rings: coarse enough to survive the 240-line internal resolution
    v += Math.sin(y * 0.26 + Math.sin(x * 0.06) * 3.4) * 76;   // rings dominate
    v += (r - 0.5) * 10 + (p - 0.5) * 8;
  } else if (kind === 'cloth') {
    const weave = ((x >> 2) + (y >> 2)) & 1;        // 4px blocks, not 2px
    v += weave ? 42 : -38;
    v += (r - 0.5) * 12;
  } else if (kind === 'plaster') {
    v += (hash2(Math.floor(x / 5), Math.floor(y / 5), 3) - 0.5) * 66 + (r - 0.5) * 12;
  } else if (kind === 'metal') {
    v += Math.sin(x * 0.8) * 26 + (r - 0.5) * 14;
  } else {
    v += (r - 0.5) * 26 + (p - 0.5) * 16;
  }
  v = Math.min(255, Math.max(96, v));
  return Math.round((v / 255) * 31) / 31 * 255;      // 5-bit, like the reference
}

// A PAINTED tile, the way the CC0 references are made: the colour lives in the
// texture, not in baseColorFactor. Measured off Kenney's pack and the PSX
// soldier, a reference map is 64px with ~32 flat shades at 15-bit and no single
// colour owning more than a few percent of the pixels - so the surface reads as
// painted-on grain rather than as a flat fill with noise on top.
function paintedTilePNG(base, kind, S = 64) {
  const px = Buffer.alloc(S * S * 4);
  for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
    // Structure from the family pattern, then 1px speckle on top: the measured
    // CC0 maps have irregular grain, no dominant fill, and ~32 shades total, so
    // the speckle is what keeps one shade from covering the whole surface.
    const coarse = tilePixel(kind, x, y) / 232;
    const grain = (hash2(x * 1.7, y * 1.3, 7) - 0.5) * 0.40;
    const t = Math.min(1, Math.max(0, (coarse - 0.45) / 0.85 + grain + 0.5));
    // A WIDE multiplier range is what buys shade count here. The reference maps
    // average 0.71 luminance and so span every 5-bit step; our albedo sits in the
    // project's dark band (0.055-0.62), where a 0.6-1.08 range collapses to a
    // handful of 5-bit values. Pushing to 0.34-1.36 recovers the range without
    // brightening the materials themselves.
    const mul = 0.34 + (Math.round(t * 27) / 27) * 1.02;   // 28 discrete shades
    const o = (y * S + x) * 4;
    // Per-channel jitter. Scaling all three channels by one number is a single
    // degree of freedom, so a dark base collapses to ~10 shades however wide the
    // range is; painted maps vary hue per pixel, which is where a reference map's
    // 30-odd colours come from.
    // Quantise each channel onto a 9-step ladder spanning THIS material's own
    // range. A fixed shared palette snaps a narrow value band back onto a few
    // entries and one fill takes over the surface; a per-channel ladder keeps the
    // shade count while staying inside the material's hue and value band.
    const peak = Math.max(base[0], base[1], base[2]) || 1;
    const hiMul = Math.min(1.36, 248 / peak);
    const loMul = 0.34;
    const m = Math.min(mul, hiMul);               // never clamp into flat white
    for (let c = 0; c < 3; c++) {
      const j = 0.94 + hash2(x * 1.3, y * 0.9, 11 + c) * 0.12;   // per-channel
      const lo = base[c] * loMul, hi = base[c] * hiMul;
      let v = base[c] * m * j;
      v = lo + Math.round(((v - lo) / (hi - lo)) * 8) / 8 * (hi - lo);
      v = Math.min(255, Math.max(0, v));
      px[o + c] = Math.round((v / 255) * 31) / 31 * 255;   // 5-bit, like PS1
    }
    px[o + 3] = 255;
  }
  return png(px, S, S);
}

function png(px, w, h) {
  const raw = Buffer.alloc((w * 4 + 1) * h);
  for (let y = 0; y < h; y++) {
    raw[y * (w * 4 + 1)] = 0;                                    // filter: none
    px.copy(raw, y * (w * 4 + 1) + 1, y * w * 4, (y + 1) * w * 4);
  }
  const idat = zlib.deflateSync(raw, { level: 9 });
  const chunk = (type, data) => {
    const len = Buffer.alloc(4); len.writeUInt32BE(data.length, 0);
    const td = Buffer.concat([Buffer.from(type, 'ascii'), data]);
    const crc = Buffer.alloc(4); crc.writeUInt32BE(crc32(td) >>> 0, 0);
    return Buffer.concat([len, td, crc]);
  };
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4);
  ihdr[8] = 8; ihdr[9] = 6; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
                        chunk('IHDR', ihdr), chunk('IDAT', idat), chunk('IEND', Buffer.alloc(0))]);
}

let crcTable = null;
function crc32(buf) {
  if (!crcTable) {
    crcTable = new Int32Array(256);
    for (let n = 0; n < 256; n++) {
      let c = n;
      for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
      crcTable[n] = c;
    }
  }
  let c = ~0;
  for (let i = 0; i < buf.length; i++) c = crcTable[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  return ~c;
}

// ---------------------------------------------------------------- glb writer
function writeGLB(file, mesh, name) {
  // group triangles by material into primitives
  const groups = mesh.mats.map(() => []);
  mesh.tris.forEach((t) => groups[t.mi].push(t));

  const bin = [];          // growing byte arrays
  const push = (arr) => { const off = bin.flat().length; bin.push(arr); return off; };
  let byteLen = 0;
  const buffers = [];
  const addBuf = (typed, target) => {
    const buf = Buffer.from(typed.buffer, typed.byteOffset, typed.byteLength);
    const pad = (4 - (buf.length % 4)) % 4;
    const entry = Buffer.concat([buf, Buffer.alloc(pad)]);
    buffers.push({ data: entry, len: buf.length, target });
    return entry.length;
  };

  const accessors = [], bufferViews = [], primitives = [];
  let vOff = 0, iOff = 0;

  groups.forEach((tris, mi) => {
    if (!tris.length) return;
    const pos = new Float32Array(tris.length * 9);
    const nrm = new Float32Array(tris.length * 9);
    const uvs = new Float32Array(tris.length * 6);
    const idx = new Uint16Array(tris.length * 3);
    tris.forEach((t, k) => {
      [t.a, t.b, t.c].forEach((p, q) => {
        pos[(k * 3 + q) * 3 + 0] = p[0];
        pos[(k * 3 + q) * 3 + 1] = p[1];
        pos[(k * 3 + q) * 3 + 2] = p[2];
        nrm[(k * 3 + q) * 3 + 0] = t.n[0];
        nrm[(k * 3 + q) * 3 + 1] = t.n[1];
        nrm[(k * 3 + q) * 3 + 2] = t.n[2];
        idx[k * 3 + q] = k * 3 + q;
        // Planar projection chosen by the face's dominant normal axis. The GLBs
        // had no UVs at all, so no texture could ever be sampled; this gives
        // every triangle a sane unwrap without a real UV editor.
        const n0 = t.n[0], n1 = t.n[1], n2 = t.n[2];
        const ax = Math.abs(n0), ay = Math.abs(n1), az = Math.abs(n2);
        const k4 = 3.0;                    // ~3 tiles per metre
        let u, v;
        if (ax >= ay && ax >= az) { u = p[2]; v = p[1]; }
        else if (ay >= az) { u = p[0]; v = p[2]; }
        else { u = p[0]; v = p[1]; }
        uvs[(k * 3 + q) * 2 + 0] = u * k4;
        uvs[(k * 3 + q) * 2 + 1] = v * k4;
      });
    });
    const vCount = tris.length * 3;

    const posLen = addBuf(pos, 34962);
    bufferViews.push({ buffer: 0, byteOffset: vOff, byteLength: posLen, target: 34962 });
    accessors.push({ bufferView: bufferViews.length - 1, componentType: 5126, count: vCount, type: 'VEC3',
                     min: [Math.min(...pos.filter((_, i) => i % 3 === 0)), Math.min(...pos.filter((_, i) => i % 3 === 1)), Math.min(...pos.filter((_, i) => i % 3 === 2))],
                     max: [Math.max(...pos.filter((_, i) => i % 3 === 0)), Math.max(...pos.filter((_, i) => i % 3 === 1)), Math.max(...pos.filter((_, i) => i % 3 === 2))] });
    const aPos = accessors.length - 1;
    vOff += posLen;

    const nrmLen = addBuf(nrm, 34962);
    bufferViews.push({ buffer: 0, byteOffset: vOff, byteLength: nrmLen, target: 34962 });
    accessors.push({ bufferView: bufferViews.length - 1, componentType: 5126, count: vCount, type: 'VEC3' });
    const aNrm = accessors.length - 1;
    vOff += nrmLen;

    const uvLen = addBuf(uvs, 34962);
    bufferViews.push({ buffer: 0, byteOffset: vOff, byteLength: uvLen, target: 34962 });
    accessors.push({ bufferView: bufferViews.length - 1, componentType: 5126, count: vCount, type: 'VEC2' });
    const aUv = accessors.length - 1;
    vOff += uvLen;

    const idxLen = addBuf(idx, 34963);
    bufferViews.push({ buffer: 0, byteOffset: vOff, byteLength: idxLen, target: 34963 });
    accessors.push({ bufferView: bufferViews.length - 1, componentType: 5123, count: tris.length * 3, type: 'SCALAR' });
    const aIdx = accessors.length - 1;
    vOff += idxLen;

    primitives.push({ attributes: { POSITION: aPos, NORMAL: aNrm, TEXCOORD_0: aUv }, indices: aIdx, material: mi });
  });

  // One painted map PER MATERIAL, as the CC0 references do (the soldier carries
  // 5 materials with their own maps). Materials that share both surface family
  // and colour share a map, so a prop still ships 2-5 images, not 20.
  const matTile = mesh.mats.map((m) => {
    const kind = tileFor(m.name);
    const rgb = m.c.map((c) => Math.round(c * 255));   // 0-255, see paintedTilePNG
    return { kind, rgb, key: kind + ':' + rgb.join(',') };
  });
  const texKeys = [...new Set(matTile.map((t) => t.key))];
  const texView = texKeys.map((key) => {
    const t = matTile.find((q) => q.key === key);
    const img = paintedTilePNG(t.rgb, t.kind);
    const pad = Buffer.alloc((4 - (img.length % 4)) % 4);
    const off = vOff;
    buffers.push({ data: Buffer.concat([img, pad]), len: img.length });
    bufferViews.push({ buffer: 0, byteOffset: off, byteLength: img.length });
    vOff += img.length + pad.length;
    return bufferViews.length - 1;
  });
  const tileIndexInGltf = {};
  matTile.forEach((t) => { tileIndexInGltf[t.key] = texKeys.indexOf(t.key); });
  const binBuf = Buffer.concat(buffers.map((b) => b.data));
  const gltf = {
    asset: { version: '2.0', generator: 'overstudy gen_models.mjs' },
    scene: 0,
    scenes: [{ nodes: [0], name }],
    nodes: [{ mesh: 0, name }],
    meshes: [{ name, primitives }],
    materials: mesh.mats.map((m, i) => ({
      name: m.name,
      pbrMetallicRoughness: {
        // White: the painted map above owns the colour, exactly as in the
        // CC0 set. Keeping a tint here would double-darken every surface.
        baseColorFactor: [1, 1, 1, 1],
        baseColorTexture: { index: tileIndexInGltf[matTile[i].key] },
        metallicFactor: 0, roughnessFactor: 1,
      },
      doubleSided: false,
    })),
    images: texView.map((bv, i) => ({ bufferView: bv, mimeType: 'image/png', name: texKeys[i] })),
    samplers: [{ magFilter: 9728, minFilter: 9984, wrapS: 10497, wrapT: 10497 }],
    textures: texView.map((_, i) => ({ sampler: 0, source: i })),
    accessors, bufferViews,
    buffers: [{ byteLength: binBuf.length }],
  };
  let json = Buffer.from(JSON.stringify(gltf), 'utf8');
  const jpad = (4 - (json.length % 4)) % 4;
  json = Buffer.concat([json, Buffer.alloc(jpad, 0x20)]);
  const bpad = (4 - (binBuf.length % 4)) % 4;
  const binOut = Buffer.concat([binBuf, Buffer.alloc(bpad)]);

  const chunk = (type, data) => {
    const h = Buffer.alloc(8);
    h.writeUInt32LE(data.length, 0); h.writeUInt32LE(type, 4);
    return Buffer.concat([h, data]);
  };
  const body = Buffer.concat([chunk(0x4e4f534a, json), chunk(0x004e4942, binOut)]);
  const head = Buffer.alloc(12);
  head.writeUInt32LE(0x46546c67, 0); head.writeUInt32LE(2, 4); head.writeUInt32LE(12 + body.length, 8);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, Buffer.concat([head, body]));
  return mesh.tris_n();
}

// ---------------------------------------------------------------- palette
// Reference-grounded crush, after Bad Parenting 101 / Pikabuu: dirty, dark,
// desaturated, warm-cast, 5-bit colour - the same rule tools/retint.py applies
// to fetched GLBs, so generator output and retinted assets read as one set.
// Muted everywhere is what makes a single jarring accent (ACCENT) land.
function psi(r, g, b) {
  const d = 0.62;                                  // desaturate toward luminance
  const l = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
  let v = [r, g, b].map((c) => (c / 255) * (1 - d) + l * d);
  const lum = 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
  const target = Math.min(0.62, Math.max(0.055, lum));   // luminance band
  const k = lum > 1e-4 ? target / lum : 1;
  v = [v[0] * k * 1.06, v[1] * k * 1.0, v[2] * k * 0.92]; // warm cast
  return v.map((x) => Math.round(Math.min(1, Math.max(0, x)) * 31) / 31 * 255);
}

// Hand-authored irregularity. Pikabuu / Bad Parenting props are NOT clean
// symmetric low-poly: bands are wavy and inconsistent, legs are mismatched,
// shelves sit crooked. w() gives a repeatable wobble so rebuilds stay stable.
function w(i, amp) {
  const x = Math.sin(i * 12.9898) * 43758.5453;
  return (x - Math.floor(x) - 0.5) * 2 * amp;
}

const C = {
  woodDark: psi(92, 68, 48),
  wood: psi(126, 96, 66),
  woodLight: psi(158, 126, 92),
  metal: psi(104, 104, 110),
  metalDark: psi(72, 74, 80),
  white: psi(214, 210, 200),
  paper: psi(226, 220, 204),
  cloth: psi(96, 92, 104),
  clothDark: psi(64, 62, 74),
  green: psi(72, 104, 68),
  greenDark: psi(52, 78, 52),
  soil: psi(64, 48, 38),
  black: psi(34, 32, 34),
  shade: psi(206, 178, 118),
  plastic: psi(86, 88, 92),
  blue: psi(64, 82, 112),
  // the ONE jarring accent, kept hot on purpose (Mr Red Face rule): the exam
  red: [148, 60, 54],
};

// ---------------------------------------------------------------- prop recipes
// Each recipe authors in REAL METRES, then the prop is normalised so its largest
// horizontal dimension is 1.0 - the engine multiplies by radius * 2.2.
const RECIPES = {
  // A desk reads by silhouette: thick top with overhang, chunky legs, a drawer
  // and a modesty panel. 100-400 tris, every face flat.
  desk(m) {
    const wd = m.mat('wood_dark', ...C.woodDark);
    const wl = m.mat('wood', ...C.wood);
    const mt = m.mat('metal', ...C.metalDark);
    m.cbox(0, 0.615, 0, 0.92, 0.05, 0.54, wl);            // top
    // front lip in three uneven segments - a wavy band, not a crisp chamfer
    for (let i = 0; i < 3; i++)
      m.cbox(-0.30 + i * 0.30 + w(i, 0.01), 0.583 + w(i + 3, 0.006), 0,
             0.30, 0.03 + w(i + 7, 0.008), 0.50, wd);
    m.cbox(0, 0.30, -0.235, 0.72, 0.44, 0.02, wd);        // modesty panel
    // legs: mismatched thickness and slightly uneven stance (lopsided)
    const legs = [[-0.40, -0.24, 0.055], [0.41, -0.23, 0.048],
                  [-0.39, 0.24, 0.062], [0.40, 0.23, 0.052]];
    legs.forEach(([sx, sz, th], i) =>
      m.cbox(sx + w(i, 0.006), 0.27 + w(i + 9, 0.008), sz, th, 0.55, th, wd));
    // three drawer bands at uneven heights and widths, one sitting proud
    const drawers = [[-0.26, 0.46, 0.26, 0.13], [0.02, 0.44, 0.22, 0.15],
                     [0.29, 0.42, 0.20, 0.12]];
    drawers.forEach(([dx, dy, dw, dh], i) => {
      m.cbox(dx, dy, 0.215 + (i === 2 ? 0.018 : 0), dw, dh, 0.035, wd);
      m.cbox(dx, dy, 0.238, dw * 0.32, 0.018, 0.02, mt);   // uneven handles
    });
  },
  // Chair: the back is two uprights and three slats, not a slab - that is the
  // shape that reads as furniture at PSX resolution.
  chair(m) {
    const wd = m.mat('wood_dark', ...C.woodDark);
    const wl = m.mat('wood', ...C.wood);
    m.cbox(0.005, 0.455, 0, 0.46, 0.045, 0.46, wl);       // seat, a touch off
    m.cbox(0, 0.432, 0, 0.40, 0.03, 0.40, wd);            // seat rail
    // legs mismatched: one thicker, one splayed slightly wider
    const legs = [[-0.195, 0.215, 0.05], [0.20, 0.21, 0.058],
                  [-0.205, -0.21, 0.046], [0.195, -0.215, 0.054]];
    legs.forEach(([sx, sz, th], i) =>
      m.cbox(sx, 0.215 + w(i + 2, 0.006), sz, th, 0.43, th, wd));
    // back uprights at different heights (it is not square, and should not be)
    m.cbox(-0.185, 0.70, -0.20, 0.05, 0.52, 0.05, wd);
    m.cbox(0.19, 0.665, -0.205, 0.045, 0.44, 0.045, wd);
    // three slats, unevenly spaced and unevenly thick
    for (let i = 0; i < 3; i++)
      m.cbox(0.002 + w(i, 0.006), 0.60 + i * 0.135 + w(i + 5, 0.01), -0.203,
             0.40, 0.038 + w(i + 8, 0.012), 0.035, wd);
  },

  // Lamp: heavy base, thin stem, open cone shade with a bright lip.
  lamp(m) {
    const mt = m.mat('metal', ...C.metalDark);
    const sh = m.mat('shade', ...C.shade);
    // base and pole are subtly off-true: nothing on a desk lamp sits square
    m.cyl(0.004, 0, 0, 0.038, 0.152, 0.126, 12, mt);
    m.cyl(0.004, 0, 0.038, 0.055, 0.042, 0.030, 8, mt);
    m.cyl(0, 0, 0.055, 0.19, 0.017, 0.016, 6, mt);        // stem, leans
    m.cyl(0.010, 0.004, 0.19, 0.33, 0.016, 0.015, 6, mt);
    m.cyl(0.014, 0.006, 0.30, 0.345, 0.05, 0.05, 10, mt); // collar
    // shade: asymmetric, wider on one side, with a visible dent
    m.cyl(0.016, 0.008, 0.335, 0.505, 0.070, 0.172, 14, sh, false);
    m.cyl(0.016, 0.008, 0.497, 0.509, 0.172, 0.150, 14, sh, false);
    m.cbox(0.055, 0.44, 0.118, 0.055, 0.045, 0.02, sh);   // dent
  },
  // Bookshelf: carcass, back panel, four shelves, ten irregular books, some
  // leaning - the unevenness is what makes it a shelf and not a box.
  bookshelf(m) {
    const wd = m.mat('wood_dark', ...C.woodDark);
    const wl = m.mat('wood', ...C.wood);
    const pp = m.mat('paper', ...C.paper);
    m.cbox(-0.47, 0.98, 0, 0.06, 1.96, 0.34, wd);          // sides
    m.cbox(0.47, 0.98, 0, 0.06, 1.96, 0.34, wd);
    m.cbox(0, 0.03, 0, 1.00, 0.06, 0.34, wd);              // plinth
    m.cbox(0, 1.94, 0, 1.00, 0.06, 0.34, wd);              // top
    m.cbox(0, 0.98, -0.16, 1.00, 1.96, 0.02, wd);          // back panel
    // shelves at uneven gaps, one sagging - crooked carpentry, not a grid
    const shelfY = [0.34, 0.72, 1.10, 1.50];
    shelfY.forEach((y, i) => m.cbox(w(i, 0.004), y, 0, 0.94, 0.045,
                                   0.32, i === 2 ? wl : wd));
    // books: uneven heights, widths and depths, with a gap on one shelf
    let k = 0;
    for (let sh = 0; sh < 4; sh++) {
      let x = -0.42 + (sh === 1 ? 0.08 : 0);
      const stop = sh === 1 ? 0.20 : 0.44;
      while (x < stop) {
        const bw = 0.035 + (Math.sin(k * 5.1) + 1) * 0.022;
        const bh = 0.20 + (Math.sin(k * 3.7) + 1) * 0.075;
        const bd = 0.19 + (Math.sin(k * 2.3) + 1) * 0.035;
        m.cbox(x + bw / 2, shelfY[sh] + bh / 2 + 0.02, 0.01 + w(k, 0.012),
               bw, bh, bd, k % 3 === 0 ? pp : wd);
        x += bw + 0.012 + w(k + 4, 0.006);
        k++;
        if (k > 44) break;
      }
    }
  },

  // Clock: bezel, recessed face, twelve hour ticks, two hands, centre pin.
  clock(m) {
    const mt = m.mat('metal_dark', ...C.black);
    const fc = m.mat('clock_face', ...C.paper);
    m.cyl(0, 0, 0.0, 0.072, 0.172, 0.160, 16, mt, false);  // bezel, uneven
    m.cyl(0.005, 0.003, 0.012, 0.02, 0.150, 0.150, 16, fc); // face, off-centre
    for (let i = 0; i < 12; i++) {
      const a = (i / 12) * Math.PI * 2;
      const r = 0.124 + w(i, 0.005), long = (i % 3 === 0) ? 0.030 : 0.016;
      m.cbox(0.005 + Math.sin(a) * r, 0.003 + Math.cos(a) * r, 0.024,
             0.008, long, 0.006, mt);
    }
    m.cbox(0.008, 0.030, 0.028, 0.010, 0.074, 0.006, mt);  // minute hand
    m.cbox(0.038, 0.042, 0.028, 0.009, 0.056, 0.006, mt);  // hour hand, not square to it
    m.cyl(0.006, 0.004, 0.026, 0.033, 0.012, 0.012, 8, mt);
  },
  // Bed: rail frame, four posts, slatted headboard, mattress, folded duvet,
  // pillow. The duvet's two angled folds are the only non-axis shapes.
  bed(m) {
    const wd = m.mat('wood_dark', ...C.woodDark);
    const cl = m.mat('cloth', ...C.cloth);
    const ln = m.mat('linen', ...C.white);
    m.cbox(0, 0.135, 0, 0.92, 0.27, 1.94, wd);              // frame
    // posts of clearly unequal height - the irregularity has to be legible at
    // gameplay distance, so the amplitudes are an order of magnitude larger
    // than a clean model would ever use
    const posts = [[-0.44, -0.93, 0.86], [0.44, -0.93, 1.02],
                   [-0.45, 0.93, 0.60], [0.43, 0.925, 0.71]];
    posts.forEach(([sx, sz, h], i) =>
      m.cbox(sx, h / 2, sz, 0.078, h, 0.078, wd));
    // headboard: two overlapping panels of different heights, so its top edge
    // steps instead of running straight
    m.cbox(-0.18, 0.63, -0.965, 0.58, 0.86, 0.06, wd);
    m.cbox(0.24, 0.58, -0.955, 0.46, 0.74, 0.06, wd);
    for (let i = -2; i <= 2; i++)
      m.cbox(i * 0.17 + w(i, 0.022), 0.60 + w(i + 6, 0.055), -0.925,
             0.058, 0.60 + w(i + 3, 0.05), 0.024, wd);      // crooked slats
    // mattress in two sections, the foot end visibly lower
    m.cbox(-0.01, 0.40, -0.44, 0.86, 0.16, 0.94, ln);
    m.cbox(0.015, 0.375, 0.49, 0.86, 0.155, 0.92, ln);
    m.cbox(-0.02, 0.468, 0.34, 0.87, 0.05, 1.02, cl);       // duvet
    m.tri([-0.45, 0.49, 0.86], [0.40, 0.505, 0.83], [0.02, 0.575, 0.62], cl);
    m.tri([0.40, 0.505, 0.83], [-0.02, 0.492, 0.60], [0.02, 0.575, 0.62], cl);
    m.cbox(-0.07, 0.498, -0.58, 0.58, 0.13, 0.30, ln);      // pillow, well off-centre
    m.cbox(0.02, 0.44, -0.33, 0.62, 0.05, 0.10, cl);        // duvet edge, sagging
  },
  // Plant: pot with a lip, soil, stem, nine blades at varying angles and two
  // leaf tones. Nothing smooth - every blade is two flat triangles.
  plant(m) {
    const pot = m.mat('soil', ...C.soil);
    const gl = m.mat('leaf', ...C.green);
    const gd = m.mat('leaf_dark', ...C.greenDark);
    m.cyl(0, 0, 0, 0.17, 0.10, 0.13, 10, pot);            // pot
    m.cyl(0, 0, 0.17, 0.20, 0.13, 0.135, 10, pot, false); // lip
    m.cyl(0, 0, 0.20, 0.212, 0.115, 0.115, 10, gl);       // soil
    m.cyl(0, 0, 0.21, 0.34, 0.012, 0.009, 5, gd);         // stem
    const blades = [
      [0.02, 0.46, 0.06, 0.14, 0.02, gl], [-0.10, 0.42, 0.04, -0.12, 0.05, gd],
      [0.12, 0.40, -0.10, 0.16, 0.04, gl], [0.00, 0.51, -0.12, 0.04, 0.03, gd],
      [-0.06, 0.48, 0.12, -0.10, 0.02, gl], [0.09, 0.37, 0.12, 0.13, 0.10, gd],
      [-0.12, 0.35, -0.08, -0.09, 0.08, gl], [0.04, 0.44, 0.14, 0.07, 0.12, gl],
      [-0.02, 0.38, -0.14, -0.05, 0.11, gd],
    ];
    for (const [bx, by, bz, tx, tz, mm] of blades)
      m.tri([0, 0.21, 0], [tx, by, tz], [0.0, by - 0.08, bz], mm);
  },
};

// ---------------------------------------------------------------- room shells
// Real metres + the exact per-room colours from rooms.cpp Shell() calls, and the
// same surface planes: floor top +0.03, ceiling bottom h-0.03, wall inner faces
// inset 0.06 - so procedural dressing (doorways, windows, pictures) keeps sitting
// exactly where it did. Floor striping fakes planks/tiles with flat colours.
const ROOMS = {
  study:     { s: [4.2, 4.6, 2.6], tex: 'wood', wall: [74, 70, 66],  floor: [62, 48, 38],  ceil: [58, 56, 54] },
  living:    { s: [6.0, 5.0, 2.7], tex: 'wood', wall: [96, 88, 78],  floor: [72, 60, 46],  ceil: [88, 84, 78] },
  classroom: { s: [8.0, 7.0, 3.0], tex: 'tile', wall: [112, 110, 100], floor: [86, 74, 58], ceil: [120, 118, 110] },
  exam:      { s: [9.0, 8.0, 3.2], tex: 'tile', wall: [104, 104, 98], floor: [78, 72, 62],  ceil: [112, 112, 106] },
  staff:     { s: [5.0, 4.4, 2.8], tex: 'wood', wall: [118, 110, 96], floor: [84, 70, 54],  ceil: [124, 118, 106] },
  tuition:   { s: [4.6, 4.2, 2.6], tex: 'wood', wall: [98, 92, 84],  floor: [70, 60, 50],  ceil: [104, 100, 92] },
  hall:      { s: [2.2, 9.0, 2.5], tex: 'tile', wall: [64, 60, 56],  floor: [52, 44, 36],  ceil: [58, 56, 54] },
  kitchen:   { s: [4.0, 3.6, 2.5], tex: 'tile', wall: [86, 84, 78],  floor: [64, 58, 50],  ceil: [92, 90, 84] },
};

function buildRoom(id) {
  const r = ROOMS[id];
  const [w, d, h] = r.s;
  const m = new Mesh();
  const wallM = m.mat('wall', ...r.wall);
  const fA = m.mat('floor_a', ...r.floor);
  const fB = m.mat('floor_b', Math.max(0, r.floor[0] - 12), Math.max(0, r.floor[1] - 12), Math.max(0, r.floor[2] - 12));
  const ceilM = m.mat('ceiling', ...r.ceil);
  const hw = w / 2, hd = d / 2, T = 0.12;
  // floor: planks run across x (procedural tiles=1.4), one stripe per ~0.3 m
  const stripes = Math.max(4, Math.round(d / 0.3));
  for (let i = 0; i < stripes; i++) {
    const z0 = -hd + (d * i) / stripes, z1 = -hd + (d * (i + 1)) / stripes;
    m.box(-hw - T, -0.03, z0, hw + T, 0.03, z1, i % 2 ? fB : fA);
  }
  // ceiling: one slab
  m.box(-hw - T, h - 0.03, -hd - T, hw + T, h + 0.03, hd + T, ceilM);
  // walls: inner faces exactly where the procedural TexBoxes put them
  m.box(-hw - T, 0.03, -hd - T, hw + T, h - 0.03, -hd, wallM);            // back (-z)
  m.box(-hw - T, 0.03, hd, hw + T, h - 0.03, hd + T, wallM);              // front (+z)
  m.box(-hw - T, 0.03, -hd - T, -hw, h - 0.03, hd + T, wallM);            // west
  m.box(hw, 0.03, -hd - T, hw + T, h - 0.03, hd + T, wallM);              // east
  return m;
}


// ---------------------------------------------------------------- people
// Built to a measurement taken off a real *Pikabuu: Home* frame
// (design/refs/pikabuu_4.jpg): the head is **1/6 of the figure's height** - six
// heads tall, NOT the two-head mascot shape (that measurement in bp2.jpg was of
// the Mr Red Face creature, not a person). Also measured there: a blocky head
// with a rounded top/back rather than a sphere, a short peach neck, a broad
// straight torso in a short-sleeved top, thin arms, narrow legs held close
// together, and broad flat black shoes. Faces carry no discernible features in
// either reference, so the head stays blank.
function person(m, o) {
  const skin = m.mat('skin', ...o.skin);
  const shirt = m.mat('shirt', ...o.shirt);
  const pants = m.mat('pants', ...o.pants);
  const hair = m.mat('hair', ...(o.hair || o.shirt));
  const face = m.mat('face', 38, 32, 30);
  const glass = m.mat('glass', 70, 66, 62);
  const h = 1.0;
  const hr = 0.077 * h;
  // WHO THIS IS. Sex and build move the silhouette, not just the colours: one
  // body recoloured 21 times is exactly why a crowd read as clones.
  const female = o.sex === 'f';
  const bulk = o.build || 1.0;                      // overall mass
  const sw = (o.shoulders || 1.0) * (female ? 0.88 : 1.0);
  const ww = (o.waist || 1.0) * (female ? 0.86 : 1.0);
  const hw = (o.hips || 1.0) * (female ? 1.12 : 1.0);
  const lw = (o.limbs || 1.0) * (female ? 0.90 : 1.0);
  const hd = o.heads || 1.0;                        // head size
  // Torso length and a hunched shoulder drop: second-order proportions that
  // individually you would never name, but across 70 bodies they stop every
  // figure tracing the same vertical line.
  const tl = o.torso || 1.0;
  const headY = h - hr * 0.62 - (o.stoop ? hr * 0.55 : 0);
  const shoulderY = 0.80 * h * tl - (o.stoop ? hr * 0.42 : 0);

  // ---- head: jaw -> crown taper with a chamfered top
  m.taper(0, headY - hr * 0.78, headY + hr * 0.50, hr * 1.16 * hd, hr * 1.16 * hd,
          hr * 1.54 * hd, hr * 1.44 * hd, skin);
  m.taper(0, headY + hr * 0.50, headY + hr * 0.74, hr * 1.54 * hd, hr * 1.44 * hd,
          hr * 1.04 * hd, hr * 1.02 * hd, skin);
  m.cbox(0, headY + hr * 0.16 * hd, hr * 0.66 * hd, hr * 1.30 * hd, hr * 0.14 * hd,
         hr * 0.20 * hd, skin);                                            // brow
  m.cbox(0, headY - hr * 0.06 * hd, hr * 0.74 * hd, hr * 0.26 * hd, hr * 0.30 * hd,
         hr * 0.16 * hd, skin);                                            // nose
  for (const sx of [-1, 1])
    m.cbox(sx * hr * 0.78 * hd, headY + hr * 0.04 * hd, -hr * 0.06 * hd,
           hr * 0.14 * hd, hr * 0.34 * hd, hr * 0.30 * hd, skin);          // ear
  // face: eyes, lids, mouth. At PS1 resolution this is the whole face and it is
  // what stops a head reading as a block.
  const eyeY = headY + (o.eyesUp ? hr * 0.20 : hr * 0.14) * hd;
  for (const sx of [-1, 1]) {
    m.cbox(sx * hr * 0.30 * hd, eyeY, hr * 0.60 * hd, hr * 0.28, hr * 0.17, hr * 0.06, face);
    m.cbox(sx * hr * 0.30 * hd, eyeY + hr * 0.13, hr * 0.60 * hd, hr * 0.34, hr * 0.06, hr * 0.05, face);
  }
  m.cbox(0, headY - hr * 0.30 * hd, hr * 0.58 * hd, hr * 0.40, hr * 0.08, hr * 0.05, face);
  if (o.glasses) {
    for (const sx of [-1, 1])
      m.cbox(sx * hr * 0.30 * hd, eyeY, hr * 0.63 * hd, hr * 0.34, hr * 0.24, hr * 0.02, glass);
    m.cbox(0, eyeY, hr * 0.63 * hd, hr * 0.12, hr * 0.05, hr * 0.02, glass);   // bridge
  }
  if (o.beard) {
    m.taper(0, headY - hr * 0.74, headY - hr * 0.14, hr * 0.92, hr * 1.04,
            hr * 1.16, hr * 1.22, hair);                                    // beard
  }

  // ---- hair. Style is a silhouette switch, not a colour.
  const hs = o.hairStyle || 'short';
  if (hs !== 'bald') {
    m.taper(0, headY + hr * 0.30, headY + hr * 0.94, hr * 1.64 * hd, hr * 1.54 * hd,
            hr * 1.10 * hd, hr * 1.04 * hd, hair, 0, -hr * 0.10, -hr * 0.10);
    m.cbox(0, headY + hr * 0.10, -hr * 0.62, hr * 1.52 * hd, hr * 0.85 * hd, hr * 0.42, hair);
    m.taper(0, headY + hr * 0.30, headY + hr * 0.50, hr * 1.54 * hd, hr * 0.24,
            hr * 1.24 * hd, hr * 0.18, hair, 0, hr * 0.62 * hd, hr * 0.60 * hd);   // fringe
  }
  if (hs === 'short' || hs === 'bald') {
    for (const sx of [-1, 1])
      m.cbox(sx * hr * 0.52 * hd, headY + hr * 0.18, -hr * 0.60,
             hr * 0.20, hr * 0.60, hr * 0.30, hair);
  } else if (hs === 'bob') {
    for (const sx of [-1, 1])
      m.taper(sx * hr * 0.80 * hd, headY - hr * 0.55, headY + hr * 0.45,
              hr * 0.18, hr * 1.30, hr * 0.24, hr * 1.44, hair, sx * hr * 0.78 * hd,
              -hr * 0.10, -hr * 0.10);
  } else if (hs === 'long') {
    for (const sx of [-1, 1])
      m.taper(sx * hr * 0.80 * hd, shoulderY - hr * 0.30, headY + hr * 0.45,
              hr * 0.20, hr * 1.10, hr * 0.26, hr * 1.44, hair, sx * hr * 0.78 * hd,
              -hr * 0.30, -hr * 0.10);
    m.taper(0, shoulderY - hr * 0.50, headY + hr * 0.30, hr * 1.30, hr * 0.30,
            hr * 1.44, hr * 0.34, hair, 0, -hr * 0.62, -hr * 0.60);         // back panel
  } else if (hs === 'bun') {
    m.cbox(0, headY + hr * 0.52, -hr * 0.78, hr * 0.72, hr * 0.58, hr * 0.52, hair);
  } else if (hs === 'ponytail') {
    m.taper(0, headY - hr * 0.55, headY + hr * 0.60, hr * 0.30, hr * 0.30,
            hr * 0.46, hr * 0.42, hair, 0, -hr * 0.78, -hr * 0.72);
  }

  // ---- neck and torso
  // The neck spans shoulder->jaw instead of being a fixed stub: torso length and
  // the hunched drop both move the shoulders, and a fixed stub left a visible
  // gap of background between head and body on the short-torso builds.
  m.taper(0, shoulderY + hr * 0.05, headY - hr * 0.34, hr * 0.64 * bulk, hr * 0.62,
          hr * 0.52 * bulk, hr * 0.52, skin);
  const lean = o.stoop ? hr * 1.45 : 0.0;                                 // forward lean
  m.taper(0, 0.520 * h, shoulderY + h * 0.030, hr * 2.58 * ww * bulk, hr * 1.70 * bulk,
          hr * 3.22 * sw * bulk, hr * 2.04 * bulk, shirt, 0, 0, lean);     // waist -> shoulders
  m.cbox(0, shoulderY + h * 0.052, 0, hr * 1.34, h * 0.028, hr * 1.12 * bulk, shirt);  // collar
  m.cbox(0, 0.545 * h, 0, hr * 2.62 * ww * bulk, h * 0.030, hr * 1.74 * bulk, pants);  // belt
  m.taper(0, 0.498 * h, 0.560 * h, hr * 2.44 * hw * bulk, hr * 1.64 * bulk,
          hr * 2.72 * hw * bulk, hr * 1.82 * bulk, pants);                  // hips
  if (female) {
    // a chest break, so the torso is not a single uninflected prism
    m.taper(0, 0.640 * h, 0.720 * h, hr * 2.62 * ww * bulk, hr * 1.74 * bulk,
            hr * 2.86 * sw * bulk, hr * 1.90 * bulk, shirt);
  }

  if (o.dress) {
    // A skirt is the one female cue that reads at 20 px: it changes the
    // silhouette instead of relying on a shoulder/hip ratio nobody can see.
    const sc = o.skirt || [Math.max(0, o.pants[0] - 26), Math.max(0, o.pants[1] - 24),
                           Math.max(0, o.pants[2] - 20)];
    m.taper(0, 0.238 * h, 0.556 * h, hr * 3.95 * bulk, hr * 2.55,
            hr * 2.38 * ww * bulk, hr * 1.76, m.mat('skirt', ...sc));
  }

  // ---- arms: shoulder cap, upper arm, elbow, wrist-tapered forearm, palm, thumb
  const aout = o.armsOut ? 1.18 : 1.0;
  for (const sx of [-1, 1]) {
    m.taper(sx * hr * 1.72 * sw * aout, 0.700 * h, 0.770 * h, hr * 1.18 * lw, hr * 1.14 * bulk,
            hr * 1.40 * sw, hr * 1.74 * bulk, shirt, sx * hr * 1.70 * sw);
    m.taper(sx * hr * 1.84 * sw, 0.588 * h, 0.706 * h, hr * 0.78 * lw, hr * 0.84 * bulk,
            hr * 1.10 * lw, hr * 1.18 * bulk, shirt, sx * hr * 1.78 * sw);
    m.taper(sx * hr * 1.88 * sw, 0.552 * h, 0.592 * h, hr * 0.64 * lw, hr * 0.70,
            hr * 0.78 * lw, hr * 0.82, skin, sx * hr * 1.88 * sw);
    m.taper(sx * hr * 1.90 * sw, 0.438 * h, 0.558 * h, hr * 0.48 * lw, hr * 0.58,
            hr * 0.70 * lw, hr * 0.76, skin, sx * hr * 1.88 * sw, hr * 0.05, 0.0);
    m.cbox(sx * hr * 1.91 * sw, 0.416 * h, hr * 0.04, hr * 0.52 * lw, h * 0.042,
           hr * 0.60, skin);                                                // palm
    m.cbox(sx * hr * 1.70 * sw, 0.428 * h, hr * 0.09, hr * 0.15, h * 0.034, hr * 0.20, skin);
  }

  // ---- legs
  for (const sx of [-1, 1]) {
    m.taper(sx * hr * 0.62 * hw, 0.180 * h, 0.545 * h, hr * 0.84 * lw, hr * 0.98,
            hr * 1.10 * lw, hr * 1.12, pants);
    m.taper(sx * hr * 0.62 * hw, 0.048 * h, 0.196 * h, hr * 0.70 * lw, hr * 0.90,
            hr * 0.92 * lw, hr * 1.02, pants);
    m.cbox(sx * hr * 0.61 * hw, 0.370 * h, 0, hr * 0.86 * lw, h * 0.022, hr * 1.04, pants);
    m.cbox(sx * hr * 0.61 * hw, 0.298 * h, hr * 0.10, hr * 0.66 * lw, h * 0.045, hr * 0.16, pants);
    m.cbox(sx * hr * 0.61 * hw, 0.108 * h, 0, hr * 0.72 * lw, h * 0.022, hr * 0.90, pants);
    m.taper(sx * hr * 0.62 * hw, 0.0, 0.058 * h, hr * 1.14 * lw, hr * 2.34,
            hr * 1.00 * lw, hr * 1.92, pants, sx * hr * 0.62 * hw, hr * 0.44, hr * 0.36);
    m.cbox(sx * hr * 0.62 * hw, 0.024 * h, hr * 0.78, hr * 1.04 * lw, h * 0.036, hr * 1.12, pants);
  }
  // ---- clothing and carried things
  m.cbox(0, 0.588 * h, -hr * 0.98, hr * 2.60 * ww * bulk, h * 0.10, hr * 0.14, shirt);  // vest seam
  m.cbox(0, shoulderY + hr * 0.10, -hr * 0.72, hr * 1.60, hr * 0.26, hr * 0.22, hair);  // nape
  for (const sx of [-1, 1])
    m.cbox(sx * hr * 1.90 * sw, 0.598 * h, hr * 0.62, hr * 0.72 * lw, h * 0.026, hr * 0.20, skin);
  if (o.apron) m.cbox(0, 0.60 * h, hr * 0.80, hr * 2.90 * bulk, h * 0.34, hr * 0.34,
                      m.mat('apron', ...o.apron));
  if (o.coat) {   // long coat / lab coat / uniform jacket
    m.taper(0, 0.330 * h, 0.720 * h, hr * 3.00 * bulk, hr * 2.10,
            hr * 3.30 * sw * bulk, hr * 2.20, m.mat('coat', ...o.coat));
  }
  if (o.hat) m.cbox(0, headY + hr * 1.02, 0, hr * 1.85 * hd, hr * 0.30, hr * 1.75 * hd,
                    m.mat('hat', ...o.hat));
  if (o.capBrim) m.cbox(0, headY + hr * 0.92, hr * 0.42, hr * 1.70 * hd, hr * 0.12,
                        hr * 0.90, m.mat('hat', ...o.hat));
  if (o.bag) m.cbox(0, 0.62 * h, -hr * 1.45, hr * 2.70 * bulk, h * 0.28, hr * 0.80,
                    m.mat('bag', ...o.bag));
  if (o.scarf) m.cbox(0, shoulderY - hr * 0.10, 0, hr * 1.90, hr * 0.30, hr * 1.60,
                      m.mat('scarf', ...o.scarf));
}

const PEOPLE = {
  person_teacher:     { shirt: [96, 92, 104], pants: [58, 56, 64], skin: [196, 168, 148], hair: [46, 40, 38] },
  person_student:     { shirt: [206, 202, 194], pants: [48, 46, 54], skin: [190, 162, 142], hair: [40, 36, 34], bag: [70, 78, 96] },
  person_parent:      { shirt: [104, 88, 74], pants: [60, 56, 52], skin: [188, 158, 138], hair: [52, 44, 40] },
  person_kid:         { shirt: [96, 104, 88], pants: [54, 52, 60], skin: [200, 172, 150], hair: [44, 38, 34], bag: [88, 74, 60] },
  person_guard:       { shirt: [58, 58, 66], pants: [46, 46, 52], skin: [184, 156, 138], hair: [38, 34, 32], hat: [52, 52, 58] },
  person_invigilator: { shirt: [88, 84, 92], pants: [52, 50, 58], skin: [192, 164, 144], hair: [44, 40, 38] },
  person_shopkeeper:  { shirt: [100, 92, 76], pants: [58, 54, 50], skin: [190, 162, 142], hair: [46, 40, 36], apron: [86, 78, 66] },
  person_old_man:     { shirt: [92, 88, 82], pants: [56, 54, 58], skin: [186, 164, 148], hair: [150, 148, 144] },
  person_crowd:       { shirt: [74, 74, 84], pants: [50, 50, 58], skin: [186, 160, 142], hair: [42, 38, 36] },
  // Variants are individuals, not recolours: hue, build and hair differ.
  person_father:      { shirt: [96, 84, 70], pants: [54, 50, 48], skin: [182, 152, 132], hair: [40, 34, 30] },
  person_father_2:    { shirt: [82, 78, 88], pants: [46, 44, 50], skin: [176, 146, 128], hair: [56, 48, 40] },
  person_guard_2:     { shirt: [64, 62, 70], pants: [48, 46, 52], skin: [190, 162, 142], hair: [34, 30, 28], hat: [56, 54, 60] },
  person_invigilator_2:{ shirt: [96, 92, 84], pants: [56, 52, 56], skin: [186, 156, 138], hair: [66, 56, 44] },
  person_kid_2:       { shirt: [128, 96, 66], pants: [58, 56, 62], skin: [202, 176, 152], hair: [52, 42, 34] },
  person_old_man_2:   { shirt: [84, 80, 74], pants: [58, 56, 54], skin: [180, 158, 142], hair: [158, 154, 148] },
  person_student_3:   { shirt: [120, 110, 96], pants: [52, 48, 56], skin: [196, 166, 144], hair: [34, 30, 28], bag: [96, 70, 52] },
  person_student_4:   { shirt: [88, 96, 104], pants: [46, 44, 50], skin: [184, 154, 136], hair: [58, 48, 38], bag: [60, 72, 88] },
  person_student_5:   { shirt: [110, 92, 84], pants: [54, 50, 54], skin: [190, 160, 140], hair: [26, 24, 24], bag: [78, 66, 58] },
  person_student_6:   { shirt: [70, 78, 70], pants: [50, 48, 52], skin: [198, 170, 148], hair: [44, 38, 32], bag: [88, 60, 48] },
  person_crowd_3:     { shirt: [92, 78, 68], pants: [48, 46, 52], skin: [180, 152, 134], hair: [36, 32, 30] },
  person_crowd_4:     { shirt: [66, 70, 80], pants: [52, 50, 54], skin: [194, 166, 146], hair: [50, 42, 36] },
};


// ---------------------------------------------------------------- the cast
// name, sex, height (m), hair, shirt, pants, skin, hair colour, extras
// A crowd is only believable if every person in it is a different body: hips,
// shoulders, head size, age, hair and clothes all move. 21 recoloured copies of
// one mesh is what the old table was.
const CAST = [
  // ---- female
  ['person_teacher_f','f',1.64,'bun',      [92,88,102],  [56,54,62],  [198,170,150],[50,42,38]],
  ['person_nurse','f',1.60,'ponytail',     [196,200,196],[60,62,68],  [196,168,148],[44,38,34],{coat:[204,208,204]}],
  ['person_mother','f',1.66,'bob',         [118,96,88],  [54,50,50],  [194,166,146],[56,44,38]],
  ['person_mother_2','f',1.58,'long',      [86,92,110],  [48,46,54],  [188,158,140],[38,32,30],{build:0.95}],
  ['person_shopkeeper_f','f',1.62,'bob',   [104,88,70],  [58,54,50],  [192,164,144],[46,38,34],{apron:[88,78,66]}],
  ['person_librarian','f',1.68,'bun',      [84,86,92],   [52,50,56],  [190,162,142],[52,46,42],{glasses:true}],
  ['person_doctor_f','f',1.66,'short',     [190,196,196],[56,58,64],  [196,168,148],[40,36,32],{coat:[204,208,206]}],
  ['person_office_f','f',1.60,'bob',       [96,98,108],  [50,48,56],  [188,160,142],[44,38,36]],
  ['person_cleaner_f','f',1.56,'ponytail', [92,96,92],   [54,54,58],  [194,166,146],[40,34,32],{build:1.06}],
  ['person_cook_f','f',1.54,'bob',         [196,196,190],[58,56,54],  [192,164,144],[46,40,36],{apron:[186,182,174],hat:[196,196,190]}],
  ['person_commuter_f','f',1.63,'long',    [70,74,86],   [46,44,52],  [186,158,140],[34,30,28],{scarf:[120,70,62]}],
  ['person_aunt','f',1.57,'bun',           [110,92,96],  [56,52,54],  [198,172,152],[70,58,50],{build:1.08}],
  ['person_neighbour_f','f',1.61,'bob',    [98,104,88],  [52,50,54],  [190,162,142],[58,50,44]],
  ['person_student_7','f',1.54,'bob',      [200,196,188],[48,46,54],  [196,166,146],[42,36,32],{bag:[72,80,96]}],
  ['person_student_8','f',1.62,'long',     [88,94,102],  [50,48,56],  [190,160,140],[26,24,24],{bag:[96,70,52]}],
  ['person_kid_3','f',1.24,'bob',          [132,104,74], [58,56,62],  [202,176,152],[52,42,34]],
  ['person_kid_4','f',1.18,'ponytail',     [104,116,126],[56,54,58],  [200,174,150],[60,48,38]],
  ['person_receptionist','f',1.59,'bun',   [100,96,110], [52,50,56],  [194,166,146],[48,42,38]],
  ['person_guard_f','f',1.70,'short',      [58,58,66],   [46,46,52],  [190,162,142],[36,32,30],{hat:[52,52,58],capBrim:true}],
  ['person_vendor_f','f',1.55,'bob',       [122,92,70],  [56,52,50],  [196,168,148],[44,38,34],{apron:[96,84,68]}],
  ['person_old_woman','f',1.50,'bun',      [88,82,86],   [54,52,56],  [186,166,152],[142,140,136],{build:0.94}],
  // ---- male
  ['person_doctor_m','m',1.74,'short',     [192,198,198],[56,58,64],  [188,158,138],[38,34,32],{coat:[204,208,206]}],
  ['person_driver','m',1.72,'short',       [78,82,90],   [50,48,54],  [186,156,138],[40,36,32],{capBrim:true,hat:[62,64,70]}],
  ['person_cleaner_m','m',1.68,'short',    [90,94,90],   [52,52,56],  [184,154,136],[36,32,30]],
  ['person_cook_m','m',1.70,'short',       [194,194,188],[56,54,52],  [190,162,142],[34,30,28],{apron:[182,178,170],hat:[196,196,190]}],
  ['person_clerk','m',1.66,'short',        [88,90,100],  [50,48,54],  [186,158,140],[42,38,36],{glasses:true}],
  ['person_porter','m',1.71,'short',       [96,88,72],   [54,50,48],  [182,152,134],[38,34,30],{build:1.16}],
  ['person_neighbour_m','m',1.76,'short',  [84,88,84],   [52,50,52],  [184,156,138],[56,48,42],{beard:true}],
  ['person_uncle','m',1.69,'short',        [104,90,74],  [56,52,50],  [188,160,140],[64,54,46],{beard:true,build:1.10}],
  ['person_beggar','m',1.62,'short',       [74,70,64],   [48,46,44],  [176,148,130],[58,52,46],{beard:true,build:0.88}],
  ['person_watchman','m',1.68,'short',     [70,72,78],   [48,48,52],  [180,152,134],[40,36,34],{capBrim:true,hat:[58,60,66]}],
  ['person_postman','m',1.70,'short',      [86,96,112],  [50,50,56],  [186,158,140],[38,34,32],{capBrim:true,hat:[72,82,98]}],
  ['person_tailor','m',1.64,'short',       [92,88,84],   [52,50,52],  [190,164,146],[46,42,40],{glasses:true,build:0.92}],
  ['person_mechanic','m',1.73,'short',     [80,82,86],   [46,46,50],  [178,150,132],[34,30,28],{build:1.12}],
  ['person_farmer','m',1.75,'short',       [104,98,78],  [56,54,50],  [172,146,128],[62,54,46],{build:1.14}],
  ['person_butcher','m',1.72,'short',      [176,172,166],[54,52,52],  [184,154,136],[36,30,28],{apron:[150,72,66],build:1.14}],
  ['person_barber','m',1.67,'short',       [88,96,96],   [50,48,52],  [188,160,142],[30,28,26],{build:0.90}],
  ['person_engineer','m',1.71,'short',     [84,90,104],  [50,50,56],  [186,158,140],[40,36,34],{glasses:true}],
  ['person_officer','m',1.79,'short',      [58,60,70],   [44,44,50],  [184,156,138],[34,30,28],{capBrim:true,hat:[50,52,58]}],
  ['person_student_9','m',1.69,'short',    [94,100,92],  [48,46,52],  [190,162,142],[42,36,32],{bag:[72,66,58]}],
  ['person_student_10','m',1.63,'short',   [196,192,184],[50,48,54],  [192,164,144],[56,46,38],{bag:[60,72,88],build:0.94}],
  ['person_kid_5','m',1.22,'short',        [96,110,132], [56,54,58],  [198,172,150],[44,38,34]],
  ['person_bus_driver','m',1.74,'short',   [82,86,92],   [48,48,52],  [180,152,134],[38,34,30],{capBrim:true,hat:[60,62,68],build:1.12}],
  ['person_priest','m',1.78,'short',       [46,46,50],   [44,44,48],  [186,158,140],[52,46,42],{coat:[40,40,44],build:0.94}],
  ['person_manager','m',1.70,'short',      [92,94,100],  [50,48,54],  [186,158,140],[44,40,36],{coat:[74,76,84]}],
  ['person_courier','m',1.66,'short',      [108,88,70],  [52,50,54],  [184,156,138],[40,36,32],{bag:[86,66,52],build:0.92}],
  ['person_athlete','m',1.80,'short',      [86,104,96],  [50,50,56],  [188,160,142],[38,34,30],{limbs:1.10}],
  ['person_grandpa','m',1.66,'bald',       [92,86,80],   [56,54,56],  [184,164,150],[150,148,144],{beard:true,build:0.92}],
  ['person_stray_dog_walker','m',1.73,'short',[104,96,84],[52,50,50],[186,158,140],[48,42,38],{scarf:[96,84,72]}],
];


const PEOPLE_H = {};
for (const [n, sex, height, hairStyle, shirt, pants, skin, hairc, extra] of CAST) {
  PEOPLE[n] = Object.assign({ sex, height, hairStyle, shirt, pants, skin, hair: hairc }, extra || {});
  PEOPLE_H[n] = height;
}

// Silhouette and age cues that are declared once, not per row.
for (const n of ['person_mother','person_mother_2','person_aunt','person_teacher_f',
                 'person_librarian','person_receptionist','person_office_f',
                 'person_commuter_f','person_old_woman','person_neighbour_f',
                 'person_vendor_f','person_student_7'])
  if (PEOPLE[n]) PEOPLE[n].dress = true;
// Children carry a bigger head relative to the body - that alone says "child"
// from across a room, long before height is readable.
for (const n of ['person_kid','person_kid_2','person_kid_3','person_kid_4','person_kid_5'])
  if (PEOPLE[n]) PEOPLE[n].heads = 1.15;
// Hair colour is the cheapest way to break up a crowd: not everyone is dark brown.
const HAIRVAR = {
  person_student_8: [26,24,24], person_librarian: [96,80,62],
  person_receptionist: [152,134,98], person_office_f: [122,98,60],
  person_athlete: [150,128,88], person_clerk: [86,70,54],
  person_nurse: [60,48,40], person_courier: [36,32,30],
  person_teacher_f: [56,44,38], person_manager: [120,120,118],
  person_engineer: [70,58,44], person_barber: [30,28,26],
  person_school_girl: [48,40,34],
};
for (const [n, c] of Object.entries(HAIRVAR))
  if (PEOPLE[n]) PEOPLE[n].hair = c;


// More of the female cast wears long hair, because dark hair caps were reading
// as the same person in every cell.
for (const n of ['person_teacher_f','person_office_f','person_vendor_f',
                 'person_commuter_f','person_neighbour_f'])
  if (PEOPLE[n]) PEOPLE[n].hairStyle = 'long';
// Skin is not one colour. A cast of 70 identical tones is its own tell.
const SKINVAR = {
  person_farmer: [150,118,96], person_beggar: [144,114,92],
  person_guard: [168,132,108], person_athlete: [160,124,102],
  person_priest: [148,114,94], person_mother: [206,180,160],
  person_shopkeeper_f: [166,130,104], person_driver: [154,120,98],
  person_officer: [162,128,104], person_nurse: [208,182,162],
  person_courier: [140,110,90], person_clerk: [158,124,100],
};
for (const [n, c] of Object.entries(SKINVAR))
  if (PEOPLE[n]) PEOPLE[n].skin = c;
// Two schoolchildren in the old short-name set were inheriting the 1.70 m
// default and standing taller than their teacher.
PEOPLE_H['person_kid'] = 1.30;
PEOPLE_H['person_kid_2'] = 1.36;
// Posture and build extremes that survive at capture distance.
for (const n of ['person_grandpa','person_old_man','person_old_woman','person_old_man_2','person_aunt'])
  if (PEOPLE[n]) PEOPLE[n].stoop = true;
for (const n of ['person_athlete','person_kid','person_kid_5','person_barber'])
  if (PEOPLE[n]) PEOPLE[n].armsOut = true;
for (const n of ['person_butcher','person_farmer','person_bus_driver'])
  if (PEOPLE[n]) PEOPLE[n].build = 1.22;
for (const n of ['person_commuter_f','person_vendor_f','person_courier','person_mechanic'])
  if (PEOPLE[n]) PEOPLE[n].armsOut = true;
// Torso length and head size: the two proportions the eye reads as "different
// person" before it can name a single feature.
const PROPVAR = {
  person_student_9: { heads: 1.06 }, person_clerk: { heads: 0.93 },
  person_driver: { heads: 1.05 }, person_tailor: { heads: 0.94 },
  person_engineer: { heads: 1.05 }, person_beggar: { heads: 0.95, torso: 0.94 },
  person_guard_2: { torso: 1.06 }, person_porter: { torso: 1.07 },
  person_mechanic: { torso: 0.95 }, person_postman: { torso: 1.05 },
  person_student_10: { heads: 1.07 }, person_invigilator: { torso: 1.06 },
};
for (const [n, o] of Object.entries(PROPVAR))
  if (PEOPLE[n]) Object.assign(PEOPLE[n], o);



const RECIPES_PEOPLE = {};
for (const [name, o] of Object.entries(PEOPLE))
  RECIPES_PEOPLE[name] = (m) => person(m, o);

// ---------------------------------------------------------------- main

// ---------------------------------------------------------------- exteriors
// Street buildings and the block the rooftop deck stands on were procedural
// boxes: seven identical 7 m cubes per side, flat tops, no window reveals, and a
// floating deck slab. These are authored in metres with feet on y = 0 and the
// facade facing +Z, so rooms.cpp places them like any other Scenery model. PSX
// budget: 150-400 tris each, flat facets, colour in the painted map.
function houseShell(m, o) {
  const { w, h, d } = o;
  const hw = w / 2, hd = d / 2;
  const wall = m.mat(o.wallMat || 'plaster', ...o.wall);
  const trim = m.mat('plaster', ...psi(120, 112, 100));
  const dark = m.mat('metal_dark', ...psi(40, 40, 44));
  const roof = m.mat('wood_dark', ...psi(70, 66, 64));

  m.box(-hw, 0, -hd, hw, h, hd, wall);                       // body  (12 tris)
  m.box(-hw - 0.06, 0, -hd - 0.06, hw + 0.06, 0.34, hd + 0.06, trim);   // plinth
  m.box(-hw - 0.04, h - 0.18, -hd - 0.04, hw + 0.04, h, hd + 0.04, trim); // cornice

  // window reveals: a dark inset plus a lighter sill, so the facade is not a
  // painted-on rectangle. Same geometry the reference PSX buildings use.
  for (let fl = 0; fl < o.floors; fl++) {
    for (let k = 0; k < o.cols; k++) {
      const wx = -hw + (w / (o.cols + 1)) * (k + 1);
      const wy = 1.35 + fl * o.floorH;
      if (wy + 0.75 > h - 0.5) continue;
      m.box(wx - 0.46, wy - 0.70, hd - 0.06, wx + 0.46, wy + 0.70, hd + 0.02, dark);
      m.box(wx - 0.54, wy - 0.78, hd, wx + 0.54, wy - 0.66, hd + 0.10, trim);   // sill
      m.box(wx - 0.54, wy + 0.70, hd, wx + 0.54, wy + 0.80, hd + 0.08, trim);   // lintel
      if (o.stoneFrame)
        m.box(wx - 0.60, wy - 0.80, hd, wx - 0.48, wy + 0.80, hd + 0.06, trim);
    }
  }
  // door: recessed, with a step
  const dw = o.doorW || 0.55;
  m.box(-dw, 0.34, hd - 0.10, dw, 2.10, hd + 0.02, dark);
  m.box(-dw - 0.16, 2.10, hd - 0.04, dw + 0.16, 2.28, hd + 0.12, trim);
  m.box(-dw - 0.25, 0.0, hd + 0.02, dw + 0.25, 0.16, hd + 0.40, trim);

  // roof: gable (two planes + two end triangles) with an overhang, unless the
  // recipe asks for a flat parapet (shop row / 1970s block)
  const eave = h + 0.16, oh = o.overhang || 0.30;
  if (o.flatRoof) {
    m.box(-hw - oh, eave, -hd - oh, hw + oh, eave + 0.22, hd + oh, roof);
    m.box(-hw - oh, eave + 0.22, -hd - oh, hw + oh, eave + 0.55, -hd - oh + 0.22, trim);
    m.box(-hw - oh, eave + 0.22, hd + oh - 0.22, hw + oh, eave + 0.55, hd + oh, trim);
  } else {
    const ry = eave + o.roofRise;
    m.quad([-hw - oh, eave, hd + oh], [hw + oh, eave, hd + oh],
           [hw + oh, ry, 0], [-hw - oh, ry, 0], roof);
    m.quad([hw + oh, eave, -hd - oh], [-hw - oh, eave, -hd - oh],
           [-hw - oh, ry, 0], [hw + oh, ry, 0], roof);
    m.tri([-hw, h, hd], [-hw, h, -hd], [-hw, ry, 0], wall);
    m.tri([hw, h, -hd], [hw, h, hd], [hw, ry, 0], wall);
    m.box(-hw - oh - 0.02, eave - 0.10, hd + oh - 0.06, hw + oh + 0.02, eave + 0.02, hd + oh + 0.06, trim);
  }
  // chimney with a cap
  const cx = o.chimneyX || (w * 0.28);
  const cy = o.flatRoof ? eave + 0.22 : eave + o.roofRise * 0.5;
  m.box(cx - 0.30, cy, -0.9, cx + 0.30, cy + 1.15, -0.3, m.mat('brick', ...psi(96, 62, 48)));
  m.box(cx - 0.38, cy + 1.15, -0.98, cx + 0.38, cy + 1.26, -0.22, trim);
  return { wall, trim, dark, roof };
}

const EXTERIORS = {
  // terrace house: brick, three storeys, gable + chimney
  house_brick: (m) => houseShell(m, {
    w: 4.0, h: 7.0, d: 4.4, floors: 3, floorH: 1.85, cols: 2,
    wallMat: 'brick', wall: psi(92, 62, 52), roofRise: 1.15, stoneFrame: true,
  }),
  // plaster corner shop: flat roof with a parapet and a shopfront awning
  house_shop: (m) => {
    const p = houseShell(m, {
      w: 4.2, h: 6.2, d: 4.0, floors: 2, floorH: 2.0, cols: 2,
      wall: psi(118, 110, 96), flatRoof: true, chimneyX: -1.4, doorW: 0.7,
    });
    const glass = m.mat('metal_dark', ...psi(34, 36, 40));
    const frame = m.mat('plaster', ...psi(112, 104, 90));
    m.box(-1.9, 0.45, 2.0, 1.9, 1.55, 2.10, glass);            // shop window band
    m.box(-1.9, 1.55, 1.98, 1.9, 1.66, 2.14, frame);
    m.box(-2.05, 1.70, 1.86, 2.05, 1.78, 2.62, frame);         // awning slab
    m.box(-2.05, 1.30, 2.58, 2.05, 1.78, 2.66, frame);
    return p;
  },
  // taller brick block: bay windows and a deeper gable, breaks the terrace line
  house_tall: (m) => {
    const p = houseShell(m, {
      w: 3.7, h: 8.4, d: 4.0, floors: 3, floorH: 1.95, cols: 2,
      wallMat: 'brick', wall: psi(84, 60, 58), roofRise: 1.45, overhang: 0.22,
    });
    const bay = m.mat('brick', ...psi(88, 63, 60));
    m.box(-0.55, 3.55, 2.00, 0.55, 5.55, 2.55, bay);           // first-floor bay
    m.box(-0.62, 5.55, 1.95, 0.62, 5.70, 2.62, m.mat('plaster', ...psi(118, 110, 100)));
    return p;
  },
  // Assembly-hall stage: platform with an apron lip, board seams, steps, a
  // proscenium and a pleated curtain. The procedural version was one 12 x 0.8
  // box with a striped wall behind it, and review called it unfinished.
  auditorium_stage: (m) => {
    const deck = m.mat('wood', ...psi(112, 86, 58));
    const lip = m.mat('wood_dark', ...psi(84, 62, 40));
    const cloth = m.mat('cloth', ...psi(96, 42, 42));
    const clothDark = m.mat('cloth_dark', ...psi(64, 28, 30));
    const frame = m.mat('wood_dark', ...psi(74, 58, 44));
    // platform 12 x 4, top at 0.82, with an apron board and a shadow gap
    m.box(-5.94, 0.0, -2.0, 5.94, 0.78, 2.0, lip);
    m.box(-5.94, 0.78, -2.0, 5.94, 0.82, 2.0, deck);
    m.box(-5.94, 0.70, 1.96, 5.94, 0.82, 2.06, lip);          // apron lip
    for (let i = 0; i < 11; i++)                            // board seams
      m.box(-5.6 + i * 1.02, 0.821, -1.9, -5.55 + i * 1.02, 0.826, 1.9, lip);
    // steps flush against the apron, in the aisles: off the ends they poked
    // through the side walls, and floating in front they read as stray blocks.
    for (let s = -1; s <= 1; s += 2) {
      for (let i = 0; i < 3; i++) {
        const h = 0.82 * (i + 1) / 3;
        const z0 = 2.02 + (2 - i) * 0.30;
        m.box(s * 3.1 - 0.45, 0.0, z0, s * 3.1 + 0.45, h, z0 + 0.30, lip);
      }
    }
    // apron fascia panels: a blank 0.78 m band across 12 m was the flattest thing
    // on the set, so it carries recessed panels and a shadow line
    for (let i = 0; i < 9; i++) {
      const x = -5.4 + i * 1.35;
      m.box(x - 0.55, 0.10, 1.98, x + 0.55, 0.62, 2.03, frame);
    }
    m.box(-5.94, 0.06, 2.04, 5.94, 0.10, 2.10, deck);
    // proscenium: two piers and a header, so the curtain hangs in a frame
    // piers stop at 5.9: the hall's inner face is 5.94, so 6.3 poked through it
    m.box(-5.9, 0.0, -2.3, -5.1, 6.4, -0.6, frame);
    m.box(5.1, 0.0, -2.3, 5.9, 6.4, -0.6, frame);
    m.box(-5.9, 5.5, -2.3, 5.9, 6.4, -0.6, frame);
    m.box(-5.6, 5.2, -2.1, 5.6, 5.5, -0.7, clothDark);      // valance
    // curtain: pleats of IRREGULAR depth and width. Evenly spaced identical
    // folds read as stripes on a flat plane; the reference cloth sags and varies.
    for (let i = 0; i < 26; i++) {
      const x = -5.5 + i * (11.0 / 25);
      const wobble = Math.sin(i * 1.7) * 0.035;
      const wide = 0.10 + Math.abs(Math.cos(i * 0.9)) * 0.05;
      const depth = -1.70 - Math.abs(Math.sin(i * 1.3)) * 0.20;
      m.box(x - wide + wobble, 0.82, -2.0, x + wide + wobble, 5.10,
            depth, (i % 2) ? clothDark : cloth);
    }
    // gathered swags under the valance: three arcs made of stepped blocks, so the
    // top of the curtain is gathered rather than cut off straight
    for (let s = 0; s < 3; s++) {
      for (let i = 0; i < 9; i++) {
        const u = i / 8, sag = Math.sin(u * Math.PI) * 0.34;
        const x = -5.46 + s * 3.66 + u * 3.32;
        m.box(x, 5.10 - sag - 0.16, -1.86, x + 0.42, 5.10 - sag, -1.70,
              (i % 2) ? cloth : clothDark);
      }
    }
    m.box(-5.5, 0.0, -2.05, 5.5, 0.82, -1.9, clothDark);    // under-curtain gap
    return { deck, lip, cloth };
  },
  // the podium on that stage: panel, top overhang, angled reading face
  stage_podium: (m) => {
    const wood = m.mat('wood', ...psi(96, 68, 46));
    const dark = m.mat('wood_dark', ...psi(66, 46, 32));
    m.box(-0.30, 0.0, -0.22, 0.30, 0.90, 0.22, wood);
    m.box(-0.33, 0.90, -0.25, 0.33, 0.96, 0.25, dark);      // top overhang
    m.quad([-0.30, 1.08, 0.24], [0.30, 1.08, 0.24],
           [0.30, 0.96, 0.02], [-0.30, 0.96, 0.02], wood);   // reading slope
    m.box(-0.30, 1.06, 0.24, 0.30, 1.10, 0.28, dark);        // slope lip
    m.box(-0.30, 1.02, -0.06, 0.30, 1.10, -0.02, dark);      // back rail
    m.box(-0.22, 0.28, 0.22, 0.22, 0.72, 0.24, dark);       // recessed panel
    m.box(-0.10, 0.06, 0.23, 0.10, 0.22, 0.25, dark);       // badge
    return { wood, dark };
  },
  // rooftop water tank: bands, four legs, a ladder and an inlet pipe. The
  // procedural version was a cylinder with three hoops - no legs visible at
  // gameplay distance, so it read as a grey drum sitting on the deck.
  rooftop_tank: (m) => {
    const steel = m.mat('metal', ...psi(104, 100, 94));
    const band = m.mat('metal_dark', ...psi(62, 60, 58));
    const r = 0.85, base = 0.30;
    m.cyl(0, 0, base, base + 1.60, r, r, 12, steel);
    for (let i = 0; i < 3; i++) m.cyl(0, 0, base + 0.22 + i * 0.55, base + 0.32 + i * 0.55, r + 0.03, r + 0.03, 12, band);
    m.cyl(0, 0, base + 1.60, base + 1.72, r * 0.55, 0.10, 8, band);        // hatch
    for (let i = 0; i < 4; i++) {
      const a = Math.PI / 4 + i * Math.PI / 2;
      const lx = Math.cos(a) * r * 0.72, lz = Math.sin(a) * r * 0.72;
      m.box(lx - 0.06, 0.0, lz - 0.06, lx + 0.06, base, lz + 0.06, band);
    }
    m.box(-0.06, 0.0, -r - 0.10, 0.06, base + 1.30, -r - 0.02, band);       // ladder rails
    m.box(0.42, 0.0, -r - 0.10, 0.54, base + 1.30, -r - 0.02, band);
    for (let i = 0; i < 6; i++)
      m.box(-0.06, 0.22 + i * 0.22, -r - 0.10, 0.54, 0.28 + i * 0.22, -r - 0.04, band);
    m.cyl(r * 0.55, 0.0, 0.0, base, 0.09, 0.09, 8, band);                  // inlet riser
    return { steel, band };
  },
  // rooftop condenser unit: fins, a fan disc and two pipes, so the deck has
  // something mechanical at ground level beside the head-house
  roof_ac: (m) => {
    const shell = m.mat('metal', ...psi(96, 96, 98));
    const dark = m.mat('metal_dark', ...psi(46, 48, 52));
    m.box(-0.62, 0.0, -0.36, 0.62, 0.86, 0.36, shell);
    m.box(-0.56, 0.10, 0.36, 0.56, 0.78, 0.40, dark);                      // grille
    for (let i = 0; i < 7; i++)
      m.box(-0.54, 0.14 + i * 0.09, 0.40, 0.54, 0.18 + i * 0.09, 0.43, shell);
    m.cyl(0.0, -0.02, 0.86, 0.90, 0.30, 0.30, 10, dark);                   // fan disc
    m.box(-0.30, 0.86, -0.10, 0.30, 0.92, 0.10, shell);
    m.cyl(0.48, 0.22, 0.0, 0.30, 0.05, 0.05, 6, dark);                     // pipes
    m.cyl(-0.44, 0.26, 0.0, 0.34, 0.05, 0.05, 6, dark);
    return { shell, dark };
  },
  // one city block, drawn many times at different scales for the skyline behind
  // the roof. The 30 procedural boxes it replaces were identical dark cuboids
  // with no roof furniture, which is what read as "unfinished level" at night.
  cityblock: (m) => {
    const wall = m.mat('brick', ...psi(62, 60, 60));
    const trim = m.mat('plaster', ...psi(96, 94, 90));
    const dark = m.mat('metal_dark', ...psi(30, 30, 34));
    const H = 12.0, W = 6.0, D = 6.0;
    m.box(-W / 2, 0, -D / 2, W / 2, H, D / 2, wall);
    m.box(-W / 2 - 0.15, H - 0.30, -D / 2 - 0.15, W / 2 + 0.15, H, D / 2 + 0.15, trim);
    m.box(-W / 2 - 0.10, H - 1.6, -D / 2 - 0.10, W / 2 + 0.10, H - 1.5, D / 2 + 0.10, trim);
    for (let fl = 0; fl < 4; fl++) {
      for (let k = 0; k < 3; k++) {
        const wx = -1.8 + k * 1.8, wy = 1.6 + fl * 2.7;
        m.box(wx - 0.42, wy - 0.55, D / 2 - 0.02, wx + 0.42, wy + 0.55, D / 2 + 0.08, dark);
        m.box(wx - 0.42, wy - 0.55, -D / 2 - 0.08, wx + 0.42, wy + 0.55, -D / 2 + 0.02, dark);
      }
    }
    m.box(1.2, H, -1.4, 2.9, H + 0.9, 0.2, trim);          // roof hut
    m.cyl(-2.0, 1.4, H, H + 1.4, 0.55, 0.55, 8, trim);     // water tank
    return { wall, trim, dark };
  },
  // the block the rooftop deck sits on: authored with its top at y = 0 and its
  // base at -18.2 (rooms.cpp draws it there), so the deck is genuinely its roof
  roofblock: (m) => {
    const wall = m.mat('brick', ...psi(78, 68, 62));
    const trim = m.mat('plaster', ...psi(112, 106, 96));
    const dark = m.mat('metal_dark', ...psi(40, 40, 44));
    const W = 16.0, D = 14.0, H = 18.2, hw = W / 2, hd = D / 2;
    m.box(-hw, -H, -hd, hw, 0, hd, wall);
    m.box(-hw - 0.10, -0.06, -hd - 0.10, hw + 0.10, 0.0, hd + 0.10, trim);   // coping
    m.box(-hw - 0.08, -H + 3.2, -hd - 0.08, hw + 0.08, -H + 3.5, hd + 0.08, trim);
    for (let fl = 0; fl < 3; fl++) {
      for (let k = 0; k < 6; k++) {
        const wx = -6.4 + k * 2.55;
        const wy = -3.4 - fl * 5.6;
        // -Z face (the one the drop looks at) and -X face, both with reveals
        m.box(wx - 0.55, wy - 0.72, -hd - 0.10, wx + 0.55, wy + 0.72, -hd + 0.02, dark);
        m.box(wx - 0.64, wy - 0.80, -hd - 0.12, wx + 0.64, wy - 0.70, -hd + 0.06, trim);
        if (k < 3) {
          const wz = -4.2 + k * 3.6;
          m.box(-hw - 0.10, wy - 0.72, wz - 0.55, -hw + 0.02, wy + 0.72, wz + 0.55, dark);
          m.box(-hw - 0.12, wy - 0.80, wz - 0.64, -hw + 0.06, wy - 0.70, wz + 0.64, trim);
          // the +X and +Z faces need them too: from outside (7,7,18) the block was
          // a blank wall, because every reveal was on the two faces only the drop
          // can see.
          m.box(hw - 0.02, wy - 0.72, wz - 0.55, hw + 0.10, wy + 0.72, wz + 0.55, dark);
          m.box(hw - 0.06, wy - 0.80, wz - 0.64, hw + 0.12, wy - 0.70, wz + 0.64, trim);
          m.box(wx - 0.55, wy - 0.72, hd - 0.02, wx + 0.55, wy + 0.72, hd + 0.10, dark);
          m.box(wx - 0.64, wy - 0.80, hd - 0.06, wx + 0.64, wy - 0.70, hd + 0.12, trim);
        }
      }
    }
    m.box(-hw - 0.12, -H + 0.0, -hd - 0.12, hw + 0.12, -H + 0.20, hd + 0.12, trim);  // base
    return { wall, trim, dark };
  },

  // CRT television: casing, deep bezel, recessed screen well, control strip and
  // a sagging aerial. Real metres (the living room draws it at 1.0). Front +Z.
  // The emissive screen is still drawn by the room so it can flicker.
  tv_crt: (m) => {
    const caseM = m.mat('plastic', ...psi(52, 50, 48));
    const dark = m.mat('plastic_dark', ...psi(30, 30, 32));
    const chrome = m.mat('metal', ...psi(96, 92, 84));
    const hw = 0.50, h = 0.60, d = 0.30;          // 1.0 x 0.6 x 0.6 m set
    m.box(-hw, 0.0, -d, hw, h, d, caseM);
    // front bezel proud of the casing, so the screen sits in a well
    m.box(-hw, 0.0, d, hw, h, d + 0.03, dark);
    m.box(-hw + 0.06, 0.09, d + 0.005, hw - 0.06, h - 0.09, d + 0.035, caseM);
    m.box(-hw + 0.10, 0.13, d + 0.03, hw - 0.16, h - 0.13, d + 0.04, dark);  // screen well
    // control strip down the right of the bezel
    m.box(hw - 0.13, 0.14, d + 0.035, hw - 0.06, h - 0.14, d + 0.05, dark);
    for (let i = 0; i < 3; i++)
      m.box(hw - 0.115, 0.20 + i * 0.075, d + 0.048, hw - 0.075, 0.235 + i * 0.075, d + 0.06, chrome);
    // back bulge and vents
    m.box(-0.36, 0.06, -d - 0.09, 0.36, h - 0.09, -d, caseM);
    for (let i = 0; i < 5; i++)
      m.box(-0.28, 0.16 + i * 0.075, -d - 0.10, 0.28, 0.19 + i * 0.075, -d - 0.085, dark);
    // aerial: two rods, one bent, on a small base
    m.cyl(0.22, -0.06, h - 0.02, h + 0.06, 0.03, 0.025, 8, caseM, true);
    const rod = (ax, az, len, tilt) => {
      m.cyl(ax, az, h + 0.05, h + 0.05 + len * Math.cos(tilt), 0.012, 0.008, 6, chrome, true);
      m.box(ax - 0.006, h + 0.05 + len * Math.cos(tilt), az - 0.006,
            ax + 0.006, h + 0.05 + len * Math.cos(tilt) + len * Math.sin(tilt), az + 0.006, chrome);
    };
    rod(0.18, -0.06, 0.30, 0.22);
    rod(0.26, -0.02, 0.22, 0.38);
    // feet
    m.box(-0.42, -0.03, -0.22, -0.34, 0.0, -0.14, dark);
    m.box(0.34, -0.03, -0.22, 0.42, 0.0, -0.14, dark);
    m.box(-0.42, -0.03, 0.14, -0.34, 0.0, 0.22, dark);
    m.box(0.34, -0.03, 0.14, 0.42, 0.0, 0.22, dark);
  },

  // Prize cup for the prologue "prizes of being an exemplary student" line.
  // Real metres (0.22 m tall), base at y = 0: plinth, stem, bowl, two handles
  // and a plaque.
  trophy: (m) => {
    const brass = m.mat('metal_warm', ...psi(150, 122, 66));
    const dark = m.mat('wood_dark', ...psi(64, 44, 30));
    const plate = m.mat('metal', ...psi(120, 116, 104));
    m.box(-0.055, 0.0, -0.055, 0.055, 0.045, 0.055, dark);      // plinth
    m.box(-0.040, 0.045, -0.040, 0.040, 0.055, 0.040, brass);
    m.cyl(0, 0, 0.055, 0.085, 0.016, 0.012, 8, brass, true);    // stem
    m.cyl(0, 0, 0.085, 0.115, 0.012, 0.052, 10, brass, true);   // bowl flare
    m.cyl(0, 0, 0.115, 0.165, 0.052, 0.048, 12, brass, false);  // cup
    m.cyl(0, 0, 0.165, 0.172, 0.048, 0.046, 12, brass, true);   // lip
    // handles: two square loops in the cup's plane
    for (const sx of [-1, 1]) {
      m.box(sx * 0.048, 0.105, -0.008, sx * 0.086, 0.125, 0.008, brass);
      m.box(sx * 0.048, 0.125, -0.008, sx * 0.062, 0.158, 0.008, brass);
      m.box(sx * 0.074, 0.125, -0.008, sx * 0.086, 0.158, 0.008, brass);
    }
    m.box(-0.030, 0.012, 0.055, 0.030, 0.034, 0.060, plate);    // plaque
  },

  // Coffee table: slab top with a proud lip, tapered legs, a lower shelf and the
  // remote plus a folded paper left on it. 1.1 x 0.5 m, 0.42 m tall.
  coffee_table: (m) => {
    const wl = m.mat('wood', ...psi(96, 72, 52));
    const wd = m.mat('wood_dark', ...psi(72, 54, 38));
    const paper = m.mat('paper', ...psi(190, 184, 170));
    m.box(-0.55, 0.38, -0.25, 0.55, 0.42, 0.25, wl);
    m.box(-0.52, 0.34, -0.22, 0.52, 0.38, 0.22, wd);       // apron below the top
    for (const [lx, lz] of [[-0.48, -0.19], [0.48, -0.19], [-0.48, 0.19], [0.48, 0.19]]) {
      m.box(lx - 0.028, 0.0, lz - 0.028, lx + 0.028, 0.34, lz + 0.028, wd);
    }
    m.box(-0.50, 0.14, -0.20, 0.50, 0.17, 0.20, wd);       // shelf
    m.box(-0.30, 0.42, -0.12, -0.02, 0.428, 0.06, paper);   // folded paper
    m.box(0.14, 0.42, -0.06, 0.30, 0.445, 0.02, m.mat('plastic_dark', ...psi(28, 28, 30)));
    m.box(0.14, 0.445, -0.02, 0.30, 0.452, 0.02, m.mat('metal', ...psi(96, 92, 84)));
  },

  // Framed picture for the living-room wall. The first version used a dull
  // cloth panel and a dark frame, and at 240 lines it read as a recessed vent in
  // the plaster rather than a picture - it needs a hue the wall does not have and
  // a sky/land split wide enough to survive the downscale. Bottom edge at y = 0,
  // front +Z.
  wall_picture: (m) => {
    const frame = m.mat('wood_dark', ...psi(74, 52, 34));
    const mat = m.mat('paper', ...psi(176, 168, 152));
    const sky = m.mat('cloth', ...psi(104, 120, 146));
    const land = m.mat('cloth_dark', ...psi(64, 82, 58));
    const sun = m.mat('plaster', ...psi(216, 198, 152));
    const W = 0.44, H = 0.30;
    m.box(-W, 0.0, 0.0, W, H, 0.045, frame);
    m.box(-W + 0.045, 0.045, 0.045, W - 0.045, H - 0.045, 0.052, mat);
    // the picture itself: sky over land, hard horizon, one pale disc
    m.box(-W + 0.095, 0.095, 0.052, W - 0.095, H - 0.095, 0.058, sky);
    m.box(-W + 0.095, 0.095, 0.058, W - 0.095, 0.185, 0.062, land);
    m.box(-W + 0.16, 0.20, 0.058, W - 0.24, 0.235, 0.061, sun);
    // mouldings top and bottom, so the frame reads as carpentry
    m.box(-W - 0.02, H, 0.0, W + 0.02, H + 0.035, 0.055, frame);
    m.box(-W - 0.02, -0.03, 0.0, W + 0.02, 0.0, 0.055, frame);
  },

  // Stairwell flight for ROOM_HALL, authored in the room's own coordinates so it
  // is drawn at the origin: 11 treads up toward -Z, a landing and a solid
  // balustrade with coping. Replaces 44 stamped boxes in rooms.cpp.
  hall_stairs: (m) => {
    const tread = m.mat('concrete_light', ...psi(96, 92, 86));
    const riser = m.mat('concrete', ...psi(80, 77, 72));
    const wall = m.mat('concrete', ...psi(76, 73, 68));
    const cap = m.mat('concrete_light', ...psi(104, 100, 94));
    const steps = 11;
    for (let i = 0; i < steps; i++) {
      const z = 1.00 - i * 0.30;
      const y = 0.17 * (i + 1);
      m.box(-1.07, y - 0.10, z - 0.15, 1.07, y, z + 0.15, tread);
      m.box(-1.07, y - 0.17, z + 0.130, 1.07, y, z + 0.160, riser);
      // balustrade follows the flight, one block per step (a sloped slab leaves
      // a wedge of daylight under it)
      m.box(0.97, y - 0.10, z - 0.15, 1.07, y + 0.86, z + 0.15, wall);
      m.box(0.93, y + 0.86, z - 0.15, 1.11, y + 0.92, z + 0.15, cap);
    }
    const topY = 0.17 * steps;
    m.box(-1.06, topY - 0.10, -3.70, 1.06, topY, -2.40, tread);          // landing
    m.box(0.97, topY - 0.10, -3.70, 1.07, topY + 0.92, -2.40, wall);
    m.box(0.93, topY + 0.92, -3.70, 1.11, topY + 0.98, -2.40, cap);
    // newel and the coping return at the foot
    m.box(0.93, 0.0, 1.07, 1.11, 1.00, 1.25, wall);
    m.box(0.90, 1.00, 1.04, 1.14, 1.06, 1.28, cap);
    // nosing shadow line under the top treads so the flight reads at 240 lines
    for (let i = 0; i < steps; i++) {
      const z = 1.00 - i * 0.30;
      const y = 0.17 * (i + 1);
      m.box(-1.07, y - 0.11, z + 0.14, 1.07, y - 0.09, z + 0.16, riser);
    }
  },
};

const argv = process.argv.slice(2);
const doProps = argv.includes('--props') || argv.includes('--all') || argv.length === 0;
const doRooms = argv.includes('--rooms') || argv.includes('--all');
const doPeople = argv.includes('--people') || argv.includes('--all');
// --castjson dumps the resolved cast (params, not geometry) so the Blender body
// builder can author the same 70 people without a second copy of the table.
if (argv.includes('--castjson')) {
  const dump = {};
  for (const [n, o] of Object.entries(PEOPLE))
    dump[n] = Object.assign({ height: PEOPLE_H[n] || 1.70 }, o);
  fs.writeFileSync("/tmp/cast.json", JSON.stringify(dump, null, 1));
  console.log('cast spec -> /tmp/cast.json (' + Object.keys(PEOPLE).length + ')');
}
const doExterior = argv.includes('--exterior') || argv.includes('--all');

let made = 0;
if (doProps) {
  for (const [name, fn] of Object.entries(RECIPES)) {
    const m = new Mesh();
    fn(m);
    const h = m.horiz();
    if (h > 0.0001) m.scale(1.0 / h);           // normalise: max horizontal = 1.0
    const tris = writeGLB(path.join(OUT_PROPS, `${name}.glb`), m, name);
    console.log(`${name.padEnd(12)} ${String(tris).padStart(4)} tris  ${m.mats.length} mat`);
    made++;
  }
}
// Height per character, in real metres. The engine draws people with
// Person.scale = 1.0 against a metre-sized world (DrawPersonGlb), so the cast
// must be authored in metres - normalising people by max horizontal like the
// props made every figure ~1.9x too tall and they read as floating heads.
const PEOPLE_HEIGHT = {
  person_kid: 1.30, person_student: 1.58, person_crowd: 1.62,
  person_teacher: 1.70, person_parent: 1.72, person_invigilator: 1.70,
  person_shopkeeper: 1.68, person_old_man: 1.64, person_guard: 1.76,
  // Variants are individuals: a second child is still a child, and the adults
  // differ enough in height that a row of them does not read as copies. Every
  // one of these used to fall through to the 1.70 default.
  person_kid_2: 1.36, person_old_man_2: 1.59, person_guard_2: 1.79,
  person_father: 1.74, person_father_2: 1.67, person_invigilator_2: 1.63,
  person_student_3: 1.55, person_student_4: 1.61, person_student_5: 1.52,
  person_student_6: 1.66, person_crowd_3: 1.57, person_crowd_4: 1.69,
};

if (doPeople) {
  for (const [name, fn] of Object.entries(RECIPES_PEOPLE)) {
    const m = new Mesh();
    fn(m);
    const h = m.height();
    const target = PEOPLE_H[name] || PEOPLE_HEIGHT[name] || 1.70;
    if (h > 0.0001) m.scale(target / h);        // real metres, standing on y = 0
    const tris = writeGLB(path.join(OUT_PROPS, `${name}.glb`), m, name);
    console.log(`${name.padEnd(18)} ${String(tris).padStart(4)} tris  ${m.mats.length} mat`);
    made++;
  }
}
if (doRooms) {
  for (const id of Object.keys(ROOMS)) {
    const m = buildRoom(id);
    const tris = writeGLB(path.join(OUT_ROOMS, `${id}.glb`), m, id);
    console.log(`room ${id.padEnd(9)} ${String(tris).padStart(4)} tris`);
    made++;
  }
}
if (doExterior) {
  for (const [name, fn] of Object.entries(EXTERIORS)) {
    const m = new Mesh();
    fn(m);
    const tris = writeGLB(path.join(OUT_LIB, `${name}.glb`), m, name);
    console.log(`ext ${name.padEnd(13)} ${String(tris).padStart(4)} tris  ${m.mats.length} mat`);
    made++;
  }
}
console.log(`--- ${made} GLB files written ---`);
