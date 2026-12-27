#!/usr/bin/env python3
"""自己完結テスト: 一時ディレクトリ + 同梱モックサーバーで実行。実データに触らない。
実行: python3 tests/test_activity.py"""
import hashlib, json, os, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).parent.parent
PORT = 18791
BASE = f"http://127.0.0.1:{PORT}/api/calendars"


def run(env, *args, expect_fail=False):
    r = subprocess.run([sys.executable, str(ROOT / "activity_calendar.py"), *args],
                       env=env, capture_output=True, text=True)
    if expect_fail:
        assert r.returncode != 0, f"should fail: {args}\n{r.stdout}{r.stderr}"
    else:
        assert r.returncode == 0, f"failed: {args}\n{r.stdout}{r.stderr}"
    return r.stdout + r.stderr


def write_decision(ddir, filename, agent="MacMuse", choice="成果", date="2026-12-20",
                   description="判断の記録", situation="状況", reason="理由",
                   public_summary=None, visibility=None, body="補足"):
    lines = ["---", f"description: {description}", f"agent: {agent}", f"date: {date}",
             f"situation: {situation}", f"choice: {choice}", f"reason: {reason}"]
    if public_summary is not None:
        lines.append(f"public_summary: {public_summary}")
    if visibility is not None:
        lines.append(f"visibility: {visibility}")
    lines.append("---")
    if body:
        lines += ["", body]
    p = ddir / filename
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def parse_summary(out):
    line = next(l for l in out.splitlines() if l.startswith("project: "))
    parts = dict(kv.split("=", 1) for kv in line[len("project: "):].split())
    return {k: (int(v) if v.isdigit() else v) for k, v in parts.items()}


def get_events(cal_id):
    return json.loads(urllib.request.urlopen(f"{BASE}/{cal_id}/events").read())["events"]


def calendar_team_names(cal_id):
    cal = json.loads(urllib.request.urlopen(f"{BASE}/{cal_id}").read())["calendar"]
    return sorted(m.get("name", "") for m in cal.get("teamMembers") or [])


def main():
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        env = {**os.environ, "ACTIVITY_CONFIG": str(td / "config.json")}
        srv = subprocess.Popen(
            [sys.executable, str(ROOT / "tests/mock_server.py")],
            env={**os.environ, "BCAL_PORT": str(PORT),
                 "BCAL_DATA": str(td / "data.json")},
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(50):
                try:
                    urllib.request.urlopen(f"http://127.0.0.1:{PORT}/", timeout=1); break
                except Exception:
                    time.sleep(0.1)
            run(env, "setup", "--api-base", BASE)
            # naive datetime はJSTとして受理、end省略はstart+30分
            run(env, "log", "MacMuse", "通常記録", "--start", "2026-12-20T10:00")
            # 秘密ガード: detail / next / link 経由も拒否
            detail = td / "d.md"; detail.write_text("key ghp_12345678901234567890abcd")
            run(env, "log", "MacMuse", "x", "--detail-file", str(detail), expect_fail=True)
            run(env, "log", "MacMuse", "x", "--next", "token=abcdefghijklmnop", expect_fail=True)
            run(env, "log", "MacMuse", "x", "--link", "https://e.example/?api_key=abcdefghij",
                expect_fail=True)
            # 未来日付拒否
            run(env, "log", "MacMuse", "未来", "--start", "2999-01-01T10:00+09:00",
                expect_fail=True)
            # private記録は統合に出ない
            run(env, "log", "XMuse", "秘密の作業", "--visibility", "private",
                "--start", "2026-12-20T09:00+09:00")
            out = run(env, "list")
            assert "通常記録" in out and "秘密の作業" not in out, out
            # 削除同期は即時（猶予なし）
            cfg = json.loads((td / "config.json").read_text())
            mac = cfg["sources"][0]["id"]
            events = json.loads(urllib.request.urlopen(
                f"{BASE}/{mac}/events").read())["events"]
            ev_id = events[0]["id"]
            req = urllib.request.Request(f"{BASE}/{mac}/events/{ev_id}", method="DELETE")
            urllib.request.urlopen(req)
            run(env, "sync")
            out = run(env, "list")
            assert "通常記録" not in out, out
            # index生成とstale掃除
            run(env, "log", "MacMuse", "残る記録", "--project", "p1", "--tag", "実装",
                "--start", "2026-12-20T08:00+09:00")
            idx = td / "index"; run(env, "index", "--out", str(idx))
            rec = json.loads((idx / "2026-12.jsonl").read_text().splitlines()[0])
            assert rec["project"] == "p1" and rec["tags"] == ["実装"], rec
            (idx / "1999-01.jsonl").write_text("stale")
            run(env, "index", "--out", str(idx))
            assert not (idx / "1999-01.jsonl").exists()
            # backup allowlist: 編集ID・閲覧ID・private記録が入らない
            bk = td / "backups"; run(env, "backup", "--out", str(bk), "--no-stamp")
            text = "".join(f.read_text() for f in bk.iterdir())
            for s in cfg["sources"]:
                assert s["id"] not in text
            assert cfg["target_id"] not in text and "秘密の作業" not in text
            # detail+メタ併用でもindexメタが残る / manifest安定
            detail = td / "d.md"; detail.write_text("長い詳細")
            run(env, "log", "MacMuse", "詳細付き", "--project", "p2", "--next", "次",
                "--detail-file", str(detail), "--start", "2026-12-20T09:00+09:00")
            run(env, "index", "--out", str(idx))
            recs = [json.loads(x) for x in (idx / "2026-12.jsonl").read_text().splitlines()]
            rec = [r for r in recs if r["title"] == "詳細付き"][0]
            assert rec["project"] == "p2" and rec["next"] == "次" and rec["detail_file"], rec
            man1 = (idx / "manifest.json").read_text()
            run(env, "index", "--out", str(idx))
            assert (idx / "manifest.json").read_text() == man1, "manifest must be stable"
            # private書式ゆれ（引用符なし）も公開側へ出ない
            body = json.dumps({"id": "pv1", "eventTitle": "書式ゆれprivate",
                "description": "x\n```yaml\nvisibility: private\n```",
                "startDate": "2026-12-20T10:00:00+09:00",
                "endDate": "2026-12-20T11:00:00+09:00"}).encode()
            req = urllib.request.Request(f"{BASE}/{mac}/events", data=body,
                headers={"Content-Type": "application/json"}, method="POST")
            urllib.request.urlopen(req)
            run(env, "sync")
            assert "書式ゆれprivate" not in run(env, "list")

            # ---------- project: decisions 投影 ----------
            mac_id = cfg["sources"][0]["id"]
            x_id = cfg["sources"][1]["id"]
            oppo_id = cfg["sources"][2]["id"]
            all_ids = [mac_id, x_id, oppo_id, cfg["target_id"]]
            manual_count = sum(1 for e in get_events(mac_id)
                               if not str(e["id"]).startswith("proj-"))
            target_before = len(get_events(cfg["target_id"]))

            d1 = td / "decisions1"; d1.mkdir()
            run(env, "project", "UnknownMuse", "--decisions-dir", str(d1), expect_fail=True)
            write_decision(d1, "2026-12-20-MacMuse-public-a.md", choice="公開成果A")
            write_decision(d1, "2026-12-20-XMuse-other-b.md", agent="XMuse",
                           choice="XMuseの判断")
            write_decision(d1, "2026-12-20-MacMuse-private-c.md",
                           choice="非公開の成果C", visibility="private")
            out = run(env, "project", "MacMuse", "--decisions-dir", str(d1))
            s = parse_summary(out)
            assert s == {"agent": "MacMuse", "want": 1, "upserted": 1, "deleted": 0,
                         "rejected": 0, "excluded": 1}, out
            mac_events = get_events(mac_id)
            proj = [e for e in mac_events if str(e["id"]).startswith("proj-")]
            assert len(proj) == 1 and proj[0]["eventTitle"] == "公開成果A", mac_events
            pe = proj[0]
            expect_id = "proj-" + hashlib.sha256(
                b"decision|MacMuse|2026-12-20-MacMuse-public-a.md").hexdigest()[:24]
            assert pe["id"] == expect_id, pe["id"]
            assert pe["startDate"] == "2026-12-20T00:00:00+09:00", pe
            assert pe["endDate"] == "2026-12-20T23:59:59+09:00", pe
            assert pe["isAllDay"] is True and pe["eventTypeId"] == "blueberry", pe
            assert pe["description"] == (
                '```yaml\nkind: "decision"\n'
                'source: "2026-12-20-MacMuse-public-a.md"\n'
                'visibility: "public"\n```'), pe["description"]
            assert pe["memberId"] == "m-" + hashlib.sha1(b"MacMuse").hexdigest()[:12], pe
            assert len(mac_events) == manual_count + 1
            assert len(get_events(x_id)) == 1, get_events(x_id)  # 他agent専用は不変
            assert len(get_events(oppo_id)) == 0, get_events(oppo_id)
            assert len(get_events(cfg["target_id"])) == target_before

            # 冪等性: 同じ入力で2回目は upserted=0 deleted=0・総数不変
            total_before = len(get_events(mac_id))
            out = run(env, "project", "MacMuse", "--decisions-dir", str(d1))
            s = parse_summary(out)
            assert s["want"] == 1 and s["upserted"] == 0 and s["deleted"] == 0, out
            assert len(get_events(mac_id)) == total_before

            # 源泉修正: choice書き換え→upserted=1・ID不変・総数不変
            write_decision(d1, "2026-12-20-MacMuse-public-a.md", choice="公開成果A改")
            out = run(env, "project", "MacMuse", "--decisions-dir", str(d1))
            s = parse_summary(out)
            assert s["upserted"] == 1 and s["deleted"] == 0 and s["want"] == 1, out
            mac_events = get_events(mac_id)
            assert len(mac_events) == total_before, mac_events
            pe = next(e for e in mac_events if str(e["id"]).startswith("proj-"))
            assert pe["id"] == expect_id and pe["eventTitle"] == "公開成果A改", pe

            # 源泉削除: deleted=1・手動logイベントは残る
            (d1 / "2026-12-20-MacMuse-public-a.md").unlink()
            out = run(env, "project", "MacMuse", "--decisions-dir", str(d1))
            s = parse_summary(out)
            assert s["want"] == 0 and s["deleted"] == 1 and s["upserted"] == 0, out
            mac_events = get_events(mac_id)
            assert len(mac_events) == manual_count, mac_events
            assert all(not str(e["id"]).startswith("proj-") for e in mac_events)
            titles = [e["eventTitle"] for e in mac_events]
            assert any("残る記録" in t for t in titles), titles

            # dry-run: 書き込み0（イベント・メンバー不変）で差分件数を表示
            d2 = td / "decisions2"; d2.mkdir()
            write_decision(d2, "2026-12-20-OPPOMuse-dryrun-d.md", agent="OPPOMuse",
                           choice="dry-run対象")
            def snapshot():
                return {cid: {"events": sorted(json.dumps(e, sort_keys=True)
                                               for e in get_events(cid)),
                              "team_members": calendar_team_names(cid)}
                        for cid in all_ids}
            before = snapshot()
            out = run(env, "project", "OPPOMuse", "--decisions-dir", str(d2), "--dry-run")
            s = parse_summary(out)
            assert s["want"] == 1 and s["upserted"] == 1 and s["deleted"] == 0 \
                and s["rejected"] == 0, out
            assert "would_upsert: 2026-12-20-OPPOMuse-dryrun-d.md" in out, out
            assert snapshot() == before, "dry-run changed server state"

            # dry-run の削除差分も書き込まず表示する
            run(env, "project", "OPPOMuse", "--decisions-dir", str(d2))
            assert len(get_events(oppo_id)) == 1
            d2b = td / "decisions2b"; d2b.mkdir()
            before = snapshot()
            out = run(env, "project", "OPPOMuse", "--decisions-dir", str(d2b), "--dry-run")
            s = parse_summary(out)
            assert s["want"] == 0 and s["deleted"] == 1 and s["upserted"] == 0, out
            assert "would_delete: 2026-12-20-OPPOMuse-dryrun-d.md" in out, out
            assert snapshot() == before, "dry-run delete changed server state"

            # 公開ゲート: カナリア20種は全て拒否・公開側に0件・終了コード非0
            d3 = td / "decisions3"; d3.mkdir()
            canaries = [
                "sk-proj-ABCDEFGHIJKLMNOPQRST",
                "ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
                "github_pat_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_abcdefghijklmnopqrstuvwxyz",
                "AKIAABCDEFGHIJKLMNOP",
                "AIzaSyABCDEFGHIJKLMNOPQRSTUVWXYZ012345678",
                "xoxb-1234567890-abcdefghij",
                "-----BEGIN PRIVATE KEY-----",
                "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U",
                "password=hunter2hunter2",
                "passwd: letmein",
                "secret=mysecretvalue",
                "api_key=abcdef123456",
                "api-key: abcdef123456",
                "token=abcdef123456",
                "token: abcdef123456",
                f"config id {mac_id}",
                f"view id {cfg['view_ids']['XMuse']}",
                f"target id {cfg['target_id']}",
                "https://x.workers.dev/abc123def456ghi789",
                "https://y.workers.dev/worker-id-9-abcdefgh",
            ]
            assert len(canaries) == 20, len(canaries)
            for i, c in enumerate(canaries, 1):
                write_decision(d3, f"2026-12-20-MacMuse-canary-{i:02d}.md", choice=c)
            out = run(env, "project", "MacMuse", "--decisions-dir", str(d3), expect_fail=True)
            s = parse_summary(out)
            assert s["want"] == 0 and s["upserted"] == 0 and s["rejected"] == 20, out
            cal_text = json.dumps(get_events(mac_id), ensure_ascii=False)
            for c in canaries:
                assert c not in cal_text, c

            # 不正入力4種は拒否・正常分は投影
            d4 = td / "decisions4"; d4.mkdir()
            (d4 / "2026-12-20-MacMuse-nofm.md").write_text("# ただの本文\n", encoding="utf-8")
            write_decision(d4, "2026-12-20-MacMuse-baddate.md", date="2026-02-30")
            write_decision(d4, "2026-12-20-MacMuse-future.md", date="2999-01-01")
            write_decision(d4, "2026-12-20-MacMuse-long.md", choice="あ" * 501)
            write_decision(d4, "2026-12-20-MacMuse-good.md", choice="正常成果E")
            out = run(env, "project", "MacMuse", "--decisions-dir", str(d4), expect_fail=True)
            s = parse_summary(out)
            assert s["want"] == 1 and s["upserted"] == 1 and s["rejected"] == 4 \
                and s["deleted"] == 0, out
            for fn in ("2026-12-20-MacMuse-nofm.md", "2026-12-20-MacMuse-baddate.md",
                       "2026-12-20-MacMuse-future.md", "2026-12-20-MacMuse-long.md"):
                assert fn in out, out
            titles = [e["eventTitle"] for e in get_events(mac_id)]
            assert "正常成果E" in titles and ("あ" * 501) not in titles, titles

            # 非公開項目の不漏洩（situation/reason/本文/description/choice）
            d5 = td / "decisions5"; d5.mkdir()
            write_decision(d5, "2026-12-20-MacMuse-leak-01.md", choice="公開される判断",
                           public_summary="公開タイトルF",
                           description="DESC_LEAK_MARKER_XYZ",
                           situation="SIT_LEAK_MARKER_XYZ",
                           reason="REASON_LEAK_MARKER_XYZ",
                           body="BODY_LEAK_MARKER_XYZ")
            out = run(env, "project", "MacMuse", "--decisions-dir", str(d5))
            s = parse_summary(out)
            assert s["want"] == 1 and s["upserted"] == 1 and s["rejected"] == 0, out
            pe = next(e for e in get_events(mac_id) if e["eventTitle"] == "公開タイトルF")
            blob = json.dumps(pe, ensure_ascii=False)
            for marker in ("DESC_LEAK_MARKER_XYZ", "SIT_LEAK_MARKER_XYZ",
                           "REASON_LEAK_MARKER_XYZ", "BODY_LEAK_MARKER_XYZ",
                           "公開される判断"):
                assert blob.count(marker) == 0, (marker, blob)
            # ---------- record API edge cases: title tag prefix / emoji count / prune ----------
            # tag prefix is included in the 500-char limit (previously checked before prefix)
            out = run(env, "log", "MacMuse", "あ" * 498, "--tag", "実装",
                      "--start", "2026-12-20T10:00+09:00", expect_fail=True)
            assert "too long" in out, out
            # 500 emoji = 500 code points (worker counts code points after fix)
            run(env, "log", "MacMuse", "😀" * 500, "--start", "2026-12-20T10:10+09:00")
            titles = [e["eventTitle"] for e in get_events(mac_id)]
            assert "😀" * 500 in titles, "emoji title should be accepted (500 chars)"
            # UTF-8 JSON body (not ensure_ascii): 90000 Japanese chars fit under 512KB
            # (via --detail-file: a 270KB argv exceeds Linux MAX_ARG_STRLEN)
            detail_path = td / "long-detail.txt"
            detail_path.write_text("あ" * 90000, encoding="utf-8")
            run(env, "log", "MacMuse", "長文記録", "--detail-file", str(detail_path),
                "--start", "2026-12-20T10:20+09:00")
            long_ev = [e for e in get_events(mac_id) if e["eventTitle"] == "長文記録"][0]
            assert len(long_ev["description"]) >= 90000 and "あ" * 100 in long_ev["description"]

            # prune-invalid: legacy broken events (missing dates) are listed and removed only with --apply
            broken = json.dumps({"id": "broken-legacy-1", "eventTitle": "broken legacy",
                                 "description": ""}).encode()
            req = urllib.request.Request(f"{BASE}/{mac_id}/events", data=broken,
                headers={"Content-Type": "application/json"}, method="POST")
            urllib.request.urlopen(req)
            assert any(e["id"] == "broken-legacy-1" for e in get_events(mac_id))
            out = run(env, "prune-invalid", "MacMuse")
            assert "invalid=1 deleted=0 apply=False" in out and "broken-legacy-1" in out, out
            assert any(e["id"] == "broken-legacy-1" for e in get_events(mac_id))
            out = run(env, "prune-invalid", "MacMuse", "--apply")
            assert "invalid=1 deleted=1 apply=True" in out, out
            assert not any(e["id"] == "broken-legacy-1" for e in get_events(mac_id))
            print("ALL TESTS PASSED")
        finally:
            srv.terminate()


if __name__ == "__main__":
    main()
