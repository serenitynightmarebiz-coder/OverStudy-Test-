#!/bin/bash
# dl.sh <page-url> <tag> : itch download via its own API, all uploads concatenated
PAGE="$1"; TAG="$2"; UA="Mozilla/5.0"
rm -f ck.txt
TOK=$(curl -sL -c ck.txt -b ck.txt -A "$UA" "$PAGE" -o page.html && grep -oE 'csrf_token" value="[^"]+' page.html | head -1 | sed 's/.*value="//')
U=$(curl -s -c ck.txt -b ck.txt -A "$UA" -X POST "$PAGE/download_url" -H "Referer: $PAGE" -H "X-CSRFToken: $TOK" -d "csrf_token=$TOK" | python3 -c "import sys,json;print(json.load(sys.stdin).get('url',''))" 2>/dev/null)
[ -z "$U" ] && { echo "$TAG: no download url (rate limited?)"; exit 1; }
curl -s -c ck.txt -b ck.txt -A "$UA" "$U" -o files.html
for ID in $(grep -oE 'data-upload_id="[0-9]+"' files.html | grep -oE '[0-9]+'); do
  NAME=$(python3 - "$ID" <<'PY'
import re,sys
h=open('files.html',encoding='utf-8',errors='ignore').read()
i=h.find('data-upload_id="%s"'%sys.argv[1])
seg=h[max(0,i-400):i+400]
m=re.search(r'title="([^"]{1,60})"',seg)
print(m.group(1).replace(' ','_') if m else 'upload_%s.zip'%sys.argv[1])
PY
)
  S=$(curl -sL -c ck.txt -b ck.txt -A "$UA" -X POST "$PAGE/file/$ID?source=game_download" -H "Referer: $U" -H "X-CSRFToken: $TOK" -d "csrf_token=$TOK" | python3 -c "import sys,json;print(json.load(sys.stdin).get('url',''))" 2>/dev/null)
  [ -z "$S" ] && { echo "  $TAG/$NAME: no url"; continue; }
  curl -s "$S" -o "${TAG}__${NAME}" -w "  $TAG/$NAME %{size_download}b\n"
done
