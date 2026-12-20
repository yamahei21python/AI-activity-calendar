#!/bin/bash
set -e
cd "$(dirname "$0")"
rm -rf test-data test-config.json
BCAL_PORT=8791 BCAL_DATA="$PWD/test-data/calendars.json" \
  python3 ../calendar-share-20261220/calendar-share/bcalendar-selfhost/server.py &
SRV=$!
trap 'kill $SRV' EXIT
sleep 1
export ACTIVITY_CONFIG="$PWD/test-config.json"
python3 activity_calendar.py setup --api-base http://127.0.0.1:8791/api/calendars
python3 activity_calendar.py log MacMuse "共有カレンダー受領・検証" --desc "zip展開、構文確認" \
  --start 2026-12-20T10:54:00+09:00 --end 2026-12-20T11:00:00+09:00
python3 activity_calendar.py log OPPOMuse "BCalendar調査・自前ホスト試作" \
  --start 2026-12-20T09:00:00+09:00 --end 2026-12-20T10:53:00+09:00 --no-sync
echo "-- sync前（統合はMac分のみ）"; python3 activity_calendar.py list
python3 activity_calendar.py sync
echo "-- 再sync（upsert 0のはず）"; python3 activity_calendar.py sync
echo "-- 統合"; python3 activity_calendar.py list
