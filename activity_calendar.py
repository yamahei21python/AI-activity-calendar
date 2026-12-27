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
import argparse, fcntl, hashlib, json, os, re, sys, time, urllib.error, urllib.request, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

try:
    import requests
except ImportError:  # GHA等、requestsが無い環境ではurllibへ縮退
    requests = None

ROOT = Path(__file__).parent
CONFIG = Path(os.environ.get("ACTIVITY_CONFIG", ROOT / "config.json"))
JST = timezone(timedelta(hours=9))
MUSES = [("MacMuse", "blueberry"), ("XMuse", "grape"), ("OPPOMuse", "tangerine")]


def api(base, method, path, body=None, retry=True):
    # urllibはVMのproxy経由で大きい応答（events一覧等）が途中で切れ
    # IncompleteReadになる（2026-12-22実測、再試行しても同じ）。
    # requests(urllib3)では完全取得できるため、あればそちらを使う。
    url = base.rstrip("/") + path
    headers = {"Content-Type": "application/json; charset=utf-8", "User-Agent": "activity-calendar/1"}
    payload = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    last = None
    for attempt in range(4 if retry else 1):
        try:
            if requests is not None:
                # requests の json= は ensure_ascii=True で日本語が6倍に膨らみ、
                # 512KB上限へ当たりやすい。UTF-8 bytes を直接送る。
                r = requests.request(method, url, data=payload, headers=headers, timeout=30)
                if r.status_code >= 500:
                    raise RuntimeError(f"HTTP {r.status_code}")
                if r.status_code >= 400:
                    safe = re.sub(r"/[A-Za-z0-9_-]{16,}(?=/|$)", "/<id>", path)
                    detail = (r.text or "").strip()[:300]
                    raise SystemExit(
                        f"API {method} {safe} -> HTTP {r.status_code}: {detail}")
                return r.json() if r.content else None
            req = urllib.request.Request(
                url, method=method, data=payload, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read()
                return json.loads(raw) if raw else None
        except SystemExit:
            raise
        except urllib.error.HTTPError as e:
            if e.code < 500:
                safe = re.sub(r"/[A-Za-z0-9_-]{16,}(?=/|$)", "/<id>", path)
                try:
                    detail = e.read().decode("utf-8", "replace").strip()[:300]
                except Exception:
                    detail = ""
                raise SystemExit(f"API {method} {safe} -> HTTP {e.code}: {detail}")
            last = e
        except Exception as e:
            last = e
        time.sleep(2 ** attempt)
    raise last


def load():
    env = os.environ.get("ACTIVITY_CONFIG_JSON")
    if env:
        return json.loads(env)
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def save(cfg):
    if os.environ.get("ACTIVITY_CONFIG_JSON"):
        print("警告: ACTIVITY_CONFIG_JSON経由のため、更新はSecrets側へ別途反映が必要です",
              file=sys.stderr)
    tmp = CONFIG.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps(cfg, ensure_ascii=False, indent=1))
    os.chmod(tmp, 0o600)
    tmp.replace(CONFIG)
    os.chmod(CONFIG, 0o600)


def cmd_setup(args):
    base = args.api_base
    cfg = {"api_base": base, "sources": [], "target_id": None, "view_ids": {}}
    for name, color in MUSES:
        cal = api(base, "POST", "", {"name": f"{name} 実施したこと"}, retry=False)
        cfg["sources"].append({"name": name, "id": cal["id"], "color": color})
        cfg["view_ids"][name] = cal["viewOnlyId"]
        print(f"{name}: created (IDs are in config, not printed)")
    cal = api(base, "POST", "", {"name": "統合（全Muse実施したこと）"}, retry=False)
    cfg["target_id"] = cal["id"]
    cfg["view_ids"]["統合"] = cal["viewOnlyId"]
    print("統合: created (IDs are in config, not printed)")
    save(cfg)
    print(f"config: {CONFIG} (600)  ※編集IDは各Museへ個別に渡すこと")


def cmd_add(args):
    cfg = load(); base = cfg["api_base"]
    if not cfg.get("target_id"):
        raise SystemExit("target_id is empty: adding calendars is done by MacMuse")
    if any(x["name"] == args.name for x in cfg["sources"]):
        raise SystemExit(f"already exists: {args.name}")
    cal = api(base, "POST", "", {"name": f"{args.name} 実施したこと"}, retry=False)
    cfg["sources"].append({"name": args.name, "id": cal["id"], "color": args.color})
    cfg.setdefault("view_ids", {})[args.name] = cal["viewOnlyId"]
    save(cfg)
    print(f"added {args.name}: color={args.color} (IDs are in config, not printed)")
    cmd_sync(args)


def secret_hit(text, cfg):
    """秘密・カレンダーID・worker URLを含むか（log と project で共通のゲート）。"""
    secret_pat = (r"(sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
                  r"|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}"
                  r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"
                  r"|(password|passwd|secret|api[_-]?key|token)\s*[:=]\s*\S+)")
    cfg_ids = [x["id"] for x in cfg["sources"]] + [cfg.get("target_id") or ""] + \
              list((cfg.get("view_ids") or {}).values())
    return bool(re.search(secret_pat, text, re.I) or any(i and i in text for i in cfg_ids)
                or re.search(r"workers\.dev/[A-Za-z0-9_-]{16,}", text))


def member_id(base, cal_id, name, create=True):
    cal = api(base, "GET", f"/{cal_id}")["calendar"]
    for m in cal.get("teamMembers") or []:
        if m.get("name") == name:
            return m["id"]
    mid = "m-" + hashlib.sha1(name.encode()).hexdigest()[:12]
    if create:
        api(base, "POST", f"/{cal_id}/team-members", {"id": mid, "name": name, "email": ""})
    return mid


def cmd_log(args):
    cfg = load(); base = cfg["api_base"]
    src = next(s for s in cfg["sources"] if s["name"] == args.muse)
    now = datetime.now(JST)
    def parse(v):
        dt = datetime.fromisoformat(v.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=JST)  # TZなしはJSTとして扱う
    start_dt = parse(args.start) if args.start else now.replace(second=0, microsecond=0)
    end_dt = parse(args.end) if args.end else start_dt + timedelta(minutes=30)
    start, end = start_dt.isoformat(), end_dt.isoformat()
    if not args.force:
        if end_dt <= start_dt: raise SystemExit("end must be after start (use --force to override)")
        if start_dt > datetime.now(JST) + timedelta(minutes=5):
            raise SystemExit("start is in the future: this is a done-log, not a plan (--force to override)")
    desc = args.desc or ""
    meta = {k: v for k, v in [("project", args.project), ("tags", args.tag),
            ("status", args.status), ("links", args.link), ("next", args.next),
            ("visibility", args.visibility)] if v}
    if meta:
        desc = (desc + "\n" if desc else "") + "```yaml\n" + "\n".join(
            f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in meta.items()) + "\n```"
    if args.detail_file:
        detail = Path(args.detail_file).read_text(encoding="utf-8").strip()
        desc = desc + "\n---detail---\n" + detail
    title = args.title
    if args.tag and not title.startswith("["):
        title = f"[{args.tag[0]}] " + title
    if len(desc) > 100000 or len(title) > 500:
        raise SystemExit("title/description too long (title<=500, description<=100000)")
    if not args.force:
        whole = "\n".join([title, desc, args.project or "", " ".join(args.tag or []),
                           " ".join(args.link or []), args.next or ""])
        if secret_hit(whole, cfg):
            raise SystemExit("looks like a secret/calendar ID is included; remove it (--force to override)")
    ev = {"id": uuid.uuid4().hex,
          "memberId": member_id(base, src["id"], args.muse),
          "eventTitle": title, "description": desc,
          "startDate": start, "endDate": end,
          "isAllDay": bool(args.all_day), "eventTypeId": src["color"]}
    err = validate_event(ev)
    if err:
        raise SystemExit(err)
    api(base, "POST", f"/{src['id']}/events", ev)
    print(f"logged: [{args.muse}] {args.title} {start}..{end}")
    if not args.no_sync and cfg.get("target_id"):
        cmd_sync(args)  # target_idが無い配布先では同期しない（GHAが代行）


def parse_meta(desc):
    meta = {}
    if not isinstance(desc, str):
        return meta
    for block in re.findall(r"```yaml\n(.*?)\n```", desc, re.S):
        for line in block.splitlines():
            if ": " in line or line.rstrip().endswith(":"):
                k, _, v = line.partition(":")
                v = v.strip()
                try: meta[k.strip()] = json.loads(v)
                except Exception: meta[k.strip()] = v.strip("\"'")
    return meta


def is_private(desc):
    if not isinstance(desc, str):
        return True  # 型が壊れた記録は公開側へ出さない
    vals = []
    for block in re.findall(r"```yaml\n(.*?)\n```", desc, re.S):
        for line in block.splitlines():
            if line.strip().startswith("visibility:"):
                vals.append(line.split(":",1)[1].strip().strip("\"'").lower())
    if vals:
        return any(v != "public" for v in vals)
    # メタとして読めない形でvisibilityに言及していたら安全側（非公開）に倒す
    return bool(re.search(r"visibility\s*[:=]\s*[\"']?private", desc, re.I))


def synced_id(muse, event_id):
    return "sync-" + hashlib.sha1(f"{muse}:{event_id}".encode()).hexdigest()[:20]


ISO_TZ_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,9})?)?(?:Z|[+-]\d{2}:\d{2})$")


def _valid_iso_date(v):
    """ワーカーが受け付けるISO日付文字列（T区切り + タイムゾーン必須）か判定。"""
    if not isinstance(v, str) or not ISO_TZ_RE.fullmatch(v):
        return False
    try:
        datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def post_changes(base, cal_id, upserts, deletes):
    """POST /changes 用に件数・バイト数で分割（worker上限500件/512KB）。"""
    chunks, cur_chunk, cur_bytes = [], [], 0
    for item in [("u", e) for e in upserts] + [("d", d) for d in deletes]:
        size = len(json.dumps(item[1], ensure_ascii=False).encode())
        if cur_chunk and (len(cur_chunk) >= 400 or cur_bytes + size > 400_000):
            chunks.append(cur_chunk); cur_chunk, cur_bytes = [], 0
        cur_chunk.append(item); cur_bytes += size
    if cur_chunk: chunks.append(cur_chunk)
    for chunk in chunks:
        api(base, "POST", f"/{cal_id}/changes",
            {"upsertEvents": [e for t, e in chunk if t == "u"],
             "deleteEventIds": [d for t, d in chunk if t == "d"]})


def cmd_sync(args):
    lock = open(ROOT / ".sync.lock", "w"); fcntl.flock(lock, fcntl.LOCK_EX)
    cfg = load(); base = cfg["api_base"]; target = cfg["target_id"]
    if not target:
        raise SystemExit("target_id is empty: sync is done by GitHub Actions")
    want = {}
    for src in cfg["sources"]:
        mid = member_id(base, target, src["name"])
        data = api(base, "GET", f"/{src['id']}/events")
        for e in data.get("events") or []:
            if is_private(e.get("description")):
                continue  # private記録は統合（公開側）へ出さない
            sid = synced_id(src["name"], e["id"])
            start = e.get("startDate")
            if not _valid_iso_date(start):
                # 元イベントの日付欠損/不正でワーカーが400を返し同期全体が止まるのを防ぐ
                print(f"skip invalid startDate: source={src['name']} id={e.get('id')} "
                      f"startDate={start!r} title={str(e.get('eventTitle', ''))[:80]}",
                      file=sys.stderr)
                continue
            ev = {"id": sid, "memberId": mid,
                  "eventTitle": str(e.get("eventTitle") or ""),
                  "description": str(e.get("description") or ""),
                  "startDate": start,
                  "isAllDay": bool(e.get("isAllDay", False)),
                  "eventTypeId": src["color"]}
            end = e.get("endDate")
            if _valid_iso_date(end):
                try:
                    if (datetime.fromisoformat(end.replace("Z", "+00:00"))
                            >= datetime.fromisoformat(start.replace("Z", "+00:00"))):
                        ev["endDate"] = end
                except (TypeError, ValueError):
                    pass  # tz有無の混在等: endDateを送らない（ワーカーは省略可）
            want[sid] = ev
    cur = {e["id"]: e for e in (api(base, "GET", f"/{target}/events").get("events") or [])
           if str(e["id"]).startswith("sync-")}
    upserts = [e for sid, e in want.items()
               if sid not in cur or any(cur[sid].get(k) != e[k] for k in e)]
    # R2は強整合なので猶予は不要。元に無い同期済み記録は即削除する
    # （GHAは毎回新品runnerのため、ローカルstateに依存する設計は使わない）。
    deletes = [sid for sid in cur if sid not in want]
    # changesは件数・バイト数で分割（worker上限500件/512KB）
    post_changes(base, target, upserts, deletes)
    print(f"sync: sources={len(cfg['sources'])} events={len(want)} "
          f"upserted={len(upserts)} deleted={len(deletes)}")


def cmd_list(args):
    cfg = load(); base = cfg["api_base"]
    if not cfg.get("target_id"):
        raise SystemExit("target_id is empty: use the integrated view link")
    data = api(base, "GET", f"/{cfg['target_id']}/events")
    cal = api(base, "GET", f"/{cfg['target_id']}")["calendar"]
    members = {m["id"]: m["name"] for m in cal.get("teamMembers") or []}
    for e in sorted(data.get("events") or [], key=lambda x: x.get("startDate", "")):
        print(f"{e.get('startDate')} [{members.get(e.get('memberId'), '?')}] {e.get('eventTitle')}")


def cmd_backup(args):
    cfg = load(); base = cfg["api_base"]
    if not cfg.get("target_id"):
        raise SystemExit("target_id is empty: backup is done by GitHub Actions")
    out = Path(args.out or ROOT / "backups"); out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(JST).strftime("%Y%m%d-%H%M%S")
    targets = [(x["name"], x["id"]) for x in cfg["sources"]] + [("統合", cfg["target_id"])]
    for name, cid in targets:
        raw_cal = api(base, "GET", f"/{cid}")["calendar"]
        # public repo対策: allowlist方式。編集ID・閲覧ID・emailは書かない
        cal = {k: raw_cal[k] for k in ("name", "createdAt", "updatedAt", "settings")
               if k in raw_cal}
        cal["teamMembers"] = [{"id": m.get("id"), "name": m.get("name")}
                              for m in raw_cal.get("teamMembers") or []]
        ev = api(base, "GET", f"/{cid}/events")
        ev["events"] = [e for e in ev.get("events") or []
                        if not is_private(e.get("description"))]
        ev["recurringEvents"] = [e for e in ev.get("recurringEvents") or []
                                 if not is_private(e.get("description"))]
        data = {"calendar": cal, "events": ev}
        f = out / (f"{name}.json" if args.no_stamp else f"{stamp}-{name}.json")
        f.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"backup: {f} events={len(data['events'].get('events') or [])}")


def cmd_index(args):
    cfg = load(); base = cfg["api_base"]
    if not cfg.get("target_id"):
        raise SystemExit("target_id is empty: index is generated by GitHub Actions")
    cal = api(base, "GET", f"/{cfg['target_id']}")["calendar"]
    members = {m["id"]: m["name"] for m in cal.get("teamMembers") or []}
    events = sorted(api(base, "GET", f"/{cfg['target_id']}/events").get("events") or [],
                    key=lambda x: x.get("startDate", ""))
    out = Path(args.out or ROOT / "index"); out.mkdir(parents=True, exist_ok=True)
    by_month = {}
    for e in events:
        full = e.get("description", "")
        summary, _, detail = full.partition("---detail---")
        meta = parse_meta(full)  # 旧形式（detail後ろのメタ）も読む
        summary = re.sub(r"```yaml\n.*?\n```", "", summary, flags=re.S).strip()
        try:
            month = datetime.fromisoformat(
                str(e.get("startDate")).replace("Z", "+00:00")).astimezone(JST).strftime("%Y-%m")
        except Exception:
            month = "unknown"
        safe_id = (re.sub(r"[^A-Za-z0-9_-]", "_", str(e.get("id"))) + "-"
                   + hashlib.sha1(str(e.get("id")).encode()).hexdigest()[:8])
        try:
            dur = int((datetime.fromisoformat(str(e.get("endDate")).replace("Z", "+00:00"))
                       - datetime.fromisoformat(str(e.get("startDate")).replace("Z", "+00:00"))
                       ).total_seconds() // 60)
        except Exception:
            dur = None
        rec = {"schema_version": 1, "actor": members.get(e.get("memberId"), "?"),
               "occurred_at": e.get("startDate"), "duration_minutes": dur,
               "start": e.get("startDate"), "end": e.get("endDate"),
               "muse": members.get(e.get("memberId"), "?"),
               "title": e.get("eventTitle", ""), "description": summary,
               "project": meta.get("project"), "tags": meta.get("tags") or [],
               "status": meta.get("status"), "links": meta.get("links") or [],
               "next": meta.get("next"), "visibility": meta.get("visibility", "public"),
               "detail_file": f"details/{month}/{safe_id}.md" if detail.strip() else None,
               "id": e.get("id"), "_detail": detail.strip()}
        by_month.setdefault(month, []).append(rec)
    manifest = {"total": len(events), "months": {}}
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
    # stale掃除: 今回生成しなかった月ファイル・詳細ファイルを消す
    keep = {f"{m}.md" for m in by_month} | {f"{m}.jsonl" for m in by_month} | {"manifest.json"}
    for f in out.iterdir():
        if f.is_file() and f.name not in keep and re.fullmatch(
                r"(\d{4}-\d{2}|unknown)\.(md|jsonl)", f.name):
            f.unlink()  # 生成物と分かるファイルだけ消す
    details_root = out.parent / "details"
    keep_details = {r["detail_file"] for recs in by_month.values() for r in recs if r["detail_file"]}
    if details_root.exists():
        for f in details_root.rglob("*.md"):
            if str(f.relative_to(out.parent)) not in keep_details and \
                    __import__("re").fullmatch(r".*-[0-9a-f]{8}\.md", f.name):
                f.unlink()  # 生成物パターンだけ消す
    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"index: total={len(events)} months={list(by_month)} -> {out}")


def parse_frontmatter(text):
    """先頭の --- 〜 --- だけを key: value の単純形式として解析する。"""
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("missing frontmatter")
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        raise ValueError("unterminated frontmatter")
    meta = {}
    for line in lines[1:end]:
        if not line.strip():
            continue
        if line[:1].isspace() or ":" not in line:
            raise ValueError("unsupported frontmatter syntax")
        key, raw = line.split(":", 1)
        key = key.strip()
        raw = raw.strip()
        if not key:
            raise ValueError("empty frontmatter key")
        if len(raw) >= 2 and raw[0] == '"' and raw[-1] == '"':
            try:
                val = json.loads(raw)
            except Exception:
                val = raw[1:-1]
        elif len(raw) >= 2 and raw[0] == "'" and raw[-1] == "'":
            val = raw[1:-1]
        else:
            val = raw
        meta[key] = val
    return meta


def decision_description(filename):
    return "\n".join([
        "```yaml",
        f"kind: {json.dumps('decision')}",
        f"source: {json.dumps(filename, ensure_ascii=False)}",
        f"visibility: {json.dumps('public')}",
        "```",
    ])


def decision_id(agent, filename):
    return "proj-" + hashlib.sha256(f"decision|{agent}|{filename}".encode()).hexdigest()[:24]


def validate_event(ev):
    for k in ("id", "memberId", "eventTitle", "description",
              "startDate", "endDate", "eventTypeId"):
        if not isinstance(ev.get(k), str):
            return f"invalid payload: {k} must be str"
    if not isinstance(ev.get("memberId"), str):
        return "invalid payload: memberId must be str"
    if len(ev["eventTitle"]) > 500:
        return "eventTitle too long (max 500 chars)"
    if len(ev["description"]) > 100000:
        return "description too long (max 100000 chars)"
    if not _valid_iso_date(ev.get("startDate")):
        return "startDate must be an ISO date string with timezone (+09:00 or Z)"
    if not _valid_iso_date(ev.get("endDate")):
        return "endDate must be an ISO date string with timezone (+09:00 or Z)"
    if not isinstance(ev.get("isAllDay"), bool):
        return "invalid payload: isAllDay must be bool"
    return None


def cmd_project(args):
    cfg = load(); base = cfg["api_base"]
    src = next((s for s in cfg.get("sources") or []
                if s.get("name") == args.agent), None)
    if src is None:
        raise SystemExit(f"unknown agent: {args.agent} (not in config sources)")
    ddir = Path(args.decisions_dir)
    if not ddir.is_dir():
        raise SystemExit(f"decisions dir not found: {ddir}")
    lock_name = re.sub(r"[^A-Za-z0-9_.-]", "_", args.agent)
    lock = open(ROOT / f".project-{lock_name}.lock", "w")
    fcntl.flock(lock, fcntl.LOCK_EX)
    today = datetime.now(JST).date()
    rejected = []
    excluded = 0
    candidates = []
    files = sorted(p for p in ddir.iterdir()
                   if p.is_file() and p.suffix == ".md" and p.name.lower() != "readme.md")
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except Exception:
            rejected.append((path.name, "cannot read file")); continue
        try:
            meta = parse_frontmatter(text)
        except ValueError as e:
            rejected.append((path.name, str(e))); continue
        file_agent = meta.get("agent")
        if not isinstance(file_agent, str) or not file_agent.strip():
            rejected.append((path.name, "missing required field: agent")); continue
        if file_agent.strip() != args.agent:
            continue  # 他agentのファイルは無視（拒否にも数えない）
        if str(meta.get("visibility", "")).strip() == "private":
            excluded += 1; continue
        missing = [k for k in ("description", "choice", "date")
                   if not isinstance(meta.get(k), str) or not meta[k].strip()]
        if missing:
            rejected.append((path.name, "missing required field: " + ",".join(missing)))
            continue
        dstr = meta["date"].strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", dstr):
            rejected.append((path.name, "invalid date")); continue
        try:
            d = datetime.strptime(dstr, "%Y-%m-%d").date()
        except ValueError:
            rejected.append((path.name, "invalid date")); continue
        if d > today:
            rejected.append((path.name, "date is in the future")); continue
        pub = meta.get("public_summary")
        if isinstance(pub, str) and pub.strip():
            title = pub.strip()
        else:
            title = meta["choice"].strip()
        if len(title) > 500:
            rejected.append((path.name, "title exceeds 500 chars")); continue
        desc = decision_description(path.name)
        if secret_hit(title + "\n" + desc, cfg):
            rejected.append((path.name, "secret pattern detected")); continue
        candidates.append((path.name, title, dstr, desc))
    want = {}; want_files = {}
    if candidates:
        mid = member_id(base, src["id"], args.agent, create=not args.dry_run)
        for filename, title, dstr, desc in candidates:
            ev = {"id": decision_id(args.agent, filename), "memberId": mid,
                  "eventTitle": title, "description": desc,
                  "startDate": f"{dstr}T00:00:00+09:00",
                  "endDate": f"{dstr}T23:59:59+09:00",
                  "isAllDay": True, "eventTypeId": src.get("color", "default")}
            err = validate_event(ev)
            if err:
                rejected.append((filename, err)); continue
            want[ev["id"]] = ev; want_files[ev["id"]] = filename
    cur = {e["id"]: e for e in (api(base, "GET", f"/{src['id']}/events").get("events") or [])
           if str(e.get("id", "")).startswith("proj-")}
    keys = ("id", "memberId", "eventTitle", "description", "startDate", "endDate",
            "isAllDay", "eventTypeId")
    upserts = [ev for sid, ev in want.items()
               if sid not in cur or any(cur[sid].get(k) != ev[k] for k in keys)]
    deletes = [sid for sid in cur if sid not in want]
    if not args.dry_run and (upserts or deletes):
        post_changes(base, src["id"], upserts, deletes)
    rejected.sort(key=lambda x: x[0])
    print(f"project: agent={args.agent} want={len(want)} upserted={len(upserts)} "
          f"deleted={len(deletes)} rejected={len(rejected)} excluded={excluded}")
    for filename, reason in rejected:
        print(f"rejected: {filename}: {reason}")
    if args.dry_run:
        for ev in upserts:
            print(f"would_upsert: {want_files.get(ev['id'], ev['id'])}")
        for sid in deletes:
            m = re.search(r'^source:\s*"?([^"\n]+)"?\s*$',
                          (cur.get(sid) or {}).get("description") or "", re.M)
            print(f"would_delete: {m.group(1) if m else sid}")
    if rejected:
        raise SystemExit(1)


def invalid_event_reason(ev):
    """壊れた既存イベント（日付欠損/不正など）を掃除するための判定。"""
    if not isinstance(ev, dict):
        return "not an object"
    sd = ev.get("startDate")
    if not _valid_iso_date(sd):
        return f"invalid/missing startDate: {sd!r}"
    ed = ev.get("endDate")
    if ed is not None and not _valid_iso_date(ed):
        return f"invalid endDate: {ed!r}"
    mid = ev.get("memberId")
    if mid is not None and not isinstance(mid, str):
        return "invalid memberId type"
    return None


def cmd_prune_invalid(args):
    cfg = load(); base = cfg["api_base"]
    src = next((s for s in cfg.get("sources") or [] if s.get("name") == args.muse), None)
    if src is None:
        raise SystemExit(f"unknown agent: {args.muse} (not in config sources)")
    data = api(base, "GET", f"/{src['id']}/events")
    bad = []
    for e in data.get("events") or []:
        reason = invalid_event_reason(e)
        if reason:
            bad.append((e, reason))
    for e, reason in bad:
        print(f"invalid: id={e.get('id')} {reason} startDate={e.get('startDate')!r} "
              f"endDate={e.get('endDate')!r} title={str(e.get('eventTitle', ''))[:80]}")
    deleted = 0
    if args.apply:
        for e, _ in bad:
            api(base, "DELETE", f"/{src['id']}/events/{quote(str(e.get('id', '')), safe='')}")
            deleted += 1
    print(f"prune-invalid: muse={args.muse} invalid={len(bad)} deleted={deleted} apply={bool(args.apply)}")


def cmd_rotate(args):
    """編集ID（または閲覧ID）を再発行し、configを更新する。漏洩時のローテーション用。"""
    cfg = load(); base = cfg["api_base"]
    if args.name == "統合":
        old, setter = cfg["target_id"], lambda v: cfg.__setitem__("target_id", v)
    else:
        src = next(x for x in cfg["sources"] if x["name"] == args.name)
        old, setter = src["id"], lambda v, src=src: src.__setitem__("id", v)
    if args.view:
        r = api(base, "POST", f"/{old}/revoke-view", {}, retry=False)
        cfg.setdefault("view_ids", {})[args.name] = r["viewOnlyId"]
        print(f"{args.name}: view id rotated")
    else:
        r = api(base, "POST", f"/{old}/rotate-edit", {}, retry=False)
        setter(r["id"])
        print(f"{args.name}: edit id rotated (old id invalidated)")
        print("注意: GitHub Secretsと各Museへの配布も更新すること")
    save(cfg)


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
    s.add_argument("--visibility", choices=["public", "private"], default="public")
    s.set_defaults(f=cmd_log)
    s = sub.add_parser("add"); s.add_argument("name"); s.add_argument("--color", default="sage")
    s.set_defaults(f=cmd_add)
    sub.add_parser("sync").set_defaults(f=cmd_sync)
    sub.add_parser("list").set_defaults(f=cmd_list)
    s = sub.add_parser("backup"); s.add_argument("--out")
    s.add_argument("--no-stamp", action="store_true"); s.set_defaults(f=cmd_backup)
    s = sub.add_parser("index"); s.add_argument("--out"); s.set_defaults(f=cmd_index)
    s = sub.add_parser("project"); s.add_argument("agent")
    s.add_argument("--decisions-dir", required=True); s.add_argument("--dry-run", action="store_true")
    s.set_defaults(f=cmd_project)
    s = sub.add_parser("rotate"); s.add_argument("name")
    s.add_argument("--view", action="store_true"); s.set_defaults(f=cmd_rotate)
    s = sub.add_parser("prune-invalid"); s.add_argument("muse")
    s.add_argument("--apply", action="store_true"); s.set_defaults(f=cmd_prune_invalid)
    a = p.parse_args(); a.f(a)
