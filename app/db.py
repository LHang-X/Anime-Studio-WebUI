# -*- coding: utf-8 -*-
"""SQLite persistence for Anime Studio WebUI."""
import json
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from . import config


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect() -> sqlite3.Connection:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(config.DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'artist',
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS projects (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  description TEXT NOT NULL DEFAULT '',
  created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'queued',
  total INTEGER NOT NULL DEFAULT 0,
  done INTEGER NOT NULL DEFAULT 0,
  failed INTEGER NOT NULL DEFAULT 0,
  error TEXT NOT NULL DEFAULT '',
  payload_json TEXT NOT NULL,
  created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL,
  started_at TEXT,
  finished_at TEXT
);
CREATE TABLE IF NOT EXISTS job_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  idx INTEGER NOT NULL,
  prompt TEXT NOT NULL,
  seed INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  error TEXT NOT NULL DEFAULT '',
  image_path TEXT NOT NULL DEFAULT '',
  meta_json TEXT NOT NULL DEFAULT '{}',
  review_status TEXT NOT NULL DEFAULT 'unreviewed',
  created_at TEXT NOT NULL,
  UNIQUE(job_id, idx)
);
CREATE TABLE IF NOT EXISTS character_cards (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  aliases TEXT NOT NULL DEFAULT '',
  prompt TEXT NOT NULL DEFAULT '',
  negative TEXT NOT NULL DEFAULT '',
  lora TEXT NOT NULL DEFAULT 'none',
  lora_strength REAL NOT NULL DEFAULT 0.8,
  base_family TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS character_images (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  card_id INTEGER NOT NULL REFERENCES character_cards(id) ON DELETE CASCADE,
  filename TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE(card_id, filename)
);
CREATE TABLE IF NOT EXISTS audit_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER,
  username TEXT NOT NULL DEFAULT '',
  action TEXT NOT NULL,
  target TEXT NOT NULL DEFAULT '',
  detail TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS datasets (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  training_type TEXT NOT NULL DEFAULT 'character',
  subject TEXT NOT NULL DEFAULT '我的角色',
  trigger_word TEXT NOT NULL DEFAULT 'ohwx subject',
  base_model TEXT NOT NULL DEFAULT '',
  style_notes TEXT NOT NULL DEFAULT '',
  output_dir TEXT NOT NULL DEFAULT '',
  train_job_id TEXT NOT NULL DEFAULT '',
  created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS dataset_images (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  dataset_id INTEGER NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
  filename TEXT NOT NULL,
  caption TEXT NOT NULL DEFAULT '',
  caption_source TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  UNIQUE(dataset_id, filename)
);
CREATE TABLE IF NOT EXISTS knowledge_docs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  source TEXT NOT NULL DEFAULT 'manual',
  content TEXT NOT NULL DEFAULT '',
  created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS knowledge_chunks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  doc_id INTEGER NOT NULL REFERENCES knowledge_docs(id) ON DELETE CASCADE,
  chunk_index INTEGER NOT NULL,
  text TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS agent_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  goal TEXT NOT NULL,
  project_id INTEGER,
  status TEXT NOT NULL DEFAULT 'completed',
  trace_json TEXT NOT NULL DEFAULT '[]',
  draft_json TEXT NOT NULL DEFAULT '{}',
  final_text TEXT NOT NULL DEFAULT '',
  created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS api_tokens (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  token_hash TEXT NOT NULL UNIQUE,
  prefix TEXT NOT NULL,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL,
  last_used_at TEXT NOT NULL DEFAULT '',
  active INTEGER NOT NULL DEFAULT 1
);
"""


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        for table, col, ddl in (
            ("users", "active", "INTEGER NOT NULL DEFAULT 1"),
            ("job_items", "review_status", "TEXT NOT NULL DEFAULT 'unreviewed'"),
        ):
            cols = [r[1] for r in conn.execute("PRAGMA table_info(%s)" % table).fetchall()]
            if col not in cols:
                conn.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, col, ddl))
        if conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0:
            conn.execute(
                "INSERT INTO projects(name, description, created_at) VALUES(?,?,?)",
                ("默认项目", "首次启动自动创建，可在工作台继续添加项目", now_iso()),
            )
        conn.commit()
    sync_characters_from_plugin()


def sync_characters_from_plugin() -> int:
    """Import missing cards from the plugin's characters.json. Existing cards are kept."""
    if not config.PLUGIN_CHARACTERS:
        return 0
    inserted = 0
    try:
        data = json.loads(config.PLUGIN_CHARACTERS.read_text(encoding="utf-8"))
        with connect() as conn:
            for name, card in (data or {}).items():
                if not isinstance(card, dict):
                    continue
                aliases = ", ".join(card.get("aliases") or [])
                cur = conn.execute(
                    "INSERT OR IGNORE INTO character_cards(name, aliases, prompt, negative, lora, lora_strength, base_family, created_at)"
                    " VALUES(?,?,?,?,?,?,?,?)",
                    (
                        name,
                        aliases,
                        card.get("prompt", ""),
                        card.get("negative", ""),
                        card.get("lora", "none") or "none",
                        float(card.get("lora_strength", 0.8) or 0.8),
                        card.get("base_family", ""),
                        now_iso(),
                    ),
                )
                inserted += max(0, cur.rowcount)
            conn.commit()
    except Exception:
        pass
    return inserted


def match_character(text: str) -> Optional[Dict[str, Any]]:
    """Same longest-alias matching rule as the ComfyUI plugin."""
    low = (text or "").strip().lower()
    if not low:
        return None
    best = None
    best_len = 0
    with connect() as conn:
        rows = conn.execute("SELECT * FROM character_cards").fetchall()
    for row in rows:
        d = dict(row)
        aliases = [d.get("name", "")] + [a.strip() for a in (d.get("aliases") or "").split(",") if a.strip()]
        for alias in aliases:
            a = alias.lower()
            if a and a in low and len(a) > best_len:
                best = d
                best_len = len(a)
    return best


def row_dict(row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
    return dict(row) if row is not None else None


def audit(conn: sqlite3.Connection, user: Optional[Dict[str, Any]], action: str, target: str = "", detail: str = "") -> None:
    conn.execute(
        "INSERT INTO audit_logs(user_id, username, action, target, detail, created_at) VALUES(?,?,?,?,?,?)",
        (
            (user or {}).get("id"),
            (user or {}).get("username", "system"),
            action,
            str(target or ""),
            str(detail or "")[:1000],
            now_iso(),
        ),
    )


def get_user_by_name(username: str) -> Optional[sqlite3.Row]:
    with connect() as conn:
        return conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()


def user_count() -> int:
    with connect() as conn:
        return int(conn.execute("SELECT COUNT(*) FROM users").fetchone()[0])


def create_user(username: str, password_hash: str, role: str = "artist") -> Dict[str, Any]:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO users(username, password_hash, role, created_at) VALUES(?,?,?,?)",
            (username, password_hash, role, now_iso()),
        )
        conn.commit()
        return row_dict(conn.execute("SELECT id, username, role, created_at FROM users WHERE id=?", (cur.lastrowid,)).fetchone())


def list_users() -> List[Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute("SELECT id, username, role, active, created_at FROM users ORDER BY id").fetchall()
        return [dict(r) for r in rows]


def get_user(user_id: int) -> Optional[sqlite3.Row]:
    with connect() as conn:
        return conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()


def update_user(user_id: int, role: Optional[str] = None, active: Optional[bool] = None, password_hash: Optional[str] = None) -> bool:
    sets = []
    vals: List[Any] = []
    if role is not None:
        sets.append("role=?"); vals.append(role)
    if active is not None:
        sets.append("active=?"); vals.append(1 if active else 0)
    if password_hash is not None:
        sets.append("password_hash=?"); vals.append(password_hash)
    if not sets:
        return False
    vals.append(user_id)
    with connect() as conn:
        cur = conn.execute("UPDATE users SET %s WHERE id=?" % ", ".join(sets), vals)
        if password_hash is not None or active is False:
            conn.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
        conn.commit()
        return cur.rowcount > 0


def update_character(card_id: int, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    allowed = ("name", "aliases", "prompt", "negative", "lora", "lora_strength", "base_family")
    sets = []
    vals: List[Any] = []
    for k in allowed:
        if k in fields:
            sets.append("%s=?" % k); vals.append(fields[k])
    if not sets:
        return None
    vals.append(card_id)
    with connect() as conn:
        conn.execute("UPDATE character_cards SET %s WHERE id=?" % ", ".join(sets), vals)
        conn.commit()
        row = conn.execute("SELECT * FROM character_cards WHERE id=?", (card_id,)).fetchone()
        return dict(row) if row else None


def delete_character(card_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM character_cards WHERE id=?", (card_id,))
        conn.commit()
        return cur.rowcount > 0


def get_character(card_id: int) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM character_cards WHERE id=?", (card_id,)).fetchone()
        return dict(row) if row else None


def list_character_images(card_id: int) -> List[Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM character_images WHERE card_id=? ORDER BY id", (card_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def add_character_image(card_id: int, filename: str) -> Dict[str, Any]:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO character_images(card_id, filename, created_at) VALUES(?,?,?)",
            (card_id, filename, now_iso()),
        )
        conn.commit()
        return dict(conn.execute("SELECT * FROM character_images WHERE id=?", (cur.lastrowid,)).fetchone())


def get_character_image(image_id: int) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM character_images WHERE id=?", (image_id,)).fetchone()
        return dict(row) if row else None


def delete_character_image(image_id: int) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM character_images WHERE id=?", (image_id,)).fetchone()
        if not row:
            return None
        conn.execute("DELETE FROM character_images WHERE id=?", (image_id,))
        conn.commit()
        return dict(row)


def upsert_character(card: Dict[str, Any], overwrite: bool = False) -> str:
    """Insert a card or update an existing one by name. Returns created / updated / skipped."""
    name = str(card.get("name") or "").strip()[:60]
    if not name:
        raise ValueError("角色名不能为空")
    aliases = card.get("aliases") or ""
    if isinstance(aliases, (list, tuple)):
        aliases = ", ".join(str(x) for x in aliases if str(x).strip())
    values = {
        "aliases": str(aliases),
        "prompt": str(card.get("prompt") or ""),
        "negative": str(card.get("negative") or ""),
        "lora": str(card.get("lora") or "none"),
        "lora_strength": float(card.get("lora_strength") or 0.8),
        "base_family": str(card.get("base_family") or ""),
    }
    with connect() as conn:
        row = conn.execute("SELECT id FROM character_cards WHERE name=?", (name,)).fetchone()
        if row:
            if not overwrite:
                return "skipped"
            conn.execute(
                "UPDATE character_cards SET aliases=?, prompt=?, negative=?, lora=?, lora_strength=?, base_family=? WHERE id=?",
                (values["aliases"], values["prompt"], values["negative"], values["lora"],
                 values["lora_strength"], values["base_family"], row["id"]),
            )
            conn.commit()
            return "updated"
        conn.execute(
            "INSERT INTO character_cards(name, aliases, prompt, negative, lora, lora_strength, base_family, created_at)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (name, values["aliases"], values["prompt"], values["negative"], values["lora"],
             values["lora_strength"], values["base_family"], now_iso()),
        )
        conn.commit()
        return "created"


def set_review_status(item_id: int, status: str) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        conn.execute("UPDATE job_items SET review_status=? WHERE id=?", (status, item_id))
        conn.commit()
        row = conn.execute("SELECT * FROM job_items WHERE id=?", (item_id,)).fetchone()
        return dict(row) if row else None


def list_datasets() -> List[Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT d.*, (SELECT COUNT(*) FROM dataset_images i WHERE i.dataset_id=d.id) AS image_count,"
            " (SELECT COUNT(*) FROM dataset_images i WHERE i.dataset_id=d.id AND i.caption<>'') AS caption_count"
            " FROM datasets d ORDER BY d.id DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def get_dataset(dataset_id: int) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM datasets WHERE id=?", (dataset_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["images"] = [dict(r) for r in conn.execute(
            "SELECT * FROM dataset_images WHERE dataset_id=? ORDER BY id", (dataset_id,)
        ).fetchall()]
        return d


def create_dataset(name: str, training_type: str, subject: str, trigger_word: str,
                   base_model: str, style_notes: str, user_id: Optional[int]) -> Dict[str, Any]:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO datasets(name, training_type, subject, trigger_word, base_model, style_notes, created_by, created_at)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (name.strip(), training_type, subject.strip(), trigger_word.strip(), base_model, style_notes.strip(), user_id, now_iso()),
        )
        conn.commit()
        return dict(conn.execute("SELECT * FROM datasets WHERE id=?", (cur.lastrowid,)).fetchone())


def update_dataset_fields(dataset_id: int, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    allowed = ("name", "training_type", "subject", "trigger_word", "base_model", "style_notes", "output_dir", "train_job_id")
    sets, vals = [], []
    for k in allowed:
        if k in fields:
            sets.append("%s=?" % k); vals.append(fields[k])
    if not sets:
        return None
    vals.append(dataset_id)
    with connect() as conn:
        conn.execute("UPDATE datasets SET %s WHERE id=?" % ", ".join(sets), vals)
        conn.commit()
        row = conn.execute("SELECT * FROM datasets WHERE id=?", (dataset_id,)).fetchone()
        return dict(row) if row else None


def add_dataset_image(dataset_id: int, filename: str) -> Dict[str, Any]:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO dataset_images(dataset_id, filename, created_at) VALUES(?,?,?)",
            (dataset_id, filename, now_iso()),
        )
        conn.commit()
        return dict(conn.execute("SELECT * FROM dataset_images WHERE id=?", (cur.lastrowid,)).fetchone())


def update_dataset_image(image_id: int, caption: str, source: str = "manual") -> Optional[Dict[str, Any]]:
    with connect() as conn:
        conn.execute("UPDATE dataset_images SET caption=?, caption_source=? WHERE id=?", (caption, source, image_id))
        conn.commit()
        row = conn.execute("SELECT * FROM dataset_images WHERE id=?", (image_id,)).fetchone()
        return dict(row) if row else None


def delete_user(user_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM users WHERE id=?", (user_id,))
        conn.commit()
        return cur.rowcount > 0


def delete_project(project_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM projects WHERE id=?", (project_id,))
        conn.commit()
        return cur.rowcount > 0


def delete_job(job_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM jobs WHERE id=?", (job_id,))
        conn.commit()
        return cur.rowcount > 0


def delete_dataset(dataset_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM datasets WHERE id=?", (dataset_id,))
        conn.commit()
        return cur.rowcount > 0


def delete_dataset_image(image_id: int) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM dataset_images WHERE id=?", (image_id,)).fetchone()
        if not row:
            return None
        conn.execute("DELETE FROM dataset_images WHERE id=?", (image_id,))
        conn.commit()
        return dict(row)


def list_knowledge_docs() -> List[Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT d.*, (SELECT COUNT(*) FROM knowledge_chunks c WHERE c.doc_id=d.id) AS chunk_count"
            " FROM knowledge_docs d ORDER BY d.id DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def get_knowledge_doc(doc_id: int) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM knowledge_docs WHERE id=?", (doc_id,)).fetchone()
        return dict(row) if row else None


def add_knowledge_doc(name: str, content: str, source: str, user_id: Optional[int]) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO knowledge_docs(name, source, content, created_by, created_at) VALUES(?,?,?,?,?)",
            (name.strip(), source, content, user_id, now_iso()),
        )
        conn.commit()
        return int(cur.lastrowid)


def add_knowledge_chunks(doc_id: int, texts: List[str]) -> None:
    with connect() as conn:
        for i, text in enumerate(texts):
            conn.execute("INSERT INTO knowledge_chunks(doc_id, chunk_index, text) VALUES(?,?,?)", (doc_id, i, text))
        conn.commit()


def delete_knowledge_doc(doc_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM knowledge_docs WHERE id=?", (doc_id,))
        conn.commit()
        return cur.rowcount > 0


def all_knowledge_chunks() -> List[Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT c.id, c.doc_id, c.chunk_index, c.text, d.name AS doc_name, d.source AS doc_source"
            " FROM knowledge_chunks c JOIN knowledge_docs d ON d.id=c.doc_id ORDER BY c.id"
        ).fetchall()
        return [dict(r) for r in rows]


def create_agent_run(goal: str, project_id: Optional[int], status: str, trace: List[Dict[str, Any]],
                     draft: Dict[str, Any], final_text: str, user_id: Optional[int]) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO agent_runs(goal, project_id, status, trace_json, draft_json, final_text, created_by, created_at)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (goal, project_id, status, json.dumps(trace, ensure_ascii=False),
             json.dumps(draft or {}, ensure_ascii=False), final_text, user_id, now_iso()),
        )
        conn.commit()
        return int(cur.lastrowid)


def list_agent_runs(limit: int = 50) -> List[Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, goal, project_id, status, final_text, created_at FROM agent_runs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


def get_agent_run(run_id: int) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM agent_runs WHERE id=?", (run_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        for k, default in (("trace_json", []), ("draft_json", {})):
            try:
                d[k] = json.loads(d.get(k) or "null") or default
            except Exception:
                d[k] = default
        d["trace"] = d["trace_json"]
        d["draft"] = d["draft_json"]
        return d


def update_agent_run(run_id: int, status: Optional[str] = None, draft: Optional[Dict[str, Any]] = None) -> bool:
    sets, vals = [], []
    if status is not None:
        sets.append("status=?"); vals.append(status)
    if draft is not None:
        sets.append("draft_json=?"); vals.append(json.dumps(draft, ensure_ascii=False))
    if not sets:
        return False
    vals.append(run_id)
    with connect() as conn:
        cur = conn.execute("UPDATE agent_runs SET %s WHERE id=?" % ", ".join(sets), vals)
        conn.commit()
        return cur.rowcount > 0


def delete_agent_run(run_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM agent_runs WHERE id=?", (run_id,))
        conn.commit()
        return cur.rowcount > 0


def create_api_token(name: str, user_id: int):
    import hashlib
    import secrets
    raw = "st_" + secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    prefix = raw[:10] + "…" + raw[-4:]
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO api_tokens(name, token_hash, prefix, user_id, created_at) VALUES(?,?,?,?,?)",
            ((name or "API Token").strip()[:80], token_hash, prefix, user_id, now_iso()),
        )
        conn.commit()
        row = dict(conn.execute(
            "SELECT id, name, prefix, user_id, created_at, last_used_at, active FROM api_tokens WHERE id=?",
            (cur.lastrowid,),
        ).fetchone())
        row["token"] = raw
        return row


def list_api_tokens() -> List[Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT t.id, t.name, t.prefix, t.user_id, u.username, t.created_at, t.last_used_at, t.active"
            " FROM api_tokens t JOIN users u ON u.id=t.user_id ORDER BY t.id DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def revoke_api_token(token_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute("UPDATE api_tokens SET active=0 WHERE id=?", (token_id,))
        conn.commit()
        return cur.rowcount > 0


def user_from_api_token(raw: str) -> Optional[Dict[str, Any]]:
    if not raw:
        return None
    import hashlib
    token_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    with connect() as conn:
        row = conn.execute(
            "SELECT t.id AS token_id, u.id, u.username, u.role, u.active, u.created_at"
            " FROM api_tokens t JOIN users u ON u.id=t.user_id"
            " WHERE t.token_hash=? AND t.active=1",
            (token_hash,),
        ).fetchone()
        if not row or not row["active"]:
            return None
        conn.execute("UPDATE api_tokens SET last_used_at=? WHERE id=?", (now_iso(), row["token_id"]))
        conn.commit()
        return {"id": row["id"], "username": row["username"], "role": row["role"], "created_at": row["created_at"]}


def mark_item_deleted(item_id: int) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM job_items WHERE id=?", (item_id,)).fetchone()
        if not row:
            return None
        conn.execute(
            "UPDATE job_items SET status='deleted', image_path='', error='', review_status='unreviewed' WHERE id=?",
            (item_id,),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM job_items WHERE id=?", (item_id,)).fetchone()
        return dict(updated) if updated else None


def list_projects() -> List[Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT p.*, (SELECT COUNT(*) FROM jobs j WHERE j.project_id=p.id) AS job_count"
            " FROM projects p ORDER BY p.id"
        ).fetchall()
        return [dict(r) for r in rows]


def get_project(pid: int) -> Optional[sqlite3.Row]:
    with connect() as conn:
        return conn.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()


def create_project(name: str, description: str, user_id: Optional[int]) -> Dict[str, Any]:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO projects(name, description, created_by, created_at) VALUES(?,?,?,?)",
            (name.strip(), description.strip(), user_id, now_iso()),
        )
        conn.commit()
        return dict(conn.execute("SELECT * FROM projects WHERE id=?", (cur.lastrowid,)).fetchone())


def job_summary(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    try:
        p = json.loads(d.get("payload_json") or "{}")
        for k in ("model", "model_requested", "model_family", "character_name", "lora_name", "lora_strength", "lora_source", "width", "height", "steps", "cfg", "sampler_name", "scheduler", "hires_fix", "expand_prompt", "seed_mode"):
            if k in p:
                d[k] = p[k]
        d["prompt_count"] = d.get("total", 0)
    except Exception:
        pass
    d.pop("payload_json", None)
    return d


def list_jobs(limit: int = 100, project_id: Optional[int] = None) -> List[Dict[str, Any]]:
    with connect() as conn:
        if project_id:
            rows = conn.execute(
                "SELECT j.*, p.name AS project_name FROM jobs j LEFT JOIN projects p ON p.id=j.project_id"
                " WHERE j.project_id=? ORDER BY j.id DESC LIMIT ?", (project_id, limit)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT j.*, p.name AS project_name FROM jobs j LEFT JOIN projects p ON p.id=j.project_id"
                " ORDER BY j.id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [job_summary(r) for r in rows]


def get_job(job_id: int) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        row = conn.execute(
            "SELECT j.*, p.name AS project_name FROM jobs j LEFT JOIN projects p ON p.id=j.project_id WHERE j.id=?",
            (job_id,),
        ).fetchone()
        if not row:
            return None
        d = job_summary(row)
        d["items"] = [dict(r) for r in conn.execute("SELECT * FROM job_items WHERE job_id=? ORDER BY idx", (job_id,)).fetchall()]
        return d


def get_dashboard() -> Dict[str, Any]:
    with connect() as conn:
        jobs = int(conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0])
        running = int(conn.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('queued','running')").fetchone()[0])
        images = int(conn.execute("SELECT COUNT(*) FROM job_items WHERE status='done'").fetchone()[0])
        projects = int(conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0])
        recent = [job_summary(r) for r in conn.execute("SELECT * FROM jobs ORDER BY id DESC LIMIT 8").fetchall()]
    return {"projects": projects, "jobs": jobs, "active_jobs": running, "images": images, "recent_jobs": recent}
