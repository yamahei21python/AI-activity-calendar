#!/usr/bin/env python3
"""AI-activity-calendar WorkerをR2バインディング付きでデプロイする。
使い方: python3 deploy.py [--allow-create true|false]
既存custom.cloudflare接続（Workers Scripts Edit + R2 Edit）を使う。鍵は扱わない。"""
import argparse, json, sys, uuid
from pathlib import Path
sys.path.insert(0, str(Path.home() / "workspace/custom-connectors/custom.cloudflare/bin"))
from cloudflare_api import call

import os
ACCOUNT = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "b5bd202c1b736c3a09527babe2f6307c")
WORKER = "ai-activity-calendar"
BUCKET = "ai-activity-calendar"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-create", default="false", choices=["true", "false"])
    args = ap.parse_args()

    status, payload = call("POST", f"/accounts/{ACCOUNT}/r2/buckets", body={"name": BUCKET})
    print("bucket:", status, payload.get("success"),
          [e.get("message") for e in payload.get("errors") or []])

    code = (Path(__file__).parent / "worker.js").read_bytes()
    metadata = {
        "main_module": "worker.js",
        "compatibility_date": "2026-12-01",
        "bindings": [
            {"type": "r2_bucket", "name": "CAL_R2", "bucket_name": BUCKET},
            {"type": "plain_text", "name": "ALLOW_CREATE", "text": args.allow_create},
        ],
    }
    boundary = "----muse" + uuid.uuid4().hex
    body = b""
    for name, filename, ctype, data in [
        ("metadata", None, "application/json", json.dumps(metadata).encode()),
        ("worker.js", "worker.js", "application/javascript+module", code),
    ]:
        disp = f'form-data; name="{name}"' + (f'; filename="{filename}"' if filename else "")
        body += (f"--{boundary}\r\nContent-Disposition: {disp}\r\n"
                 f"Content-Type: {ctype}\r\n\r\n").encode() + data + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    status, payload = call("PUT", f"/accounts/{ACCOUNT}/workers/scripts/{WORKER}",
                           raw_body=body,
                           content_type=f"multipart/form-data; boundary={boundary}")
    print("worker:", status, payload.get("success"),
          [e.get("message") for e in payload.get("errors") or []])
    if status >= 400:
        raise SystemExit(1)
    status, payload = call("POST", f"/accounts/{ACCOUNT}/workers/scripts/{WORKER}/subdomain",
                           body={"enabled": True})
    print("subdomain:", status, payload.get("success"),
          [e.get("message") for e in payload.get("errors") or []])


if __name__ == "__main__":
    main()
