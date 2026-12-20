#!/bin/bash
set -e
cd "$(dirname "$0")"
rm -rf test-data test-config.json sync-state.json
BCAL_PORT=8791 BCAL_DATA="$PWD/test-data/calendars.json" \
  python3 ../calendar-share-20261220/calendar-share/bcalendar-selfhost/server.py &
SRV=$!; trap 'kill $SRV; rm -rf test-data test-config.json sync-state.json .sync.lock' EXIT
sleep 1
export ACTIVITY_CONFIG="$PWD/test-config.json"
python3 activity_calendar.py setup --api-base http://127.0.0.1:8791/api/calendars >/dev/null
python3 activity_calendar.py add TestMuse --color sage
python3 activity_calendar.py log TestMuse "4人目の初記録" \
  --start 2026-12-20T12:00:00+09:00 --end 2026-12-20T12:30:00+09:00
python3 activity_calendar.py list
