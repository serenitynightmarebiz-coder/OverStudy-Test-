#!/usr/bin/env python3
"""Reconstruct /workspace files from free-pi session transcripts. v2
Adds: stitched reads (offset chains) for files bigger than the read cap."""
import json, glob, os, re

SESS = os.path.expanduser("~/.free-pi/agent/sessions/--workspace--")
OUT = "/workspace"
TRAILER = re.compile(r"^\[\d+ more lines in file\. Use offset=(\d+) to continue\.\]\s*$", re.M)

def walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values(): yield from walk(v)
    elif isinstance(o, list):
        for v in o: yield from walk(v)

def norm(p):
    p = p.strip().strip("\"'")
    if p.startswith("/workspace/"): return p
    if p.startswith(("Overstudy/", "docs/", "src/", "design/", ".", "jarvis/")):
        return "/workspace/" + p
    return p

events = []
seq = 0
for f in sorted(glob.glob(SESS + "/*.jsonl")):
    with open(f) as fh:
        for line in fh:
            line = line.strip()
            if not line: continue
            try: j = json.loads(line)
            except: continue
            ts = str(j.get("timestamp", ""))
            for n in walk(j):
                if n.get("type") != "toolCall": continue
                seq += 1
                events.append((ts, seq, "call", (n.get("name"), n.get("arguments") or {}, n.get("id"))))
            m = j.get("message")
            if isinstance(m, dict) and m.get("role") == "toolResult":
                txt = "\n".join(c.get("text", "") for c in m.get("content", []) if isinstance(c, dict))
                seq += 1
                events.append((ts, seq, "result", (m.get("toolCallId"), txt)))

results = {d[0]: d[1] for t, s, k, d in sorted(events, key=lambda e: (e[0], e[1])) if k == "result"}

state = {}
version = {}          # path -> int, bumped on any state change
chain = {}            # path -> (version, {offset: text})
log = []
HEREDOC = re.compile(r"cat\s*(>>?)\s*['\"]?([^\s'\"]+)['\"]?\s*<<\s*['\"]?(\w+)['\"]?\n(.*?)\n\3\n", re.S)
MV = re.compile(r"(?:^|&&|;|\|)\s*mv\s+('\"?)([^'\";\n]+)\1\s+('\"?)([^'\";\n]+)\3")

# the 2026-11-16 restructure moved flat src/ files into Overstudy/src/<domain>/;
# the mv commands were not captured, so edits to the new paths fall back to the
# flat path's state
FALLBACK = {
    "/workspace/Overstudy/src/engine/main.cpp": "/workspace/src/main.cpp",
    "/workspace/Overstudy/src/engine/gfx.cpp": "/workspace/src/gfx.cpp",
    "/workspace/Overstudy/src/engine/game.h": "/workspace/src/game.h",
    "/workspace/Overstudy/src/engine/recorder.cpp": "/workspace/src/recorder.cpp",
    "/workspace/Overstudy/src/engine/audio.cpp": "/workspace/src/audio.cpp",
    "/workspace/Overstudy/src/engine/log.cpp": "/workspace/src/log.cpp",
    "/workspace/Overstudy/src/world/rooms.cpp": "/workspace/src/rooms.cpp",
    "/workspace/Overstudy/src/world/figures.cpp": "/workspace/src/figures.cpp",
    "/workspace/Overstudy/src/world/interact.cpp": "/workspace/src/interact.cpp",
    "/workspace/Overstudy/src/story/story.cpp": "/workspace/src/story.cpp",
    "/workspace/Overstudy/src/systems/systems.cpp": "/workspace/src/systems.cpp",
    "/workspace/Overstudy/src/ui/ui.cpp": "/workspace/src/ui.cpp",
}

def seed(p):
    """If p has no state but its flat pre-restructure source does, adopt it."""
    if p in state: return True
    src = FALLBACK.get(p)
    if src and src in state:
        state[p] = state[src]
        version[p] = version.get(p, 0) + 1
        log.append(f"SEEDED {p} <- {src} ({len(state[p])}B)")
        return True
    return False

def finalize(path):
    c = chain.pop(path, None)
    if not c: return
    ver, segs = c
    if ver != version.get(path, 0): return  # stale
    offs = sorted(segs)
    text, expect = "", 1
    for o in offs:
        if o > expect: return  # gap -> discard
        body = segs[o]
        if o == 1 and expect > 1:  # restart chain
            text, expect = "", 1
        if o < expect:
            # overlapping segment: append only the tail beyond what we have
            body = body.splitlines(True)
            body = body[expect - o:]
            body = "".join(body)
        text += body
        expect += body.count("\n") + (0 if body.endswith("\n") or not body else 0)
        expect = len(text.splitlines()) + 1
    if text.strip():
        state[path] = text
        log.append(f"STITCHED {path} ({len(text)}B, {len(offs)} segs)")

def touch(path):
    finalize(path)
    version[path] = version.get(path, 0) + 1

for ts, s, kind, data in sorted(events, key=lambda e: (e[0], e[1])):
    if kind != "call": continue
    name, args, cid = data
    if not isinstance(args, dict): continue
    if name == "write":
        p = norm(args.get("path", ""))
        if p:
            touch(p); state[p] = args.get("content", "")
    elif name == "edit":
        p = norm(args.get("path", ""))
        seed(p)
        if p not in state:
            log.append(f"EDIT-NOSTATE {p} at {ts}"); continue
        text = state[p]; bad = False
        for ed in args.get("edits", []):
            old, new = ed.get("oldText", ""), ed.get("newText", "")
            c = text.count(old) if old else 1
            if old == "" or c != 1:
                log.append(f"EDIT-MISMATCH {p}: {c} matches for {old[:60]!r} at {ts}"); bad = True; break
            text = text.replace(old, new, 1)
        if not bad:
            touch(p); state[p] = text
    elif name == "read":
        p = norm(args.get("path", ""))
        if not p or "/root/" in p: continue
        off = args.get("offset") or 1
        res = results.get(cid, "")
        if not res or res.startswith("Read image file") or "does not support images" in res[:80]: continue
        if "No such file" in res[:60] or "Is a directory" in res[:60]: continue
        segs = TRAILER.sub("", res)
        ver = version.get(p, 0)
        c = chain.get(p)
        if c and c[0] == ver:
            c[1][off] = segs
        else:
            chain[p] = (ver, {off: segs})
        # if a full read (no trailer) arrived, finalize immediately
        if "more lines in file" not in res:
            finalize(p)
    elif name == "bash":
        cmd = args.get("command", "")
        hd = False
        for m in HEREDOC.finditer(cmd):
            mode, path, _tag, body = m.group(1), m.group(2), m.group(3), m.group(4)
            p = norm(path)
            if "/tmp/" in p or "/dev/" in p or not p.startswith("/workspace"): continue
            touch(p)
            if mode == ">": state[p] = body + "\n"
            else: state[p] = state.get(p, "") + body + "\n"
            hd = True
        for m in MV.finditer(cmd):
            a, b = norm(m.group(2)), norm(m.group(4))
            if a in state and b.startswith("/workspace") and "/tmp/" not in b and a != b:
                touch(a); touch(b)
                state[b] = state.pop(a)
                log.append(f"MV {a} -> {b}")
        # any bash that could mutate workspace files invalidates read chains
        if not hd and re.search(r"(rm|sed -i|git (checkout|apply|stash|reset|merge)|cp|patch|tee)", cmd):
            for m in re.finditer(r"/workspace/[\w./-]+", cmd):
                p = m.group(0)
                if os.path.splitext(p)[1] in (".cpp", ".h", ".md", ".py", ".mjs", ".c", ".txt", ".json", ".sh", ".yml", ".gradle"):
                    finalize(p); version[p] = version.get(p, 0) + 1

for p in list(chain): finalize(p)

ok = 0
for p in sorted(state):
    txt = state[p]
    if not txt.strip(): continue
    rel = p[len("/workspace/"):]
    if not rel: continue
    dest = os.path.join(OUT, rel)
    if os.path.isdir(dest): continue
    os.makedirs(os.path.dirname(dest) or "/", exist_ok=True)
    open(dest, "w").write(txt)
    ok += 1
print(f"recovered {ok} files")
print("--- log tail ---")
for l in log[-60:]: print(l)
