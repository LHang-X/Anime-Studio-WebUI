# -*- coding: utf-8 -*-
"""Serial job runner backed by SQLite.

One worker is intentional for a single-GPU studio: it keeps VRAM pressure
predictable and makes cancellation/retry semantics easy to reason about.
"""
import json
import secrets
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import comfy, config, db


def build_inputs(prompt: str, seed: int, params: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "idea": prompt,
        "style_preset": "auto",
        "checkpoint": params.get("model") or "auto",
        "lora_name": params.get("lora_name") or "none",
        "lora_strength": float(params.get("lora_strength", 0.8) or 0.8),
        "seed": int(seed),
        "width": int(params.get("width", 1216)),
        "height": int(params.get("height", 832)),
        "steps": int(params.get("steps", 30)),
        "cfg": float(params.get("cfg", 5.5)),
        "sampler_name": params.get("sampler_name") or "euler_ancestral",
        "scheduler": params.get("scheduler") or "normal",
        "hires_fix": bool(params.get("hires_fix", True)),
        "hires_scale": float(params.get("hires_scale", 1.35)),
        "hires_denoise": float(params.get("hires_denoise", 0.4)),
    }


def create_job(project_id: int, name: str, prompts: List[str], params: Dict[str, Any], user: Dict[str, Any], seeds: Optional[List[int]] = None, repeat: int = 1) -> int:
    clean = []
    for p in prompts:
        p = str(p or "").strip()
        if p:
            clean.append(p)
    if not clean:
        raise ValueError("至少需要一条提示词")
    try:
        repeat = max(1, min(8, int(repeat or 1)))
    except Exception:
        repeat = 1
    total = len(clean) * repeat
    if total > config.MAX_BATCH_ITEMS:
        raise ValueError("单批最多 %d 张（提示词条数 × 每行次数）" % config.MAX_BATCH_ITEMS)
    seed_mode = params.get("seed_mode", "random")
    base_seed = int(params.get("base_seed", 0) or 0)
    if base_seed < 0:
        base_seed = 0
    with db.connect() as conn:
        if not conn.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
            raise ValueError("项目不存在")
        payload = dict(params)
        opts = comfy.get_sampler_options()
        if payload.get("sampler_name") not in (opts.get("samplers") or []):
            samplers = opts.get("samplers") or ["euler_ancestral"]
            payload["sampler_name"] = "euler_ancestral" if "euler_ancestral" in samplers else samplers[0]
        if payload.get("scheduler") not in (opts.get("schedulers") or []):
            schedulers = opts.get("schedulers") or ["normal"]
            payload["scheduler"] = "normal" if "normal" in schedulers else schedulers[0]
        payload["seed_mode"] = "fixed" if seed_mode == "fixed" else "random"
        payload["base_seed"] = base_seed
        payload["repeat"] = repeat
        cur = conn.execute(
            "INSERT INTO jobs(project_id, name, status, total, payload_json, created_by, created_at)"
            " VALUES(?,?,?,?,?,?,?)",
            (project_id, (name or "批量出图").strip()[:100], "queued", total, json.dumps(payload, ensure_ascii=False), user.get("id"), db.now_iso()),
        )
        job_id = cur.lastrowid
        idx = 0
        for i, prompt in enumerate(clean):
            for r in range(repeat):
                if seeds is not None and i < len(seeds) and seeds[i] is not None:
                    seed = (int(seeds[i]) + r) % (2 ** 31 - 1)
                elif payload["seed_mode"] == "fixed":
                    seed = (base_seed + idx) % (2 ** 31 - 1)
                else:
                    seed = secrets.randbelow(2 ** 31 - 1)
                conn.execute(
                    "INSERT INTO job_items(job_id, idx, prompt, seed, status, created_at) VALUES(?,?,?,?,?,?)",
                    (job_id, idx, prompt, seed, "pending", db.now_iso()),
                )
                idx += 1
        db.audit(conn, user, "job.create", "job:%s" % job_id, "%d prompts x%d = %d images, model=%s" % (len(clean), repeat, total, payload.get("model") or "auto"))
        conn.commit()
    return int(job_id)


def cancel_job(job_id: int, user: Dict[str, Any]) -> bool:
    with db.connect() as conn:
        row = conn.execute("SELECT status FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not row or row["status"] not in ("queued", "running"):
            return False
        conn.execute("UPDATE jobs SET status='canceled', finished_at=? WHERE id=?", (db.now_iso(), job_id))
        conn.execute("UPDATE job_items SET status='canceled' WHERE job_id=? AND status IN ('pending','running')", (job_id,))
        db.audit(conn, user, "job.cancel", "job:%s" % job_id)
        conn.commit()
    return True


def retry_job(job_id: int, user: Dict[str, Any]) -> bool:
    with db.connect() as conn:
        row = conn.execute("SELECT status FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not row or row["status"] not in ("failed", "completed_with_errors", "canceled"):
            return False
        conn.execute(
            "UPDATE job_items SET status='pending', error='', image_path='', meta_json='{}'"
            " WHERE job_id=? AND status IN ('failed','canceled')",
            (job_id,),
        )
        done = int(conn.execute("SELECT COUNT(*) FROM job_items WHERE job_id=? AND status='done'", (job_id,)).fetchone()[0])
        total = int(conn.execute("SELECT COUNT(*) FROM job_items WHERE job_id=?", (job_id,)).fetchone()[0])
        conn.execute(
            "UPDATE jobs SET status='queued', done=?, failed=0, error='', started_at=NULL, finished_at=NULL WHERE id=?",
            (done, job_id),
        )
        db.audit(conn, user, "job.retry", "job:%s" % job_id, "remaining=%d" % (total - done))
        conn.commit()
    return True


def retry_item(job_id: int, idx: int, user: Dict[str, Any]) -> bool:
    """Retry one failed/canceled item without rerunning the whole batch."""
    with db.connect() as conn:
        job = conn.execute("SELECT status FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not job or job["status"] in ("queued", "running"):
            return False
        item = conn.execute(
            "SELECT id, status FROM job_items WHERE job_id=? AND idx=?", (job_id, idx)
        ).fetchone()
        if not item or item["status"] not in ("failed", "canceled"):
            return False
        conn.execute(
            "UPDATE job_items SET status='pending', error='', image_path='', meta_json='{}' WHERE id=?",
            (item["id"],),
        )
        failed = int(conn.execute("SELECT COUNT(*) FROM job_items WHERE job_id=? AND status='failed'", (job_id,)).fetchone()[0])
        conn.execute(
            "UPDATE jobs SET status='queued', failed=?, error='', finished_at=NULL WHERE id=?",
            (failed, job_id),
        )
        db.audit(conn, user, "job.retry_item", "job:%s/item:%s" % (job_id, idx))
        conn.commit()
    return True


class JobRunner:
    def __init__(self):
        self._event = threading.Event()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._recover()
        self._thread = threading.Thread(target=self._loop, name="studio-job-worker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._event.set()

    def wake(self) -> None:
        self._event.set()

    def _recover(self) -> None:
        with db.connect() as conn:
            rows = conn.execute("SELECT id FROM jobs WHERE status='running'").fetchall()
            for r in rows:
                conn.execute("UPDATE jobs SET status='queued', finished_at=NULL WHERE id=?", (r["id"],))
                conn.execute("UPDATE job_items SET status='pending' WHERE job_id=? AND status='running'", (r["id"],))
            conn.commit()

    def _loop(self) -> None:
        while not self._stop.is_set():
            job = self._claim()
            if not job:
                self._event.wait(1.5)
                self._event.clear()
                continue
            try:
                self._process(job)
            except Exception:
                # A worker crash must not take down the web service.
                try:
                    self._finish(job, "failed", "worker error")
                except Exception:
                    pass

    def _claim(self) -> Optional[int]:
        with db.connect() as conn:
            row = conn.execute("SELECT id FROM jobs WHERE status='queued' ORDER BY id LIMIT 1").fetchone()
            if not row:
                return None
            conn.execute(
                "UPDATE jobs SET status='running', started_at=? WHERE id=? AND status='queued'",
                (db.now_iso(), row["id"]),
            )
            conn.commit()
            return int(row["id"])

    def _finish(self, job_id: int, status: str, error: str = "") -> None:
        with db.connect() as conn:
            conn.execute(
                "UPDATE jobs SET status=?, error=?, finished_at=? WHERE id=?",
                (status, error[:1000], db.now_iso(), job_id),
            )
            conn.commit()

    def _canceled(self, job_id: int) -> bool:
        with db.connect() as conn:
            row = conn.execute("SELECT status FROM jobs WHERE id=?", (job_id,)).fetchone()
            return bool(row and row["status"] == "canceled")

    def _process(self, job_id: int) -> None:
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            items = conn.execute("SELECT * FROM job_items WHERE job_id=? ORDER BY idx", (job_id,)).fetchall()
        if not row:
            return
        payload = json.loads(row["payload_json"] or "{}")
        out_dir = config.OUTPUT_DIR / ("job_%d" % job_id)
        out_dir.mkdir(parents=True, exist_ok=True)
        for item in items:
            if item["status"] != "pending":
                continue
            if self._canceled(job_id):
                break
            item_id = int(item["id"])
            with db.connect() as conn:
                conn.execute("UPDATE job_items SET status='running', error='' WHERE id=?", (item_id,))
                conn.commit()
            original = item["prompt"]
            prompt = original
            ai_expansion = None
            expand_mode = payload.get("expand_mode") or ("plugin" if payload.get("expand_prompt") else "none")
            try:
                if expand_mode == "ai":
                    from . import ai as ai_service
                    ai_expansion = ai_service.expand_prompt(original, mode="anime", use_rag=True)
                    prompt = ai_expansion.get("positive") or original
                elif expand_mode == "plugin":
                    prompt = comfy.expand_prompt(original)
                inputs = build_inputs(prompt, int(item["seed"]), payload)
                prompt_id = comfy.submit_generation(inputs)
                images = comfy.wait_for_images(prompt_id, timeout=config.COMFY_TIMEOUT, cancel_check=lambda: self._canceled(job_id))
                image = images[0]
                data = comfy.download_image(image)
                saved = out_dir / ("item_%03d.png" % item["idx"])
                saved.write_bytes(data)
                rel = str(saved.relative_to(config.DATA_DIR)).replace("\\", "/")
                meta = {
                    "job_id": job_id,
                    "item_idx": item["idx"],
                    "original_prompt": original,
                    "prompt": prompt,
                    "expand_mode": expand_mode,
                    "ai_expansion": ai_expansion,
                    "seed": int(item["seed"]),
                    "params": payload,
                    "comfy_prompt_id": prompt_id,
                    "source_image": image,
                }
                meta_path = out_dir / ("item_%03d.json" % item["idx"])
                meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
                with db.connect() as conn:
                    conn.execute(
                        "UPDATE job_items SET status='done', image_path=?, meta_json=?, error='' WHERE id=?",
                        (rel, json.dumps(meta, ensure_ascii=False), item_id),
                    )
                    conn.execute("UPDATE jobs SET done=done+1 WHERE id=?", (job_id,))
                    conn.commit()
            except Exception as exc:
                status = "canceled" if self._canceled(job_id) or "取消" in str(exc) else "failed"
                with db.connect() as conn:
                    conn.execute(
                        "UPDATE job_items SET status=?, error=? WHERE id=?",
                        (status, str(exc)[:1000], item_id),
                    )
                    if status == "failed":
                        conn.execute("UPDATE jobs SET failed=failed+1 WHERE id=?", (job_id,))
                    conn.commit()
            if self._canceled(job_id):
                break
        with db.connect() as conn:
            row = conn.execute("SELECT status, total, done, failed FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not row:
                return
            if row["status"] == "canceled":
                return
            if row["done"] == row["total"]:
                final = "completed"
            elif row["failed"] > 0:
                final = "completed_with_errors"
            else:
                final = "failed"
            conn.execute("UPDATE jobs SET status=?, finished_at=? WHERE id=?", (final, db.now_iso(), job_id))
            conn.commit()
