#!/bin/bash
# itchdl.sh <page-url> <game-slug> <out.zip>
set -e
PAGE="$1"; SLUG="$2"; OUT="$3"
UA="Mozilla/5.0"
CSRF=$(curl -sL -c ck.txt -b ck.txt -A "$UA" "$PAGE" -o dl_page.html && grep -oE 'csrf_token" value="[^"]+' dl_page.html | head -1 | sed 's/.*value="//')
URL=$(curl -s -c ck.txt -b ck.txt -A "$UA" -X POST "$PAGE/download_url" -H "Referer: $PAGE" -H "X-CSRFToken: $CSRF" -d "csrf_token=$CSRF" | python3 -c "import sys,json;print(json.load(sys.stdin)['url'])")
curl -s -c ck.txt -b ck.txt -A "$UA" "$URL" -o dl_files.html
UP=$(grep -oE 'data-upload_id="[0-9]+"' dl_files.html | head -1 | sed 's/.*="//')
SURL=$(curl -sL -c ck.txt -b ck.txt -A "$UA" -X POST "$PAGE/file/$UP?source=game_download" -H "Referer: $URL" -H "X-CSRFToken: $CSRF" -d "csrf_token=$CSRF" | python3 -c "import sys,json;print(json.load(sys.stdin)['url'])")
curl -s "$SURL" -o "$OUT" -w "downloaded %{size_download} bytes\n"
