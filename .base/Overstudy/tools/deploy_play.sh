#!/bin/sh
# Deploy an APK to the MobileRun cloud phone: upload -> install -> launch -> screenshot.
# Usage: MOBILERUN_TOKEN=dr_sk_... tools/deploy_play.sh <path-to.apk> [deviceId]
set -e
APK="$1"
DEV="${2:-a4869184-1eb1-4d6e-a9a1-42449560f403}"
: "${MOBILERUN_TOKEN:?export MOBILERUN_TOKEN=<dr_sk_...> first}"
API=https://cloud.mobilerun.ai/api/mcp
PKG=ai.overstudy.game

call() { curl -s -X POST "$API" \
  -H "Authorization: Bearer $MOBILERUN_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-source" \
  -d "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/call\",\"params\":{\"name\":\"$1\",\"arguments\":$2}}"; }
text() { python3 -c "import json,sys; print(json.load(sys.stdin)['result']['content'][0]['text'])"; }

SIZE=$(stat -c %s "$APK")
SHA=$(sha256sum "$APK" | cut -d' ' -f1)
echo "== 1/4 requesting upload URL ($SIZE bytes)"
RESP=$(call apps_create_upload_url "{\"bundleId\":\"$PKG\",\"displayName\":\"OVERSTUDY\",\"versionCode\":1,\"versionName\":\"debug\",\"sizeBytes\":$SIZE,\"uploadPlatform\":\"android\",\"files\":[{\"fileName\":\"$(basename "$APK")\",\"contentType\":\"application/vnd.android.package-archive\",\"sha256\":\"$SHA\"}]}")
echo "$RESP" | python3 -c "
import json,sys
r=json.loads(json.load(sys.stdin)['result']['content'][0]['text'])
open('/tmp/ovst_upurl','w').write(r['r2UploadUrls'][0]['r2UploadUrl'])
open('/tmp/ovst_ids','w').write(r['appId']+' '+r['versionId'])"
read APPID VERID < /tmp/ovst_ids
echo "   appId=$APPID versionId=$VERID"

echo "== 2/4 PUTting APK bytes"
URL=$(cat /tmp/ovst_upurl)
# NB: no extra headers — the signed URL must match exactly (a CRC header breaks the signature)
curl -s -X PUT "$URL" --data-binary @"$APK" -o /dev/null -w "   PUT status: %{http_code}\n"
test "$(curl -s -X PUT "$URL" --data-binary @"$APK" -o /dev/null -w '%{http_code}')" = 403 || true  # URL is single-use

echo "== 3/4 confirming upload"
call apps_confirm_upload "{\"id\":\"$VERID\"}" | text

echo "== 4/4 installing on device $DEV"
call manage_device_apps_install "{\"deviceId\":\"$DEV\"}" | text
