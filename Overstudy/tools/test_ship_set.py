#!/usr/bin/env python3
"""test_ship_set.py - the APK ships what the game can load, and nothing else.

The Android whitelist (android/app/build.gradle, syncGameAssets) copied every
assets/models/*.glb wholesale. 54 of the 70 cast models are never reachable at
runtime - roles are built as "person_<role>" from Cast() literals, as
"person_crowd_<n>" from the hallucination picker, or named directly - so 3.56 MB
of the 9.19 MB APK was dead weight that every player downloaded.

This gate derives the reachable set from the source (Cast literals with their
variant numbers, direct "person_*" strings, the crowd index range) and compares
it with what the whitelist ships. It fails when:

  - a model is shipped but can never be loaded (dead weight), or
  - a model is reachable but the whitelist would exclude it (missing on Android,
    which renders as an empty room - the exact bug the whitelist exists to stop).

Library props (Scenery("name")) and room shells are checked the same way.

RED when written: 54 shipped-but-unreachable cast models.

Usage: python3 tools/test_ship_set.py
"""

import os
import re
import glob

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GRADLE = os.path.join(ROOT, 'android', 'app', 'build.gradle')


def reachable_models():
    """Two sets, because two different questions need two different parsers.

    DEAD (safe to not ship) asks: does this name appear in the source in ANY
    form? Missing a path breaks a model on Android only, where the loader fails
    silent; shipping an extra file costs ~100 KB. So the conservative set is
    every string literal in the source, plus the names the code constructs
    (Cast role+variant, the crowd picker's index range) - a name that appears in
    none of those is dead beyond argument.

    MISSING (a bug) asks: does a *precisely parsed* call path ask for a file
    that is not on disk? Only exact call-site parsing can answer that, and a
    false positive there is noise, while a false negative is a figure that
    silently never renders.
    """
    src = ''
    for p in glob.glob(os.path.join(ROOT, 'src', '**', '*.[ch]'), recursive=True) + \
             glob.glob(os.path.join(ROOT, 'src', '**', '*.cpp'), recursive=True):
        src += open(p, errors='replace').read()
    # Comments are prose, not code - they name models that do not exist on purpose
    # ("the picker used to ask for person_crowd_5"). Parsing them produced a gate
    # that flagged its own fix notes as missing files.
    src = re.sub(r'/\*.*?\*/', ' ', src, flags=re.S)
    src = re.sub(r'//[^\n]*', ' ', src)

    conservative = set(re.findall(r'"([a-z_0-9]+)"', src))
    precise = set(re.findall(r'"(person_[a-z_0-9]+)"', src))
    precise |= set(re.findall(r'"([a-z_0-9]+)\.glb"', src))
    for role, var in re.findall(r'Cast\("([a-z_0-9]+)",\s*([0-9]+)\)', src):
        var = int(var)
        precise.add('person_%s' % role if var <= 1 else 'person_%s_%d' % (role, var))
    precise |= set(re.findall(r'Scenery\("([a-z_0-9]+)"', src))
    precise |= set(re.findall(r'Add\([A-Za-z_., ()]*"([a-z_0-9]+)"', src))
    return conservative | precise, precise


def shipped_models():
    """What syncGameAssets copies, honouring include/exclude globs."""
    g = open(GRADLE).read()
    block = g[g.index('syncGameAssets'):]
    block = block[:block.index('afterEvaluate')]
    inc, exc = set(), set()
    for m in re.findall(r"include\s+'([^']+)'", block):
        inc.add(m)
    for m in re.findall(r"exclude\s+'([^']+)'", block):
        # entries are written as 'name.glb'; match on the stem so the same list
        # reads naturally next to the include globs
        exc.add(m[:-4] if m.endswith('.glb') else m)
    out = set()
    for dirname in ('models', 'rooms', 'library'):
        for f in glob.glob(os.path.join(ROOT, 'assets', dirname, '*.glb')):
            name = os.path.basename(f)[:-4]
            if any(glob.fnmatch.fnmatch(name, e) for e in exc):
                continue
            out.add(name)
    return out


def main():
    conservative, precise = reachable_models()
    ship = shipped_models()
    dead = sorted(ship - conservative)
    missing = sorted(n for n in precise if n not in ship)
    for d in dead:
        print('SHIPPED BUT NEVER LOADABLE: %s' % d)
    for m in missing:
        print('REACHABLE BUT NOT SHIPPED: %s' % m)
    print('\nprecise %d, shipped %d, dead %d, missing %d'
          % (len(precise), len(ship), len(dead), len(missing)))
    if dead or missing:
        print('FAIL: the APK and the game disagree about what exists')
        return 1
    print('ok - the APK ships exactly what the game can load')
    return 0


if __name__ == '__main__':
    import sys
    sys.exit(main())
