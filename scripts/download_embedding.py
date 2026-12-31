# -*- coding: utf-8 -*-
"""Download BGE-small-zh-v1.5 files into data/models/embeddings (not bundled)."""
import os
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DIR = ROOT / "data" / "models" / "embeddings" / "bge-small-zh-v1.5"
FILES = ["config.json", "tokenizer.json", "tokenizer_config.json", "vocab.txt", "special_tokens_map.json", "model.safetensors"]
BASES = [
    "https://huggingface.co/BAAI/bge-small-zh-v1.5/resolve/main",
    "https://hf-mirror.com/BAAI/bge-small-zh-v1.5/resolve/main",
]


def main():
    target = Path(os.getenv("STUDIO_EMBEDDING_DIR", str(DEFAULT_DIR))).resolve()
    target.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        dest = target / name
        if dest.is_file() and dest.stat().st_size > 0:
            print("exists", name, dest.stat().st_size)
            continue
        ok = False
        for base in BASES:
            for verify in (True, False):
                try:
                    if not verify:
                        import urllib3
                        urllib3.disable_warnings()
                    with requests.get(base + "/" + name, timeout=180, stream=True, verify=verify) as r:
                        if r.status_code != 200:
                            print("http", r.status_code, name, base)
                            continue
                        tmp = dest.with_suffix(dest.suffix + ".part")
                        with open(tmp, "wb") as f:
                            for chunk in r.iter_content(256 * 1024):
                                f.write(chunk)
                        tmp.replace(dest)
                    print("downloaded", name, dest.stat().st_size, base)
                    ok = True
                    break
                except Exception as exc:
                    print("retry", name, base, ("verify=%s" % verify), str(exc)[:120])
            if ok:
                break
        if not ok:
            print("MISSING", name)
    print("embedding dir:", target)
    print("If Chroma/transformers are not installed: pip install -r requirements-vector.txt")


if __name__ == "__main__":
    main()
