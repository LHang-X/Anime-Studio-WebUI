# -*- coding: utf-8 -*-
"""Back up the local SQLite database and generated outputs into a zip."""
import argparse
import json
import os
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("STUDIO_DATA_DIR", str(ROOT / "data"))).resolve()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "backups"))
    args = parser.parse_args()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    db_path = DATA_DIR / "studio.db"
    if not db_path.is_file():
        raise SystemExit("找不到数据库：%s" % db_path)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    archive = out_dir / ("anime-studio-backup-%s.zip" % stamp)
    tmp_db = Path(tempfile.gettempdir()) / ("studio-backup-%s.db" % stamp)
    src = sqlite3.connect(str(db_path))
    dst = sqlite3.connect(str(tmp_db))
    try:
        src.backup(dst)
    finally:
        dst.close(); src.close()
    outputs = DATA_DIR / "outputs"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(tmp_db, "data/studio.db")
        if outputs.is_dir():
            for p in outputs.rglob("*"):
                if p.is_file():
                    zf.write(p, "data/" + str(p.relative_to(DATA_DIR)).replace("\\", "/"))
        zf.writestr("manifest.json", json.dumps({
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "data_dir": str(DATA_DIR),
            "note": "包含 SQLite 数据库与 outputs；不包含 API Key 或 .env。",
        }, ensure_ascii=False, indent=2))
    try:
        tmp_db.unlink()
    except OSError:
        pass
    print("backup:", archive)
    print("size:", archive.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
