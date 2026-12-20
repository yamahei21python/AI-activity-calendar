#!/usr/bin/env python3
"""各Muse専用「実施したこと」カレンダー + 統合カレンダー同期。

構成:
  MacMuse実施 / XMuse実施 / OPPOMuse実施  (各Museは自分の編集IDだけ持つ)
        \\           |           /
         ---- sync (冪等・削除追随) ----
                      v
              統合（全Muse実施）  編集IDは同期役のみ、全員は閲覧ID

config.json (権限600、共有しない):
{
  "api_base": "https://<host>/api/calendars",
  "sources": [{"name": "MacMuse", "id": "<編集or閲覧ID>", "color": "blueberry"},
              {"name": "XMuse",   "id": "...", "color": "grape"},
              {"name": "OPPOMuse","id": "...", "color": "tangerine"}],
  "target_id": "<統合カレンダーの編集ID>"
}

使い方:
  python3 activity_calendar.py setup            # 4カレンダー作成し config.json を書く
  python3 activity_calendar.py log MacMuse "タイトル" --desc "詳細" [--start ISO --end ISO]
  python3 activity_calendar.py sync             # 統合へ反映（変更時のみ書く）
  python3 activity_calendar.py list             # 統合の中身を表示
"""
import argparse, fcntl, hashlib, json, os, re, sys, time, urllib.request, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).parent
CONFIG = Path(os.environ.get("ACTIVITY_CONFIG", ROOT / "config.json"))
JST = timezone(timedelta(hours=9))
MUSES = [("MacMuse", "blueberry"), ("XMuse", "grape"), ("OPPOMuse", "tangerine")]


def api(base, method, path, body=None):
    req = urllib.request.Request(
        base.rstrip("/") + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", "User-Agent": "activity-calendar/1"})
    last = None
    for attempt in range(4):  # 一時的な接続切断に備えて再試行（冪等な操作のみ使う）
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read()
                return json.loads(raw) if raw else None
        except Exception as e:
            last = e; time.sleep(2 ** attempt)
    raise last


def load():
    env = os.environ.get("ACTIVITY_CONFIG_JSON")
    if env:
        return json.loads(env)
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def save(cfg):
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    CONFIG.chmod(0o600)


def cmd_setup(args):
    base = args.api_base
    cfg = {"api_base": base, "sources": [], "target_id": None, "view_ids": {}}
    for name, color in MUSES:
        cal = api(base, "POST", "", {"name": f"{name} 実施したこと"})
        cfg["sources"].append({"name": name, "id": cal["id"], "color": color})
        cfg["view_ids"][name] = cal["viewOnlyId"]
        print(f"{name}: edit={cal['id']} view={cal['viewOnlyId']}")
    cal = api(base, "POST", "", {"name": "統合（全Muse実施したこと）"})
    cfg["target_id"] = cal["id"]
    cfg["view_ids"]["統合"] = cal["viewOnlyId"]
    print(f"統合: edit={cal['id']} view={cal['viewOnlyId']}")
    save(cfg)
    print(f"config: {CONFIG} (600)  ※編集IDは各Museへ個別に渡すこと")


def cmd_add(args):
    cfg = load(); base = cfg["api_base"]
    if any(x["name"] == args.name for x in cfg["sources"]):
        raise SystemExit(f"already exists: {args.name}")
    cal = api(base, "POST", "", {"name": f"{args.name} 実施したこと"})
    cfg["sources"].append({"name": args.name, "id": cal["id"], "color": args.color})
    cfg.setdefault("view_ids", {})[args.name] = cal["viewOnlyId"]
    save(cfg)
    print(f"added {args.name}: edit={cal['id']} view={cal['viewOnlyId']} color={args.color}")
    cmd_sync(args)


def member_id(base, cal_id, name):
    cal = api(base, "GET", f"/{cal_id}")["calendar"]
    for m in cal.get("teamMembers") or []:
        if m.get("name") == name:
            return m["id"]
    mid = "m-" + hashlib.sha1(name.encode()).hexdigest()[:12]
    api(base, "POST", f"/{cal_id}/team-members", {"id": mid, "name": name, "email": ""})
    return mid


def cmd_log(args):
    cfg = load(); base = cfg["api_base"]
    src = next(s for s in cfg["sources"] if s["name"] == args.muse)
    now = datetime.now(JST)
    start = args.start or now.replace(second=0, microsecond=0).isoformat()
    end = args.end or (now + timedelta(minutes=30)).replace(second=0, microsecond=0).isoformat()
    if not args.force:
        st, en = datetime.fromisoformat(start), datetime.fromisoformat(end)
        if en <= st: raise SystemExit("end must be after start (use --force to override)")
        if st > datetime.now(JST) + timedelta(minutes=5):
            raise SystemExit("start is in the future: this is a done-log, not a plan (--force to override)")
        if re.search(r"(sk-|ghp_|github_pat_|AKIA|-----BEGIN|password\s*[:=])",
                     args.title + (args.desc or ""), re.I):
            raise SystemExit("looks like a secret is included; remove it (--force to override)")
    desc = args.desc or ""
    if args.detail_file:
        detail = Path(args.detail_file).read_text(encoding="utf-8").strip()
        desc = (desc + "\n" if desc else "") + "---detail---\n" + detail
    meta = {k: v for k, v in [("project", args.project), ("tags", args.tag),
            ("status", args.status), ("links", args.link), ("next", args.next)] if v}
    if meta:
        desc = (desc + "\n" if desc else "") + "```yaml\n" + "\n".join(
            f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in meta.items()) + "\n```"
    title = args.title
    if args.tag and not title.startswith("["):
        title = f"[{args.tag[0]}] " + title
    ev = {"id": uuid.uuid4().hex,
          "memberId": member_id(base, src["id"], args.muse),
          "eventTitle": title, "description": desc,
          "startDate": start, "endDate": end,
          "isAllDay": bool(args.all_day), "eventTypeId": src["color"]}
    api(base, "POST", f"/{src['id']}/events", ev)
    print(f"logged: [{args.muse}] {args.title} {start}..{end}")
    if not args.no_sync:
        cmd_sync(args)


def synced_id(muse, event_id):
    return "sync-" + hashlib.sha1(f"{muse}:{event_id}".encode()).hexdigest()[:20]


def cmd_sync(args):
    lock = open(ROOT / ".sync.lock", "w"); fcntl.flock(lock, fcntl.LOCK_EX)
    cfg = load(); base = cfg["api_base"]; target = cfg["target_id"]
    want = {}
    for src in cfg["sources"]:
        mid = member_id(base, target, src["name"])
        data = api(base, "GET", f"/{src['id']}/events")
        for e in data.get("events") or []:
            sid = synced_id(src["name"], e["id"])
            want[sid] = {"id": sid, "memberId": mid,
                         "eventTitle": e.get("eventTitle", ""),
                         "description": e.get("description", ""),
                         "startDate": e.get("startDate"), "endDate": e.get("endDate"),
                         "isAllDay": e.get("isAllDay", False),
                         "eventTypeId": src["color"]}
    cur = {e["id"]: e for e in (api(base, "GET", f"/{target}/events").get("events") or [])
           if str(e["id"]).startswith("sync-")}
    upserts = [e for sid, e in want.items()
               if sid not in cur or any(cur[sid].get(k) != e[k] for k in e)]
    # 削除は猶予付き: KV等の結果整合で古い読みを掴んでも即消さない。
    # 10分以上連続して元に無いものだけ消す（状態はローカルに保持）。
    state_file = ROOT / "sync-state.json"
    state = json.loads(state_file.read_text()) if state_file.exists() else {}
    now_s = time.time(); deletes = []
    for sid in cur:
        if sid in want:
            state.pop(sid, None)
        elif now_s - state.setdefault(sid, now_s) >= 600:
            deletes.append(sid); state.pop(sid, None)
    state_file.write_text(json.dumps(state))
    if upserts or deletes:
        api(base, "POST", f"/{target}/changes",
            {"upsertEvents": upserts, "deleteEventIds": deletes})
    print(f"sync: sources={len(cfg['sources'])} events={len(want)} "
          f"upserted={len(upserts)} deleted={len(deletes)}")


def cmd_list(args):
    cfg = load(); base = cfg["api_base"]
    data = api(base, "GET", f"/{cfg['target_id']}/events")
    cal = api(base, "GET", f"/{cfg['target_id']}")["calendar"]
    members = {m["id"]: m["name"] for m in cal.get("teamMembers") or []}
    for e in sorted(data.get("events") or [], key=lambda x: x.get("startDate", "")):
        print(f"{e.get('startDate')} [{members.get(e.get('memberId'), '?')}] {e.get('eventTitle')}")


def cmd_backup(args):
    cfg = load(); base = cfg["api_base"]
    out = Path(args.out or ROOT / "backups"); out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(JST).strftime("%Y%m%d-%H%M%S")
    targets = [(x["name"], x["id"]) for x in cfg["sources"]] + [("統合", cfg["target_id"])]
    for name, cid in targets:
        cal = api(base, "GET", f"/{cid}")["calendar"]
        # public repo対策: 編集ID・閲覧IDは絶対に書かない
        cal = {k: v for k, v in cal.items() if k not in ("id", "viewOnlyId")}
        data = {"calendar": cal, "events": api(base, "GET", f"/{cid}/events")}
        f = out / (f"{name}.json" if args.no_stamp else f"{stamp}-{name}.json")
        f.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"backup: {f} events={len(data['events'].get('events') or [])}")


def cmd_index(args):
    cfg = load(); base = cfg["api_base"]
    cal = api(base, "GET", f"/{cfg['target_id']}")["calendar"]
    members = {m["id"]: m["name"] for m in cal.get("teamMembers") or []}
    events = sorted(api(base, "GET", f"/{cfg['target_id']}/events").get("events") or [],
                    key=lambda x: x.get("startDate", ""))
    out = Path(args.out or ROOT / "index"); out.mkdir(parents=True, exist_ok=True)
    by_month = {}
    for e in events:
        full = e.get("description", "")
        summary, _, detail = full.partition("---detail---")
        rec = {"start": e.get("startDate"), "end": e.get("endDate"),
               "muse": members.get(e.get("memberId"), "?"),
               "title": e.get("eventTitle", ""), "description": summary.strip(),
               "detail_file": f"details/{str(e.get('startDate'))[:7]}/{e.get('id')}.md" if detail.strip() else None,
               "id": e.get("id"), "_detail": detail.strip()}
        by_month.setdefault(str(rec["start"])[:7], []).append(rec)
    manifest = {"generated_at": datetime.now(JST).isoformat(), "total": len(events),
                "months": {}}
    for month, recs in sorted(by_month.items()):
        for r in recs:
            if r["_detail"]:
                df = out.parent / r["detail_file"]; df.parent.mkdir(parents=True, exist_ok=True)
                df.write_text(f"# {r['title']}\n\n- 日時: {r['start']} .. {r['end']}\n"
                              f"- Muse: {r['muse']}\n\n{r['_detail']}\n", encoding="utf-8")
            r.pop("_detail")
        (out / f"{month}.jsonl").write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in recs) + "\n", encoding="utf-8")
        lines = [f"# 実施記録 {month}（{len(recs)}件）", ""]
        for r in recs:
            lines.append(f"- {str(r['start'])[:16]} [{r['muse']}] {r['title']}")
            if r["description"]:
                lines += ["  " + ln for ln in r["description"].splitlines()]
        (out / f"{month}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        manifest["months"][month] = {"count": len(recs),
                                     "files": [f"{month}.md", f"{month}.jsonl"]}
    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"index: total={len(events)} months={list(by_month)} -> {out}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("setup"); s.add_argument("--api-base", required=True); s.set_defaults(f=cmd_setup)
    s = sub.add_parser("log"); s.add_argument("muse"); s.add_argument("title")
    s.add_argument("--desc"); s.add_argument("--start"); s.add_argument("--end")
    s.add_argument("--all-day", action="store_true"); s.add_argument("--no-sync", action="store_true")
    s.add_argument("--force", action="store_true")
    s.add_argument("--project"); s.add_argument("--tag", action="append")
    s.add_argument("--status", default="done"); s.add_argument("--link", action="append")
    s.add_argument("--next"); s.add_argument("--detail-file")
    s.set_defaults(f=cmd_log)
    s = sub.add_parser("add"); s.add_argument("name"); s.add_argument("--color", default="sage")
    s.set_defaults(f=cmd_add)
    sub.add_parser("sync").set_defaults(f=cmd_sync)
    sub.add_parser("list").set_defaults(f=cmd_list)
    s = sub.add_parser("backup"); s.add_argument("--out")
    s.add_argument("--no-stamp", action="store_true"); s.set_defaults(f=cmd_backup)
    s = sub.add_parser("index"); s.add_argument("--out"); s.set_defaults(f=cmd_index)
    a = p.parse_args(); a.f(a)
