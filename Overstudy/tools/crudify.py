#!/usr/bin/env python3
"""Make authored-clean GLBs read as hand-made PS1 assets.

Reference frames (design/refs/) show the target look's edges are soft, slightly
lopsided and never perfectly symmetric. Our six generators all emit tidy
axis-aligned boxes, so the only rule that can reach *every* model at once is a
geometry-level one: displace each vertex by a deterministic, hash-based wobble.

- Deterministic: same file in, same file out (stable rebuilds/diffs).
- Amplitude scales with the model (1.1% of its largest extent), clamped.
- Skipped for room shells: rooms are built from separate wall/floor meshes that
  share edges, and displacing those vertices independently opens visible holes.
- Idempotent: the applied amplitude is recorded in the asset's `extras`, so a
  second run does nothing instead of compounding the wobble.
- Normals are left alone: shading is flat-per-face in the engine, and re-deriving
  them would fight the hand-authored facet look.

Usage: python3 tools/crudify.py [--props] [--people] [--library] [--all] [--dry]
"""
import glob
import json
import math
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARK = "x-overstudy-crudify"

# person_* keep a smaller wobble: a character whose limbs are visibly displaced
# reads as broken geometry rather than as a stiff puppet.
AMPLITUDE = {"prop": 0.011, "person": 0.005, "library": 0.011}
MIN_AMP, MAX_AMP = 0.0015, 0.02


def _hash(i, salt):
    x = math.sin(i * 12.9898 + salt * 78.233) * 43758.5453
    return (x - math.floor(x)) - 0.5


def _phash(x, y, z, salt):
    """Wobble keyed on the POSITION, not the vertex index.

    Every model in this project is flat-shaded, so Blender splits vertices per
    face and no two triangles share a vertex. Displacing by vertex index moves
    each triangle's corners independently and tears the surface into loose
    triangles - which is what made the cast render as a lattice of gaps. Hashing
    the quantised position moves coincident corners together, so the mesh stays
    watertight while still being irregular."""
    qx, qy, qz = int(round(x * 1000)), int(round(y * 1000)), int(round(z * 1000))
    h = math.sin(qx * 12.9898 + qy * 78.233 + qz * 37.719 + salt * 11.135) * 43758.5453
    return (h - math.floor(h)) - 0.5


def parse_glb(path):
    with open(path, "rb") as f:
        blob = f.read()
    if blob[:4] != b"glTF":
        return None
    _, _, total = struct.unpack_from("<III", blob, 0)
    off, chunks = 12, {}
    while off < total:
        clen, ctype = struct.unpack_from("<II", blob, off)
        chunks[ctype] = blob[off + 8:off + 8 + clen]
        off += 8 + clen + ((4 - clen % 4) % 4 if clen % 4 else 0)
    js = json.loads(chunks[0x4E4F534A].decode("utf-8"))
    return js, bytearray(chunks.get(0x004E4942, b"")), blob


def write_glb(path, js, binary):
    jb = json.dumps(js, separators=(",", ":")).encode("utf-8")
    jb += b" " * ((4 - len(jb) % 4) % 4)
    bb = bytes(binary)
    bb += b"\x00" * ((4 - len(bb) % 4) % 4)
    out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(jb) + (8 + len(bb) if bb else 0))
    out += struct.pack("<II", len(jb), 0x4E4F534A) + jb
    if bb:
        out += struct.pack("<II", len(bb), 0x004E4942) + bb
    with open(path, "wb") as f:
        f.write(out)


def position_accessors(js):
    """Every accessor used as a POSITION, with its bufferView and stride."""
    out = []
    for mesh in js.get("meshes", []):
        for prim in mesh.get("primitives", []):
            ai = prim.get("attributes", {}).get("POSITION")
            if ai is None:
                continue
            acc = js["accessors"][ai]
            if acc.get("componentType") != 5126 or acc.get("type") != "VEC3":
                continue                      # quantised/half-float: leave alone
            bv = js["bufferViews"][acc["bufferView"]]
            stride = bv.get("byteStride") or 12
            start = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
            out.append((start, stride, acc["count"], acc))
    return out


# Models that must NOT be wobbled: a set piece built from parts that share edges
# (the stairwell flight's treads sit on each other) opens visible seams the moment
# each part is displaced, and the player walks on and sits on this geometry.
NO_CRUD = ('hall_stairs',)


def crudify(path, amp_scale, dry):
    if os.path.basename(path).split('.')[0] in NO_CRUD:
        return "skip"
    parsed = parse_glb(path)
    if not parsed:
        return None
    js, binary, _ = parsed
    if (js.get("asset", {}).get("extras") or {}).get(MARK):
        return "skip"
    accs = position_accessors(js)
    if not accs:
        return "skip"
    # size of the model, for a proportional amplitude
    lo = [1e9] * 3
    hi = [-1e9] * 3
    for start, stride, count, acc in accs:
        for i in range(count):
            v = struct.unpack_from("<3f", binary, start + i * stride)
            for k in range(3):
                lo[k] = min(lo[k], v[k])
                hi[k] = max(hi[k], v[k])
    extent = max(hi[k] - lo[k] for k in range(3)) or 1.0
    amp = max(MIN_AMP, min(MAX_AMP, extent * amp_scale))
    vi = 0
    for start, stride, count, acc in accs:
        for i in range(count):
            off = start + i * stride
            v = list(struct.unpack_from("<3f", binary, off))
            # displace along all three axes, keyed on the position so the seam
            # between two triangles' duplicate corners moves as one
            v[0] += _phash(v[0], v[1], v[2], 1) * amp
            v[1] += _phash(v[0], v[1], v[2], 2) * amp
            v[2] += _phash(v[0], v[1], v[2], 3) * amp
            vi += 1
            struct.pack_into("<3f", binary, off, *v)
    acc_min = [1e9] * 3
    acc_max = [-1e9] * 3
    for start, stride, count, acc in accs:
        for i in range(count):
            v = struct.unpack_from("<3f", binary, start + i * stride)
            for k in range(3):
                acc_min[k] = min(acc_min[k], v[k])
                acc_max[k] = max(acc_max[k], v[k])
    for start, stride, count, acc in accs:
        acc["min"] = acc_min
        acc["max"] = acc_max
    js.setdefault("asset", {}).setdefault("extras", {})[MARK] = round(amp, 5)
    if not dry:
        write_glb(path, js, binary)
    return round(amp, 5), extent


def reweld(path, dry):
    """Repair models crudified with the old index-keyed wobble.

    The old offsets are reproducible from the stored amplitude, so the torn
    geometry is restored exactly (position minus its old offset) and re-wobbled
    with the position-keyed hash. Amplitude is unchanged, so nothing changes size
    or character; only the cracks close."""
    parsed = parse_glb(path)
    if not parsed:
        return None
    js, binary, _ = parsed
    extras = js.get("asset", {}).get("extras") or {}
    amp = extras.get(MARK)
    if amp is None:
        return "skip"
    vi = 0
    for start, stride, count, acc in position_accessors(js):
        for i in range(count):
            off = start + i * stride
            v = list(struct.unpack_from("<3f", binary, off))
            clean = [v[k] - _hash(vi, k + 1) * amp for k in range(3)]
            clean[0] += _phash(clean[0], clean[1], clean[2], 1) * amp
            clean[1] += _phash(clean[0], clean[1], clean[2], 2) * amp
            clean[2] += _phash(clean[0], clean[1], clean[2], 3) * amp
            vi += 1
            struct.pack_into("<3f", binary, off, *clean)
    lo = [1e9] * 3
    hi = [-1e9] * 3
    for start, stride, count, acc in position_accessors(js):
        for i in range(count):
            v = struct.unpack_from("<3f", binary, start + i * stride)
            for k in range(3):
                lo[k] = min(lo[k], v[k])
                hi[k] = max(hi[k], v[k])
    for start, stride, count, acc in position_accessors(js):
        acc["min"] = lo
        acc["max"] = hi
    if not dry:
        write_glb(path, js, binary)
    return "rewelded"


def main():
    args = sys.argv[1:]
    dry = "--dry" in args
    if "--reweld" in args:
        pats = ["assets/models/*.glb", "assets/library/*.glb"]
        n = 0
        for pat in pats:
            for path in sorted(glob.glob(os.path.join(ROOT, pat))):
                r = reweld(path, dry)
                if r == "rewelded":
                    n += 1
        print("rewelded %d models%s" % (n, " (dry run)" if dry else ""))
        return
    groups = []
    if "--all" in args or "--props" in args:
        groups.append(("prop", sorted(glob.glob(os.path.join(ROOT, "assets/models/*.glb")))))
    if "--all" in args or "--people" in args:
        people = [p for p in glob.glob(os.path.join(ROOT, "assets/models/*.glb"))
                  if os.path.basename(p).startswith("person_")]
        if groups:   # --all: keep the prop group from swallowing the people
            groups[0] = (groups[0][0], [p for p in groups[0][1]
                                        if not os.path.basename(p).startswith("person_")])
        groups.append(("person", people))
    if "--all" in args or "--library" in args:
        groups.append(("library", [p for p in sorted(glob.glob(os.path.join(ROOT, "assets/library/*.glb")))
                                   if os.path.basename(p).split('.')[0] not in NO_CRUD]))
    if not groups:
        print(__doc__)
        return 1
    total = 0
    for kind, files in groups:
        done = skipped = 0
        amps = []
        for p in files:
            r = crudify(p, AMPLITUDE[kind], dry)
            if r == "skip":
                skipped += 1
            elif r:
                done += 1
                amps.append(r[0])
        total += done
        if amps:
            print(f"{kind:8s} {done:3d} files  amp {min(amps):.4f}-{max(amps):.4f}"
                  f"  skipped {skipped}")
        else:
            print(f"{kind:8s} {done:3d} files  skipped {skipped}")
    print(f"{'':8s} {total:3d} files crudified{' (dry run)' if dry else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
