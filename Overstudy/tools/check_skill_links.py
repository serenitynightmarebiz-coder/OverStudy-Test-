"""Verify every skill row in a group skill resolves to a reference SKILL.md.

Rows are counted only in link tables. A table whose header names a comparison
("Vs ...", "Role") lists companion styles rather than files; counting those
produced three permanent false "MISSING psx/..." lines.
"""
import os
import re
import glob

bad = 0
tot = 0
for sk in sorted(glob.glob(".polydev/skills/*/SKILL.md")):
    g = os.path.basename(os.path.dirname(sk))
    if g == "polydev-phone":
        continue
    block, blocks = [], []
    for line in open(sk).read().split("\n") + [""]:
        if line.startswith("|"):
            block.append(line)
        elif block:
            blocks.append(block)
            block = []
    rows = []
    for b in blocks:
        header = b[0].lower()
        if "vs " in header or " role" in header or "| role" in header:
            continue                     # comparison table, not file links
        for line in b:
            m = re.match(r"^\| `([^`]+)` \|", line)
            if m:
                rows.append(m.group(1))
    for r in rows:
        tot += 1
        p = ".polydev/reference/%s/%s/SKILL.md" % (g, r)
        if not os.path.exists(p):
            bad += 1
            print("  MISSING %s/%s" % (g, r))
    print("  %-11s rows=%d" % (g, len(rows)))
print("total rows=%d  broken=%d" % (tot, bad))
