# -*- coding: utf-8 -*-
"""Restore a backup zip. Stop the WebUI service before running this."""
import argparse
import os
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("STUDIO_DATA_DIR", str(ROOT / "data"))).resolve()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive")
    parser.add_argument("--force", action="store_true", help="replace existing data")
    args = parser.parse_args()
    archive = Path(args.archive).resolve()
    if not archive.is_file():
        raise SystemExit("找不到备份文件：%s" % archive)
    with zipfile.ZipFile(archive) as zf:
        names = zf.namelist()
        if "data/studio.db" not in names:
            raise SystemExit("备份里没有 data/studio.db")
        if DATA_DIR.exists() and any(DATA_DIR.iterdir()) and not args.force:
            raise SystemExit("data 目录非空；确认替换请加 --force（建议先备份当前 data）")
        if args.force and DATA_DIR.exists():
            shutil.rmtree(DATA_DIR)
        for name in names:
            if not name.startswith("data/") or ".." in Path(name).parts:
                continue
            target = DATA_DIR / name[len("data/"):]
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(name) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)
    print("restored to", DATA_DIR)
    print("请重新启动 Anime Studio WebUI，并检查账号/任务/图片。")


if __name__ == "__main__":
    main()
