#!/bin/sh
# shots.sh - the cinematic still set, captured from the game's own cameras.
#
# Six frames, one per location, with OV_NOHUD=1 so the stills carry no HUD and
# OV_COLOR=1 for the graded post path (without it every capture is the ungraded
# fallback and the two are not comparable - see docs/OVERSTUDY-PROJECT-NOTES.md).
#
# Frame counts are not decoration. --shot sits on a scene's first Say step until
# a jump, and after an OV_STEP jump the story races several steps per frame, so
# a mid-scene location is a timing target, not a wait:
#   - most scenes: 300 frames lands past the opening Fade + "DAY n" card;
#   - the street only exists inside day4 (scene 12) for a handful of frames
#     after step 8 switches the room - OV_STEP=11 with 1 frame lands on it
#     (proved by [ROOM] frame 1 draw 8 in the OV_DEBUG log).
#
# The study gets an explicit camera because its default is the gameplay view.
#
# Usage: sh tools/shots.sh [output-dir]
set -e
OUT=${1:-/workspace/downloads/cinematic}
cd "$(dirname "$0")/.."
mkdir -p "$OUT"

shot() {   # shot <scene> <frames> <name> [ov_step] [ov_cam] [ov_room]
    EXTRA=""
    [ -n "$6" ] && EXTRA="$EXTRA OV_ROOM=$6"
    [ -n "$4" ] && EXTRA="$EXTRA OV_STEP=$4"
    if [ -n "$5" ]; then
        OV_CAM="$5" xvfb-run -a -s '-screen 0 1280x720x24' \
            env OV_COLOR=1 OV_NOHUD=1 $EXTRA \
            ./build/overstudy --shot "$1" "$2" >/dev/null 2>&1
    else
        xvfb-run -a -s '-screen 0 1280x720x24' \
            env OV_COLOR=1 OV_NOHUD=1 $EXTRA \
            ./build/overstudy --shot "$1" "$2" >/dev/null 2>&1
    fi
    mv "shot_$1.png" "$OUT/cin_$3.png"
    echo "  cin_$3.png"
}

echo "capturing:"
shot 3  300 auditorium
# The street is deterministic only when forced: scene 12 reaches it mid-scene and
# the post-jump race blows past it in under three frames, so OV_ROOM pins the room
# and OV_CAM stands in the sodium lamp's pool looking down the road.
shot 12 60  street "" "-1.6,1.58,1.5,-1.6,1.15,-13.0" 8
shot 20 300 stairwell
shot 22 300 rooftop
shot 25 300 classroom
shot 27 300 study_night "" "1.60,1.35,1.40,-0.40,1.05,-1.60"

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
