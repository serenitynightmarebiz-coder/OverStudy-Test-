#!/usr/bin/env python3
"""Merge the colliding skills between the vendored library and the upstream pack.

The repo carries a vendored skill library (`.agents/skills`) and, beside it, the
upstream Claude Code Game Studios pack (`.agents/game-studios/skills`) from the
same lineage. 73 skill names exist in both, and no pair is byte-identical: the
upstream copy is a different revision of the same document.

Merging by "take the newer file" loses whatever the other revision knew, so the
merge here is structural:

  * frontmatter - union of keys; the local value wins where both define a key,
    because the local copy is the one this project's other files reference;
  * body - sections keyed by their `## ` heading. A heading present on one side
    only is kept as-is; a heading present on both keeps the longer body, since a
    revision that dropped half a section is almost always the older one.

Everything is backed up before a byte changes, and the script is a dry run by
default.

    python3 tools/merge_skills.py            # report only
    python3 tools/merge_skills.py --apply    # write the merged files
"""
import argparse
import json
import os
import re
import shutil
import sys
from datetime import datetime

LOCAL = ".agents/skills"
UPSTREAM = ".agents/game-studios/skills"
BACKUP_DIR = "/tmp/skill-merge-backup"


def split_front(text):
    """Return (frontmatter lines, body). Frontmatter is a leading --- block."""
    if not text.startswith("---"):
        return [], text
    end = text.find("\n---", 3)
    if end < 0:
        return [], text
    front = text[3:end].strip("\n").splitlines()
    body = text[end + 4:]
    if body.startswith("\n"):
        body = body[1:]
    return front, body


def parse_front(lines):
    """Ordered key -> value. Values keep their YAML text verbatim."""
    out = {}
    key = None
    for line in lines:
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if m:
            key = m.group(1)
            out[key] = m.group(2)
        elif key and line.strip():
            out[key] += "\n" + line          # continuation of a folded value
    return out


def render_front(pairs):
    return "---\n" + "\n".join("%s: %s" % (k, v) for k, v in pairs) + "\n---\n"


def split_sections(body):
    """Body -> (preamble, [(heading, text)]). `## ` headings only."""
    lines = body.splitlines(keepends=True)
    preamble, sections = [], []
    cur_head, cur = None, []
    for line in lines:
        if line.startswith("## "):
            if cur_head is None:
                preamble = cur
            else:
                sections.append((cur_head, "".join(cur)))
            cur_head, cur = line.strip(), [line]
        else:
            cur.append(line)
    if cur_head is None:
        preamble = cur
    else:
        sections.append((cur_head, "".join(cur)))
    return "".join(preamble), sections


def dedupe_sections(text):
    """Collapse identical repeated `## ` headings.

    A source revision can use the same heading twice (once in the body, once in
    an example). Keying by heading removed the duplicate on the way in, but a
    chosen block can itself contain the heading again, so the merged file is
    checked once more here: the longer block wins and the shorter is dropped.
    """
    pre, secs = split_sections(text)
    best, order = {}, []
    for head, body in secs:
        if head not in best:
            order.append(head)
            best[head] = body
        elif len(body) > len(best[head]):
            best[head] = body
    return pre + "".join(best[h] for h in order)


def merge(name, local_text, up_text):
    lf, lb = split_front(local_text)
    uf, ub = split_front(up_text)
    lp, up = parse_front(lf), parse_front(uf)

    keys = list(lp.keys())
    for k in up:
        if k not in keys:
            keys.append(k)
    front = [(k, lp.get(k, up.get(k, ""))) for k in keys]

    lpre, lsec = split_sections(lb)
    upre, usec = split_sections(ub)
    pre = lpre if len(lpre) >= len(upre) else upre

    order, chosen = [], {}
    for head, txt in lsec:
        order.append(head)
        chosen[head] = ("local", txt)
    for head, txt in usec:
        if head not in chosen:
            order.append(head)
            chosen[head] = ("upstream", txt)
        else:
            ltxt = chosen[head][1]
            if len(txt) > len(ltxt) * 1.10:      # upstream is materially fuller
                chosen[head] = ("upstream", txt)

    body = dedupe_sections(pre + "".join(chosen[h][1] for h in order))
    picks = {h: chosen[h][0] for h in order}
    return render_front(front) + "\n" + body.rstrip() + "\n", picks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    names = sorted(set(os.listdir(LOCAL)) & set(os.listdir(UPSTREAM)))
    report = {"collisions": len(names), "merged": [], "unchanged": [], "errors": []}
    for name in names:
        lp = os.path.join(LOCAL, name, "SKILL.md")
        upath = os.path.join(UPSTREAM, name, "SKILL.md")
        if not (os.path.isfile(lp) and os.path.isfile(upath)):
            report["errors"].append({"skill": name, "why": "missing SKILL.md"})
            continue
        local_text = open(lp, encoding="utf8").read()
        up_text = open(upath, encoding="utf8").read()
        if local_text == up_text:
            report["unchanged"].append(name)
            continue
        try:
            merged, picks = merge(name, local_text, up_text)
        except Exception as e:                      # noqa: BLE001 - report, never abort
            report["errors"].append({"skill": name, "why": str(e)})
            continue
        if not merged.startswith("---") or "\n---" not in merged:
            report["errors"].append({"skill": name, "why": "frontmatter lost"})
            continue
        grew = len(merged) - len(local_text)
        report["merged"].append({
            "skill": name,
            "local_bytes": len(local_text),
            "upstream_bytes": len(up_text),
            "merged_bytes": len(merged),
            "delta_vs_local": grew,
            "upstream_sections_used": sum(1 for v in picks.values() if v == "upstream"),
        })
        if args.apply:
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            dst = os.path.join(BACKUP_DIR, stamp, name)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(lp, dst)
            with open(lp, "w", encoding="utf8") as fh:
                fh.write(merged)

    print(json.dumps(report, indent=1))
    if not args.apply:
        print("\n(dry run - pass --apply to write; backups go to %s)" % BACKUP_DIR, file=sys.stderr)


if __name__ == "__main__":
    main()
