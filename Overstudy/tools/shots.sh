#!/bin/sh
# shots.sh - the cinematic still set, captured from the game's own cameras.
#
# Six frames, one per location, at 300 frames so the opening Fade and "DAY n"
# card are behind us, with OV_NOHUD=1 so the stills carry no HUD. OV_COLOR=1 is
# the graded post path; without it every capture is the ungraded fallback and the
# two are not comparable (see docs/OVERSTUDY-PROJECT-NOTES.md).
#
# The study gets an explicit camera because its default is the gameplay view - the
# hero angle looks down the desk toward the window instead.
#
# Usage: sh tools/shots.sh [output-dir]
set -e
OUT=${1:-/workspace/downloads/cinematic}
cd "$(dirname "$0")/.."
mkdir -p "$OUT"

shot() {   # shot <scene> <name> [OV_CAM]
    if [ -n "$3" ]; then
        OV_CAM="$3" xvfb-run -a -s '-screen 0 1280x720x24' \
            env OV_COLOR=1 OV_NOHUD=1 ./build/overstudy --shot "$1" 300 >/dev/null 2>&1
    else
        xvfb-run -a -s '-screen 0 1280x720x24' \
            env OV_COLOR=1 OV_NOHUD=1 ./build/overstudy --shot "$1" 300 >/dev/null 2>&1
    fi
    mv "shot_$1.png" "$OUT/cin_$2.png"
    echo "  cin_$2.png"
}

echo "capturing:"
shot 3  auditorium
shot 12 street
shot 18 stairwell
shot 20 rooftop
shot 23 classroom
shot 25 study_night "1.60,1.35,1.40,-0.40,1.05,-1.60"

python3 - "$OUT" <<'PY'
import os, sys
from PIL import Image
out = sys.argv[1]
names = ['auditorium', 'street', 'stairwell', 'rooftop', 'classroom', 'study_night']
tiles = [Image.open(os.path.join(out, 'cin_%s.png' % n)).convert('RGB') for n in names]
w, h = tiles[0].size
pad = 6
sheet = Image.new('RGB', (w * 3 + pad * 4, h * 2 + pad * 3), (16, 15, 14))
for i, t in enumerate(tiles):
    sheet.paste(t, (pad + (i % 3) * (w + pad), pad + (i // 3) * (h + pad)))
sheet.save(os.path.join(out, 'contact_sheet.png'))
print('  contact_sheet.png  %dx%d' % sheet.size)
PY
