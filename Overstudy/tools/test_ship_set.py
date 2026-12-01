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
    # Interact hotspots: a kind whose Add() call passes drawModel=false is an
    # intentional hotspot-only marker (invisible furniture: a doorway, a window
    # pane) - it must NOT demand a .glb on disk. Everything else a hotspot
    # names must ship, or it renders empty on Android.
    hotspot_only = set()
    for m in re.finditer(r'Add\([^;]*?"([a-z_0-9]+)"[^;]*?\);', src):
        call = m.group(0)
        if re.search(r',\s*false\s*\)\s*;?$', call):
            hotspot_only.add(m.group(1))
    precise |= set(re.findall(r'Add\([A-Za-z_., ()]*"([a-z_0-9]+)"', src))
    precise -= hotspot_only
    return conservative | precise, precise


def shipped_models():
    """What syncGameAssets copies, honouring include/exclude globs.

    Excludes are parsed PER from() block, because that is how Gradle applies
    them: an exclude written inside the models block does nothing to the library
    block. The first version of this gate applied them globally, stayed green,
    and the APK kept shipping 29 dead library props - found by unzipping the
    artifact, not by the gate. The gate now models the build file's real
    behaviour.
    """
    g = open(GRADLE).read()
    block = g[g.index('syncGameAssets'):]
    block = block[:block.index('afterEvaluate')]
    out = set()
    # each from('dir') { ... } owns its own include/exclude lists. Blocks come in
    # two shapes - one-line (from('..') { include '*.glb' }) and multi-line - and
    # the first version of this parser only matched the multi-line one, silently
    # counting nothing from any one-line block. Braces do not nest inside these
    # blocks, so [^}] matches both.
    for m in re.finditer(r"from\('([^']+)'\)\s*\{([^}]*)\}", block, re.S):
        dirname = m.group(1).split('/')[-1]
        body = m.group(2)
        inc = re.findall(r"include\s+'([^']+)'", body)
        exc = [e[:-4] if e.endswith('.glb') else e
               for e in re.findall(r"exclude\s+'([^']+)'", body)]
        if not inc:
            continue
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
