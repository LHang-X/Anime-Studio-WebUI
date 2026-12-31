# -*- coding: utf-8 -*-
"""Automation example: create a batch job with an API token and download results.

Usage:
  python scripts/automation_example.py --base-url http://127.0.0.1:8200 ^
    --token st_xxx --project-id 1 --prompt "樱花树下的动漫少女" --repeat 2
"""
import argparse
import json
import os
import time
from pathlib import Path

import requests


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default=os.getenv("STUDIO_BASE_URL", "http://127.0.0.1:8200"))
    ap.add_argument("--token", default=os.getenv("STUDIO_API_TOKEN", ""))
    ap.add_argument("--project-id", type=int, default=1)
    ap.add_argument("--prompt", action="append", default=[])
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--out", default="automation_output")
    ap.add_argument("--poll", type=float, default=3.0)
    args = ap.parse_args()
    if not args.token:
        raise SystemExit("provide --token (create one at API page) or STUDIO_API_TOKEN")
    base = args.base_url.rstrip("/")
    headers = {"Authorization": "Bearer " + args.token}
    prompts = args.prompt or ["樱花树下的动漫少女，日系赛璐璐，柔和光影"]
    r = requests.post(base + "/api/jobs", headers=headers, json={
        "project_id": args.project_id, "name": "API automation batch",
        "prompts": prompts, "repeat": args.repeat, "model": "auto",
    }, timeout=30)
    if r.status_code >= 400:
        raise SystemExit("create job failed: %s %s" % (r.status_code, r.text[:300]))
    job_id = r.json()["job_id"]
    print("job", job_id, "created")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    while True:
        time.sleep(args.poll)
        d = requests.get(base + "/api/jobs/%d" % job_id, headers=headers, timeout=30).json()["job"]
        print("status", d["status"], d["done"], "/", d["total"], "failed", d["failed"])
        if d["status"] in ("completed", "completed_with_errors", "failed", "canceled"):
            break
    for it in d.get("items", []):
        if it.get("status") == "done" and it.get("image_url"):
            img = requests.get(base + it["image_url"], headers=headers, timeout=120)
            if img.status_code == 200:
                p = out / ("job%d_item%03d.png" % (job_id, it["idx"]))
                p.write_bytes(img.content)
                print("saved", p, len(img.content))
    manifest = out / ("job%d.json" % job_id)
    manifest.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    print("manifest", manifest)


if __name__ == "__main__":
    main()
