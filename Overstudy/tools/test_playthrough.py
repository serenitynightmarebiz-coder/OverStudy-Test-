#!/usr/bin/env python3
"""test_playthrough.py - the game must be completable, start to finish, by machine.

The court verdict's condition 1 asked for human playthrough evidence; real
hardware is not available, so this gate asks for something a machine can prove:
an autoplay run (OV_SPEED-accelerated) that starts at the disclaimer and reaches
the ending, visiting the story's scenes along the way, never stalling.

Evidence source: the game log written with OV_DEBUG=1, which records every
SCENE start and STEP transition. Parsed, not trusted: the run's own stdout says
nothing about completion.

RED when written: no full-playthrough log exists anywhere.

Usage: python3 tools/test_playthrough.py [game-log-file]
       (without an argument this looks for recordings/playthrough.log)
"""

import os
import re
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DEFAULT = os.path.join(ROOT, 'recordings', 'playthrough.log')

# A single run follows one branch, so it cannot visit all 26 scenes; the
# validate gate already proves 26/26 reachable across branches. What one run
# must do is move through the story without stalling and reach the ending.
MIN_SCENES = 14
STALL_SECONDS = 900.0        # 15 real minutes between events = stuck
END_SCENE = 'book'
# The full story at a human's reading pace must land near one hour. The estimate
# is wall span x OV_SPEED (the game clock accumulates scaled time, so a 4x run's
# span quadruples back to the 1x experience). Band is generous: pacing may drift
# +-25% without a tuning pass being a failure.
EST_MIN, EST_MAX = 50.0, 75.0


def parse(path):
    scenes = []          # (index, id) in start order
    events = []          # (timestamp, kind, detail)
    # The game log stamps events with time-of-day only (log.cpp writes
    # HH:MM:SS.mmm), no date - the first parser expected a date prefix and
    # matched zero lines in an 81k-line log full of events.
    ts_re = re.compile(r'^(\d{2}:\d{2}:\d{2}\.\d{3}) \[(SCENE|STEP)\] (.*)$')
    for line in open(path, errors='replace'):
        m = ts_re.match(line)
        if not m:
            continue
        ts = datetime.strptime(m.group(1), '%H:%M:%S.%f')
        kind, detail = m.group(2), m.group(3)
        events.append((ts, kind, detail))
        if kind == 'SCENE' and detail.startswith('start '):
            mm = re.match(r'start (-?\d+) \'([a-z0-9_]+)\'', detail)
            if mm:
                scenes.append((int(mm.group(1)), mm.group(2)))
    return scenes, events


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
    speed = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
    if not os.path.exists(path):
        print('no playthrough log at %s' % path)
        print('produce one with: xvfb-run -a env OV_COLOR=1 OV_DEBUG=1 OV_SPEED=4 '
              './build/overstudy --auto > recordings/playthrough.log 2>&1')
        return 1

    scenes, events = parse(path)
    fails = []

    ids = [s[1] for s in scenes]
    distinct = sorted(set(ids))
    print('scenes started: %d (%d distinct: %s)' % (len(ids), len(distinct), ' '.join(distinct)))
    if len(distinct) < MIN_SCENES:
        fails.append('only %d distinct scenes visited (< %d)' % (len(distinct), MIN_SCENES))

    if not ids or ids[-1] != END_SCENE:
        fails.append('the run did not reach the ending scene %r (last: %r)'
                     % (END_SCENE, ids[-1] if ids else None))

    if len(events) < 2:
        fails.append('no step transitions recorded')
    else:
        biggest = 0.0
        for a, b in zip(events, events[1:]):
            gap = (b[0] - a[0]).total_seconds()
            biggest = max(biggest, gap)
        print('events: %d   largest gap between events: %.0f s' % (len(events), biggest))
        if biggest > STALL_SECONDS:
            fails.append('the run stalled: %.0f s between events (limit %.0f)'
                         % (biggest, STALL_SECONDS))
        span = (events[-1][0] - events[0][0]).total_seconds()
        est = span * speed / 60.0
        print('run span: %.1f min at %gx -> estimated 1x playthrough: %.1f min'
              % (span / 60.0, speed, est))
        if not EST_MIN <= est <= EST_MAX:
            fails.append('estimated 1x playthrough is %.1f min (band %.0f-%.0f)'
                         % (est, EST_MIN, EST_MAX))

    if fails:
        print('\nFAIL:')
        for f in fails:
            print('  - ' + f)
        return 1
    print('\nok - the game plays through to the ending')
    return 0


if __name__ == '__main__':
    sys.exit(main())
