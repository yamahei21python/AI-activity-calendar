#!/usr/bin/env python3
"""自己完結テスト: 一時ディレクトリ + 同梱モックサーバーで実行。実データに触らない。
実行: python3 tests/test_activity.py"""
import json, os, subprocess, sys, tempfile, time, urllib.request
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
            print("ALL TESTS PASSED")
        finally:
            srv.terminate()


if __name__ == "__main__":
    main()
