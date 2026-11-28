#!/usr/bin/env python3
"""Diagnose why a character's face plates are not visible.

Reads the exported GLB directly (no Blender, no renderer) and answers three
questions per model, which are the only three ways a plate can fail to show:

  1. Is the c_face material present, and how many triangles use it?
  2. Is the plate in FRONT of the head skin at its own (x, z), or has it been
     placed inside the skull / behind the hair?
  3. Which way does the plate face? A plate wound away from +Y is a backface and
     disappears under culling.

    python3 tools/face_diag.py assets/models
"""
import glob
import json
import os
import struct
import sys

COMP = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2),
        5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def load_glb(path):
    data = open(path, "rb").read()
    jlen = struct.unpack("<I", data[12:16])[0]
    js = json.loads(data[20:20 + jlen])
    bin_off = 20 + jlen + 8
    return js, data[bin_off:]


def accessor(js, bins, idx):
    a = js["accessors"][idx]
    bv = js["bufferViews"][a["bufferView"]]
    fmt, size = COMP[a["componentType"]]
    n = NCOMP[a["type"]]
    stride = bv.get("byteStride") or size * n
    start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    out = []
    for i in range(a["count"]):
        off = start + i * stride
        out.append(struct.unpack_from("<" + fmt * n, bins, off))
    return out


def tri_normal(p0, p1, p2):
    ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
    return (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)


def diagnose(path):
    js, bins = load_glb(path)
    mats = [m.get("name", "") for m in js.get("materials", [])]
    face_i = [i for i, n in enumerate(mats) if n == "c_face"]
    skin_i = [i for i, n in enumerate(mats) if n == "c_skin"]
    tris = {"face": [], "skin": []}
    for mesh in js["meshes"]:
        for prim in mesh["primitives"]:
            mi = prim.get("material")
            kind = "face" if mi in face_i else ("skin" if mi in skin_i else None)
            if kind is None:
                continue
            pos = accessor(js, bins, prim["attributes"]["POSITION"])
            idx = accessor(js, bins, prim["indices"]) if "indices" in prim else \
                [(i,) for i in range(len(pos))]
            for t in range(0, len(idx), 3):
                a, b, c = idx[t][0], idx[t + 1][0], idx[t + 2][0]
                tris[kind].append((pos[a], pos[b], pos[c]))
    if not tris["face"]:
        return {"model": os.path.basename(path), "verdict": "no face material"}
    if not tris["skin"]:
        return {"model": os.path.basename(path), "verdict": "no skin material"}

    # glTF is Y-up: Y is HEIGHT and Z is depth. The first version of this check
    # compared heights and called the result "inside the head", which is exactly
    # how a wrong diagnostic invents a root cause.
    skin_z = [p[2] for t in tris["skin"] for p in t]
    skin_med = sorted(skin_z)[len(skin_z) // 2]
    face_med = sorted(p[2] for t in tris["face"] for p in t)
    face_mid = face_med[len(face_med) // 2]
    front = 1.0 if face_mid >= skin_med else -1.0     # +Z or -Z is the face side

    inside = 0
    normal_back = 0
    for t in tris["face"]:
        cx = sum(p[0] for p in t) / 3
        cy = sum(p[1] for p in t) / 3
        cz = sum(p[2] for p in t) / 3
        near = [p[2] for t2 in tris["skin"] for p in t2
                if abs(p[0] - cx) < 0.03 and abs(p[1] - cy) < 0.03]
        if near:
            edge = max(near) if front > 0 else min(near)
            if (front > 0 and cz < edge - 0.0005) or (front < 0 and cz > edge + 0.0005):
                inside += 1
        n = tri_normal(*t)
        if n[2] * front < 0:
            normal_back += 1
    total = len(tris["face"])
    return {
        "model": os.path.basename(path),
        "face_tris": total,
        "inside_skin": inside,
        "facing_back": normal_back,
        "face_depth": round(sum(p[2] for t in tris["face"] for p in t) / (total * 3), 4),
        "front": "+Z" if front > 0 else "-Z",
        "verdict": ("hidden inside head" if inside >= max(1, total // 2) else
                    "facing away" if normal_back >= max(1, total // 2) else
                    "visible"),
    }


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "assets/models"
    rows = [diagnose(p) for p in sorted(glob.glob(os.path.join(root, "person_*.glb")))]
    from collections import Counter
    c = Counter(r["verdict"] for r in rows)
    print(json.dumps(c))
    for r in rows:
        if r["verdict"] != "visible":
            print(json.dumps(r))


if __name__ == "__main__":
    main()
