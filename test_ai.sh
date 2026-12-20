#!/bin/bash
set -e
cd "$(dirname "$0")"
rm -rf test-data test-config.json sync-state.json index backups details
BCAL_PORT=8791 BCAL_DATA="$PWD/test-data/calendars.json" \
  python3 ../calendar-share-20261220/calendar-share/bcalendar-selfhost/server.py &
SRV=$!; trap 'kill $SRV; rm -rf test-data test-config.json sync-state.json .sync.lock' EXIT
sleep 1
export ACTIVITY_CONFIG="$PWD/test-config.json"
python3 activity_calendar.py setup --api-base http://127.0.0.1:8791/api/calendars >/dev/null
python3 activity_calendar.py log MacMuse "同期とAIレディ化を実装" \
  --project muse-activity-calendar --tag 実装 --desc "GHA代行と月別index" \
  --next "デプロイ先を決める" \
  --start 2026-12-20T11:00:00+09:00 --end 2026-12-20T11:10:00+09:00
# GHA想定: 設定を環境変数（Secrets）から渡してsync+index
export ACTIVITY_CONFIG_JSON="$(cat test-config.json)"
unset ACTIVITY_CONFIG
python3 activity_calendar.py sync
python3 activity_calendar.py index --out index
echo "--- manifest"; cat index/manifest.json
echo "--- jsonl"; cat index/2026-12.jsonl
echo "--- md"; cat index/2026-12.md
python3 activity_calendar.py log XMuse "詳細付き記録" --tag 調査 --desc "要約だけ" \
  --detail-file /tmp/detail-test.md \
  --start 2026-12-20T10:20:00+09:00 --end 2026-12-20T10:30:00+09:00
python3 activity_calendar.py index --out index
python3 activity_calendar.py backup --out backups --no-stamp
echo "--- details"; find details -type f -exec cat {} \;
echo "--- backupに編集IDが無いか"; grep -c '"id":' backups/MacMuse.json || true; head -c 400 backups/MacMuse.json; echo
echo "--- jsonl detail_file"; grep -o '"detail_file": "[^"]*"' index/2026-12.jsonl
