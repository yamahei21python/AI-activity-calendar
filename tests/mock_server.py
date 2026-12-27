#!/usr/bin/env python3
"""BCalendar互換の自前ホスト版カレンダーサーバー。

- Python標準ライブラリのみ。データはJSONファイル1つに保存
- BCalendarのAPI形式（/api/calendars/...）に互換なので、
  bcalendar_export.py / bcalendar_import.py がそのまま使える
  （BCALENDAR_API_BASE=http://localhost:8790/api/calendars）
- 本家との違い（改良点）:
  * 閲覧専用IDでの複製は禁止（本家は可能）
  * カレンダー削除、閲覧リンク再発行、CSVエクスポートをAPIに追加
"""
import csv
import io
import json
import os
import re
import secrets
import string
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote

ROOT = Path(__file__).parent
DATA_FILE = Path(os.environ.get("BCAL_DATA", ROOT / "data" / "calendars.json"))
PORT = int(os.environ.get("BCAL_PORT", "8790"))
LOCK = threading.Lock()
ID_ALPHABET = string.ascii_letters + string.digits

EVENT_FIELDS = ["id", "memberId", "eventTitle", "description", "startDate",
                "endDate", "isAllDay", "eventTypeId", "originalStartTime"]
RECURRING_FIELDS = ["id", "memberId", "eventTitle", "description", "isAllDay",
                    "eventTypeId", "dtstart", "duration", "rrule", "exdates"]
DEFAULT_SETTINGS = {"time": {"timezone": "Asia/Tokyo", "timezoneMode": "user",
                             "dateFormat": "YYYY-MM-DD", "timeFormat": "24h",
                             "firstDayOfWeek": 0, "language": "ja",
                             "browserLocale": "ja-JP"}}


def new_id(length=20):
    return "".join(secrets.choice(ID_ALPHABET) for _ in range(length))


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def load_store():
    if DATA_FILE.exists():
        return json.loads(DATA_FILE.read_text(encoding="utf-8"))
    return {"calendars": {}}


def save_store(store):
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = DATA_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(store, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(DATA_FILE)


def pick(obj, fields):
    return {k: obj[k] for k in fields if obj.get(k) is not None}


def clean_event(ev):
    ev = pick(ev or {}, EVENT_FIELDS)
    ev.setdefault("id", str(int(datetime.now().timestamp() * 1000)))
    ev.setdefault("description", "")
    ev.setdefault("isAllDay", False)
    ev.setdefault("eventTypeId", "default")
    return ev


def clean_recurring(ev):
    ev = pick(ev or {}, RECURRING_FIELDS)
    ev.setdefault("id", "recurring-" + str(int(datetime.now().timestamp() * 1000)))
    ev.setdefault("description", "")
    ev.setdefault("isAllDay", False)
    ev.setdefault("eventTypeId", "default")
    ev.setdefault("exdates", [])
    return ev


def make_calendar(body):
    body = body or {}
    return {
        "id": new_id(20),
        "viewOnlyId": new_id(21),
        "name": body.get("name") or "My Calendar",
        "createdAt": now_iso(),
        "updatedAt": now_iso(),
        "readAt": now_iso(),
        "settings": body.get("settings") or DEFAULT_SETTINGS,
        "teamMembers": [pick(m, ["id", "name", "email"])
                        for m in body.get("teamMembers") or []],
        "events": [clean_event(e) for e in body.get("events") or []],
        "recurringEvents": [clean_recurring(e)
                            for e in body.get("recurringEvents") or []],
    }


def find_calendar(store, any_id):
    """(calendar, accessLevel) を返す。見つからなければ (None, None)。"""
    for cal in store["calendars"].values():
        if cal["id"] == any_id:
            return cal, "edit"
        if cal["viewOnlyId"] == any_id:
            return cal, "view"
    return None, None


def public_calendar(cal, access):
    out = {k: cal[k] for k in
           ["viewOnlyId", "name", "createdAt", "updatedAt", "readAt",
            "teamMembers", "settings"]}
    if access == "edit":
        out["id"] = cal["id"]
    return out


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    # ---------- helpers ----------
    def send_json(self, status, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_error_json(self, status, detail):
        self.send_json(status, {"detail": detail, "status": status,
                                "title": {400: "Bad Request", 403: "Forbidden",
                                          404: "Not Found", 413: "Payload Too Large"}.get(status, "Error"),
                                "instance": urlparse(self.path).path})

    def read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > 512 * 1024:
            return "TOO_LARGE"
        if not length:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            return None

    def require_edit(self, access):
        if access != "edit":
            self.send_error_json(403, "This calendar id only grants view access")
            return False
        return True

    # ---------- routing ----------
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        if path == "/" or re.fullmatch(r"/[A-Za-z0-9_-]{8,64}", path):
            return self.serve_static("index.html", "text/html; charset=utf-8")
        if path in ("/app.js", "/style.css"):
            ctype = "text/javascript; charset=utf-8" if path.endswith(".js") \
                else "text/css; charset=utf-8"
            return self.serve_static(path[1:], ctype)
        m = re.fullmatch(r"/api/calendars/([^/]+)(/events|/export\.csv)?", path)
        if m:
            return self.api_get_calendar(unquote(m.group(1)), m.group(2),
                                         parse_qs(parsed.query))
        self.send_error_json(404, "Not found")

    def do_POST(self):
        path = urlparse(self.path).path.rstrip("/") or "/"
        body = self.read_body()
        if body == "TOO_LARGE":
            return self.send_error_json(413, "Body too large")
        if body is None:
            return self.send_error_json(400, "Invalid request content.")
        if path == "/api/calendars":
            with LOCK:
                store = load_store()
                cal = make_calendar(body)
                store["calendars"][cal["id"]] = cal
                save_store(store)
            return self.send_json(201, {"id": cal["id"],
                                        "viewOnlyId": cal["viewOnlyId"],
                                        "name": cal["name"]})
        m = re.fullmatch(
            r"/api/calendars/([^/]+)/(copy|events|recurring-events|team-members|changes|revoke-view)",
            path)
        if not m:
            return self.send_error_json(404, "Not found")
        cal_id, action = unquote(m.group(1)), m.group(2)
        with LOCK:
            store = load_store()
            cal, access = find_calendar(store, cal_id)
            if not cal:
                return self.send_error_json(404, "Calendar not found")
            if not self.require_edit(access):
                return
            if action == "copy":
                clone = make_calendar({
                    "name": body.get("name") or cal["name"] + " (Copy)",
                    "settings": cal["settings"],
                    "teamMembers": cal["teamMembers"],
                    "events": cal["events"],
                    "recurringEvents": cal["recurringEvents"]})
                store["calendars"][clone["id"]] = clone
                save_store(store)
                return self.send_json(201, {"id": clone["id"],
                                            "viewOnlyId": clone["viewOnlyId"],
                                            "name": clone["name"]})
            if action == "revoke-view":
                cal["viewOnlyId"] = new_id(21)
                cal["updatedAt"] = now_iso()
                save_store(store)
                return self.send_json(200, {"viewOnlyId": cal["viewOnlyId"]})
            if action == "events":
                ev = clean_event(body)
                cal["events"] = [e for e in cal["events"] if e["id"] != ev["id"]]
                cal["events"].append(ev)
                result = ev
            elif action == "recurring-events":
                ev = clean_recurring(body)
                cal["recurringEvents"] = [e for e in cal["recurringEvents"]
                                           if e["id"] != ev["id"]]
                cal["recurringEvents"].append(ev)
                result = ev
            elif action == "team-members":
                member = pick(body, ["id", "name", "email"])
                member.setdefault("id", str(int(datetime.now().timestamp() * 1000)))
                member.setdefault("email", "")
                cal["teamMembers"] = [m for m in cal["teamMembers"]
                                      if m["id"] != member["id"]]
                cal["teamMembers"].append(member)
                result = member
            elif action == "changes":
                for ev in body.get("upsertEvents") or []:
                    ev = clean_event(ev)
                    cal["events"] = [e for e in cal["events"] if e["id"] != ev["id"]]
                    cal["events"].append(ev)
                delete_ids = set(body.get("deleteEventIds") or [])
                cal["events"] = [e for e in cal["events"] if e["id"] not in delete_ids]
                for ev in body.get("upsertRecurringEvents") or []:
                    ev = clean_recurring(ev)
                    cal["recurringEvents"] = [e for e in cal["recurringEvents"]
                                               if e["id"] != ev["id"]]
                    cal["recurringEvents"].append(ev)
                delete_r = set(body.get("deleteRecurringEventIds") or [])
                cal["recurringEvents"] = [e for e in cal["recurringEvents"]
                                           if e["id"] not in delete_r]
                result = None
            cal["updatedAt"] = now_iso()
            save_store(store)
        if result is None:
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            self.send_json(201, result)

    def do_PATCH(self):
        m = re.fullmatch(r"/api/calendars/([^/]+)", urlparse(self.path).path.rstrip("/"))
        if not m:
            return self.send_error_json(404, "Not found")
        body = self.read_body() or {}
        with LOCK:
            store = load_store()
            cal, access = find_calendar(store, unquote(m.group(1)))
            if not cal:
                return self.send_error_json(404, "Calendar not found")
            if not self.require_edit(access):
                return
            if body.get("name"):
                cal["name"] = body["name"]
            cal["updatedAt"] = now_iso()
            save_store(store)
        self.send_json(200, {"name": cal["name"]})

    def do_PUT(self):
        path = urlparse(self.path).path.rstrip("/")
        body = self.read_body()
        if body == "TOO_LARGE":
            return self.send_error_json(413, "Body too large")
        if body is None:
            return self.send_error_json(400, "Invalid request content.")
        m = re.fullmatch(r"/api/calendars/([^/]+)/settings", path)
        m2 = re.fullmatch(r"/api/calendars/([^/]+)/events/([^/]+)", path)
        with LOCK:
            store = load_store()
            target = m or m2
            if not target:
                return self.send_error_json(404, "Not found")
            cal, access = find_calendar(store, unquote(target.group(1)))
            if not cal:
                return self.send_error_json(404, "Calendar not found")
            if not self.require_edit(access):
                return
            if m:
                cal["settings"] = body
                result = cal["settings"]
            else:
                ev = clean_event({**body, "id": unquote(m2.group(2))})
                cal["events"] = [e for e in cal["events"] if e["id"] != ev["id"]]
                cal["events"].append(ev)
                result = ev
            cal["updatedAt"] = now_iso()
            save_store(store)
        self.send_json(200, result)

    def do_DELETE(self):
        path = urlparse(self.path).path.rstrip("/")
        m = re.fullmatch(r"/api/calendars/([^/]+)/events/([^/]+)", path)
        m2 = re.fullmatch(r"/api/calendars/([^/]+)", path)
        with LOCK:
            store = load_store()
            target = m or m2
            if not target:
                return self.send_error_json(404, "Not found")
            cal, access = find_calendar(store, unquote(target.group(1)))
            if not cal:
                return self.send_error_json(404, "Calendar not found")
            if not self.require_edit(access):
                return
            if m:
                event_id = unquote(m.group(2))
                cal["events"] = [e for e in cal["events"] if e["id"] != event_id]
                cal["recurringEvents"] = [e for e in cal["recurringEvents"]
                                           if e["id"] != event_id]
                cal["updatedAt"] = now_iso()
            else:
                del store["calendars"][cal["id"]]
            save_store(store)
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()

    # ---------- pieces ----------
    def serve_static(self, name, ctype):
        file = ROOT / "static" / name
        if not file.exists():
            return self.send_error_json(404, "Not found")
        body = file.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def api_get_calendar(self, cal_id, suffix, query):
        with LOCK:
            store = load_store()
            cal, access = find_calendar(store, cal_id)
            if not cal:
                return self.send_error_json(404, "Calendar not found")
            cal["readAt"] = now_iso()
            save_store(store)
            if suffix == "/events":
                events = cal["events"]
                start = (query.get("start") or [None])[0]
                end = (query.get("end") or [None])[0]
                if start and end:
                    events = [e for e in events
                              if e.get("endDate", "") >= start
                              and e.get("startDate", "") <= end]
                return self.send_json(200, {"events": events,
                                            "recurringEvents": cal["recurringEvents"]})
            if suffix == "/export.csv":
                return self.send_csv(cal)
            resp = {"calendar": public_calendar(cal, access),
                    "accessLevel": access}
            if access == "edit":
                resp["calendarId"] = cal["id"]
            return self.send_json(200, resp)

    def send_csv(self, cal):
        members = {m["id"]: m.get("name", "") for m in cal["teamMembers"]}
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["title", "start", "end", "all_day", "member",
                         "color", "description", "event_id"])
        for e in sorted(cal["events"], key=lambda x: x.get("startDate", "")):
            writer.writerow([e.get("eventTitle", ""), e.get("startDate", ""),
                             e.get("endDate", ""), e.get("isAllDay", False),
                             members.get(e.get("memberId"), ""),
                             e.get("eventTypeId", ""), e.get("description", ""),
                             e.get("id", "")])
        body = buf.getvalue().encode("utf-8-sig")
        self.send_response(200)
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Disposition",
                         'attachment; filename="calendar.csv"')
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"bcalendar-selfhost on http://127.0.0.1:{PORT}  data={DATA_FILE}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
