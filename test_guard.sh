#!/bin/bash
cd "$(dirname "$0")"
rm -rf test-data test-config.json sync-state.json backups
BCAL_PORT=8791 BCAL_DATA="$PWD/test-data/calendars.json" \
  python3 ../calendar-share-20261220/calendar-share/bcalendar-selfhost/server.py &
SRV=$!; trap 'kill $SRV; rm -rf test-data test-config.json sync-state.json .sync.lock backups' EXIT
sleep 1
export ACTIVITY_CONFIG="$PWD/test-config.json"
python3 activity_calendar.py setup --api-base http://127.0.0.1:8791/api/calendars >/dev/null
echo "-- 未来日付は拒否されるはず"
python3 activity_calendar.py log MacMuse "未来の予定" --start 2999-01-01T10:00:00+09:00 --end 2999-01-01T11:00:00+09:00 || true
echo "-- 鍵っぽい文字列は拒否されるはず"
python3 activity_calendar.py log MacMuse "鍵 ghp_xxxx を保存" || true
python3 activity_calendar.py log MacMuse "通常記録" --start 2026-12-20T11:00:00+09:00 --end 2026-12-20T11:05:00+09:00
echo "-- バックアップ"
python3 activity_calendar.py backup
ls backups/
