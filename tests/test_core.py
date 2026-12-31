# -*- coding: utf-8 -*-
import os
import json
import tempfile
import unittest

# Must be set before importing app.config.
os.environ.setdefault("STUDIO_DATA_DIR", tempfile.mkdtemp(prefix="anime-studio-test-"))
os.environ.setdefault("STUDIO_COMFYUI_URL", "http://127.0.0.1:8188")

from app import agent, auth, character_analysis, comfy, db, jobs, rag


class TestStudioCore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()

    def test_password_roundtrip(self):
        h = auth.hash_password("studio-demo-123")
        self.assertTrue(auth.verify_password("studio-demo-123", h))
        self.assertFalse(auth.verify_password("wrong", h))
        self.assertNotIn("studio-demo-123", h)

    def test_checkpoint_family_and_auto(self):
        self.assertEqual(comfy.classify_checkpoint("waiIllustriousSDXL_v160.safetensors"), "Illustrious")
        self.assertEqual(comfy.classify_checkpoint("anima-base-v1.0.safetensors"), "Anima")
        self.assertEqual(comfy.classify_checkpoint("v1-5-pruned-emaonly.safetensors"), "SD1.5")
        self.assertEqual(comfy.classify_checkpoint("some-sdxl-model.safetensors"), "SDXL")
        self.assertEqual(comfy.auto_checkpoint([{"name": "NoobAI.safetensors"}, {"name": "wai.safetensors"}]), "wai.safetensors")
        self.assertEqual(comfy.auto_checkpoint([{"name": "v1-5.safetensors"}]), "v1-5.safetensors")

    def test_generation_inputs_contract(self):
        inputs = jobs.build_inputs("测试提示词", 123, {"model": "auto", "width": 1216, "height": 832, "steps": 30, "cfg": 5.5})
        self.assertEqual(inputs["idea"], "测试提示词")
        self.assertEqual(inputs["checkpoint"], "auto")
        self.assertEqual(inputs["width"], 1216)
        self.assertEqual(inputs["height"], 832)
        self.assertEqual(inputs["seed"], 123)
        self.assertTrue(inputs["hires_fix"])
        self.assertEqual(set(inputs), {
            "idea", "style_preset", "checkpoint", "lora_name", "lora_strength", "seed",
            "width", "height", "steps", "cfg", "sampler_name", "scheduler",
            "hires_fix", "hires_scale", "hires_denoise",
        })

    def test_create_job_and_items(self):
        user = db.create_user("tester_" + os.urandom(3).hex(), auth.hash_password("abcdef"), "artist")
        with db.connect() as conn:
            row = conn.execute("SELECT id FROM projects LIMIT 1").fetchone()
            pid = int(row["id"])
        jid = jobs.create_job(pid, "单测任务", ["a", "b"], {"model": "auto", "seed_mode": "fixed", "base_seed": 100}, user)
        job = db.get_job(jid)
        self.assertEqual(job["total"], 2)
        self.assertEqual([i["seed"] for i in job["items"]], [100, 101])
        self.assertEqual(job["status"], "queued")

    def test_role_guards(self):
        self.assertEqual(auth.ROLES, ("admin", "artist", "viewer"))

    def test_user_active_and_password_update(self):
        u = db.create_user("active_" + os.urandom(3).hex(), auth.hash_password("abcdef"), "viewer")
        self.assertTrue(db.update_user(u["id"], role="artist", active=False, password_hash=auth.hash_password("newpass1")))
        row = db.get_user(u["id"])
        self.assertEqual(row["role"], "artist")
        self.assertEqual(row["active"], 0)
        self.assertTrue(auth.verify_password("newpass1", row["password_hash"]))

    def test_character_crud(self):
        name = "crud_" + os.urandom(3).hex()
        with db.connect() as conn:
            cur = conn.execute(
                "INSERT INTO character_cards(name, aliases, prompt, lora, lora_strength, created_at) VALUES(?,?,?,?,?,?)",
                (name, "alias", "identity tags", "none", 0.8, db.now_iso()),
            )
            cid = cur.lastrowid
            conn.commit()
        updated = db.update_character(cid, {"aliases": "alias2", "base_family": "Illustrious"})
        self.assertEqual(updated["aliases"], "alias2")
        self.assertEqual(updated["base_family"], "Illustrious")
        self.assertTrue(db.delete_character(cid))
        self.assertIsNone(db.update_character(cid, {"name": name}))

    def test_item_retry_and_review(self):
        user = db.create_user("retry_" + os.urandom(3).hex(), auth.hash_password("abcdef"), "artist")
        with db.connect() as conn:
            pid = int(conn.execute("SELECT id FROM projects LIMIT 1").fetchone()[0])
        jid = jobs.create_job(pid, "失败重试", ["p1"], {"model": "auto"}, user)
        with db.connect() as conn:
            conn.execute("UPDATE job_items SET status='failed', error='boom' WHERE job_id=? AND idx=0", (jid,))
            conn.execute("UPDATE jobs SET status='completed_with_errors', failed=1 WHERE id=?", (jid,))
            item = conn.execute("SELECT id FROM job_items WHERE job_id=? AND idx=0", (jid,)).fetchone()
            conn.commit()
        self.assertTrue(jobs.retry_item(jid, 0, user))
        job = db.get_job(jid)
        self.assertEqual(job["status"], "queued")
        self.assertEqual(job["items"][0]["status"], "pending")
        self.assertEqual(db.set_review_status(item["id"], "approved")["review_status"], "approved")

    def test_job_resolution_and_seed_override(self):
        user = db.create_user("seed_" + os.urandom(3).hex(), auth.hash_password("abcdef"), "artist")
        with db.connect() as conn:
            pid = int(conn.execute("SELECT id FROM projects LIMIT 1").fetchone()[0])
        jid = jobs.create_job(pid, "独立种子", ["p1", "p2"], {"model": "wai.safetensors"}, user, seeds=[7, 9])
        job = db.get_job(jid)
        self.assertEqual([i["seed"] for i in job["items"]], [7, 9])

    def test_delete_helpers(self):
        u = db.create_user("del_" + os.urandom(3).hex(), auth.hash_password("abcdef"), "artist")
        with db.connect() as conn:
            pid = int(conn.execute("SELECT id FROM projects LIMIT 1").fetchone()[0])
        ds = db.create_dataset("del-ds", "character", "s", "ohwx", "", "", u["id"])
        img = db.add_dataset_image(ds["id"], "a.png")
        self.assertIsNotNone(db.delete_dataset_image(img["id"]))
        self.assertTrue(db.delete_dataset(ds["id"]))
        jid = jobs.create_job(pid, "to-delete", ["p"], {"model": "auto"}, u)
        item = db.get_job(jid)["items"][0]
        self.assertEqual(db.mark_item_deleted(item["id"])["status"], "deleted")
        self.assertEqual(db.get_job(jid)["items"][0]["status"], "deleted")
        self.assertTrue(db.delete_job(jid))
        self.assertTrue(db.delete_user(u["id"]))

    def test_rag_chunk_retrieve_and_delete(self):
        doc = rag.add_document("测试知识文档", "角色一致性依赖触发词、LoRA 强度和固定种子。樱花场景需要柔光与逆光。", "test")
        self.assertGreaterEqual(doc["chunk_count"], 1)
        result = rag.retrieve("角色一致性 触发词 LoRA", top_k=3)
        self.assertEqual(result["mode"], rag.RETRIEVAL_MODE)
        self.assertTrue(result["hits"])
        self.assertTrue(any(h["doc_id"] == doc["id"] for h in result["hits"]))
        self.assertTrue(db.delete_knowledge_doc(doc["id"]))

    def test_agent_parse_action(self):
        a = agent.parse_action('```json\n{"thought":"查知识","action":"search_knowledge","args":{"query":"樱花"}}\n```')
        self.assertEqual(a["action"], "search_knowledge")
        self.assertEqual(a["args"]["query"], "樱花")
        self.assertIsNone(agent.parse_action("not json"))

    def test_repeat_job_and_api_token(self):
        u = db.create_user("rep_" + os.urandom(3).hex(), auth.hash_password("abcdef"), "admin")
        with db.connect() as conn:
            pid = int(conn.execute("SELECT id FROM projects LIMIT 1").fetchone()[0])
        jid = jobs.create_job(pid, "repeat", ["p1", "p2"], {"model": "auto", "seed_mode": "fixed", "base_seed": 10}, u, repeat=3)
        job = db.get_job(jid)
        self.assertEqual(job["total"], 6)
        self.assertEqual([i["prompt"] for i in job["items"]], ["p1"] * 3 + ["p2"] * 3)
        self.assertEqual(len({i["seed"] for i in job["items"]}), 6)
        tok = db.create_api_token("unit", u["id"])
        self.assertTrue(tok["token"].startswith("st_"))
        self.assertEqual(db.user_from_api_token(tok["token"])["id"], u["id"])
        self.assertTrue(db.revoke_api_token(tok["id"]))
        self.assertIsNone(db.user_from_api_token(tok["token"]))

    def test_invalid_sampler_falls_back_to_local_options(self):
        u = db.create_user("samp_" + os.urandom(3).hex(), auth.hash_password("abcdef"), "admin")
        p = db.create_project("sampler test", "", u["id"])
        jid = jobs.create_job(p["id"], "sampler", ["test"], {
            "model": "auto", "sampler_name": "no_such_sampler", "scheduler": "no_such_scheduler",
            "seed_mode": "random",
        }, u)
        job = db.get_job(jid)
        with db.connect() as conn:
            payload = json.loads(conn.execute("SELECT payload_json FROM jobs WHERE id=?", (jid,)).fetchone()[0])
        self.assertNotEqual(payload["sampler_name"], "no_such_sampler")
        self.assertNotEqual(payload["scheduler"], "no_such_scheduler")
        self.assertTrue(payload["sampler_name"])
        self.assertTrue(payload["scheduler"])
        db.delete_job(jid)
        with db.connect() as conn:
            conn.execute("DELETE FROM projects WHERE id=?", (p["id"],))
            conn.commit()

    def test_character_analysis_and_upsert(self):
        md = {"ss_tag_frequency": json.dumps({
            "10_hero": {"hero (series)": 8, "silver hair": 7, "red scarf": 5, "masterpiece": 2}
        })}
        sections = character_analysis.parse_tag_frequency(md)
        self.assertIn("hero (series)", sections["10_hero"])
        self.assertEqual(character_analysis._clean_name("my_hero_v3.safetensors"), "my hero")
        card = {"name": "ZZ_An_Test", "aliases": "zz", "prompt": "hero (series), silver hair",
                "negative": "", "lora": "none", "lora_strength": 0.8, "base_family": "Anima"}
        self.assertEqual(db.upsert_character(card, overwrite=False), "created")
        self.assertEqual(db.upsert_character(card, overwrite=False), "skipped")
        card["lora_strength"] = 0.9
        self.assertEqual(db.upsert_character(card, overwrite=True), "updated")
        with db.connect() as conn:
            rid = conn.execute("SELECT id FROM character_cards WHERE name=?", ("ZZ_An_Test",)).fetchone()["id"]
        self.assertEqual(db.get_character(rid)["lora_strength"], 0.9)
        db.delete_character(rid)

    def test_dataset_character_analysis(self):
        ds = db.create_dataset("ZZ analysis ds", "character", "测试角色", "ohwx_zz", "anima-base-v1.0.safetensors", "", None)
        img = db.add_dataset_image(ds["id"], "zz.png")
        db.update_dataset_image(img["id"], "ohwx_zz, 1girl, silver hair, red scarf", "manual")
        result = character_analysis.analyze_dataset(ds["id"])
        self.assertEqual(result["candidate"]["base_family"], "Anima")
        self.assertIn("ohwx_zz", result["candidate"]["prompt"])
        self.assertIn("silver hair", result["candidate"]["prompt"])
        db.delete_dataset(ds["id"])


if __name__ == "__main__":
    unittest.main()
