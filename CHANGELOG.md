# Changelog

## 1.6.1 - 2026-12-31

- LoRA `anima_wuwa_characters_v1.safetensors` added under `loras/` via Git LFS; direct download link in README.
- README and BEFORE_DOWNLOAD rewritten shorter, removed repetitive caveats.

## 1.6.0 - 2026-12-31

- Distribution changed to code-only GitHub repo + README download links:
  - model weights are NOT committed, NOT attached to the repo, and NOT packaged in the clean zip
  - README lists official Anima model download links and exact `ComfyUI/models/...` target folders
  - removed model bundle/split-archive packaging (`package_models.ps1`, `bundle/`, dist model parts) from this repository flow
  - the Anima LoRA is added separately under `loras/` (Git LFS)
- `BEFORE_DOWNLOAD.md` updated: no bundled weights; users download models themselves before/after installing

## 1.5.2 - 2026-12-31

- Demo release packaging:
  - clean code archive remains model-free (`-clean.zip`)
  - optional Anima demo model bundle: `bundle/models/` + `bundle/manifest.json`, archived with 7z split volumes (`-mx=0`, 1900 MB parts) for GitHub Release
  - added `package_models.ps1` to reproduce the model bundle from local ComfyUI (Anima set only; WAI and other LoRAs excluded)
- Final audit: 14 tests, syntax check, secret scan, install.ps1 parse/overwrite temp test, pipeline self-check.

## 1.5.1 - 2026-12-31

- Dataset page: added "打开图片文件夹" / "打开训练文件夹" buttons that open the dataset's actual local folders in Windows Explorer via `POST /api/datasets/{id}/open-folder`.
- Dataset page: added "选择图片文件夹" (`webkitdirectory`) to import all images from a chosen local folder in one go.
- Verified dataset card/打开 loads the detail panel (dataset #1 currently has 0 images, so the detail is an empty upload state); both folder-open endpoints return the real local paths.

## 1.5.0 - 2026-12-31

- Runtime self-check:
  - `GET /api/runtime/selfcheck` checks ComfyUI, samplers, schedulers, checkpoints, LoRAs, Anima UNET/CLIP/VAE, WD14; Models page has "运行环境自检".
  - Workbench sampler/scheduler dropdowns are populated from local ComfyUI `KSampler` options (45 samplers / 9 schedulers here); invalid values are sanitized to local defaults on job creation.
  - `GET /api/datasets/{id}/train/selfcheck` + dataset page button checks trainer, GPU, base model, dataset, output dir, disk, CLIP tokenizer.
- LoRA datasets UI:
  - dataset overview cards with cover image/counts; first dataset auto-opened
  - provider selector for AI annotation: auto / WD14 / vision API / template
  - dataset image lightbox; AI auto-caption all uses the selected provider
- LoRA training fix (plugin `training_helper.py`):
  - SDXL/Illustrious training stages images+captions into repeat-prefixed `train_data/<N>_<slug>/`
  - creates local CLIP tokenizer cache from ComfyUI `comfy/sd1_tokenizer`, forces `model_max_length=77`, passes `--tokenizer_cache_dir`
  - training self-check adds CLIP tokenizer check
  - real SDXL training smoke test completed: 21 steps, saved 85 MB LoRA (`ss_steps=21`), ran with 512 resolution + `--fp8_base` on 8GB GPU; evidence in `test_outputs/train_smoke_evidence/` (not packaged). Anima trainer path was only prepared/self-checked, not run end-to-end.
- Installer / distribution:
  - `install.ps1` handles `bundle/models/`: prints target + overwrite list, requires YES / `-AcceptModelOverwrite`, supports `-SkipModels`, copies to ComfyUI `models/...` and overwrites same-name files
  - `BEFORE_DOWNLOAD.md` states bundled assets, overwrite behavior, dependency installation, and what is never touched
  - `.gitignore` ignores `bundle/`

## 1.4.0 - 2026-12-31

- Model / LoRA selection now uses the OS file explorer:
  - "从电脑选择底模…" / "从电脑选择 LoRA…" opens a file input; selected file is streamed to `POST /api/models/import` and saved into ComfyUI `models/checkpoints` or `models/loras` (filename is made unique if needed); the imported model is selected automatically.
  - removed the plain-text "手动输入…" inputs; local ComfyUI detection stays as the default list.
- Removed the duplicate "提示词工作台" card from AI Settings; AI Settings now only has LLM API settings + Prompt Coach. Prompt expansion remains in the main Workbench.
- Tested import endpoint (dummy LoRA uploaded, selected in UI, removed afterwards) and invalid extension rejection.

## 1.3.1 - 2026-12-31

- Removed machine-specific character examples from UI/docs/seed docs (no hardcoded 秧秧/yangyang in placeholders or curl examples; generic cherry-blossom examples instead).
- Workbench checkpoint and LoRA selectors now offer manual input:
  - local ComfyUI scan remains the default source (auto / detected names)
  - "手动输入…" reveals a filename input for both checkpoint and LoRA
  - backend accepts explicit checkpoint names outside the scan (ComfyUI validates at generation time)
- Character cards show "未安装" when the referenced LoRA is not present in the local ComfyUI LoRA list; auto LoRA assignment already requires local availability.
- Agent system prompt only uses inspect_workspace local names or names explicitly supplied by the user.

## 1.3.0 - 2026-12-31

- Restructured navigation into groups: 创作 / 资产 / 智能 / 系统; removed standalone AI Agent and API pages from the sidebar.
- Unified workbench: 工作台 has two tabs — 手动创作 and AI 自动化.
  - AI automation runs inside 工作台 and can operate the project: inspect_workspace, list_jobs, get_job_status, create_job, cancel_job, retry_job, create_project, add_knowledge, expand_prompt, search_knowledge, finish.
  - "允许 AI 直接操作项目" checkbox (default on); when off the agent drops back to draft-only mode.
  - created jobs show a "查看任务 #id" button; trace/history remains.
- Knowledge page simplified to document management (list/add/delete); removed retrieval-test/eval/reindex debug UI from the product page.
- Agent tested with local mock: 5-step run (inspect → create_job → get_job_status → cancel_job → finish), real job #14 created and canceled; no-execute attempt blocked.

## 1.2.0 - 2026-12-31

- Image viewer / lightbox for Gallery and Job detail: click any thumbnail to view full image, caption, project/job/seed, prev/next, download, Esc/arrow keys.
- Batch workbench: added "每行生成次数" (1–8), total count guard (prompts × repeat ≤ 30); jobs.create_job repeats each prompt with distinct seeds.
- Compact UI: knowledge results/eval in fixed-height scroll boxes (no long page push), removed repeated explanatory paragraphs on Models/Knowledge/AI/Agent/Dashboard; shorter labels.
- API automation:
  - API tokens table + admin endpoints GET/POST/DELETE `/api/tokens`; raw token shown once, stored as SHA-256 hash
  - Bearer / `X-API-Key` authentication works across Studio endpoints with user role permissions
  - `/api/jobs` accepts `repeat`; `GET /api/jobs/{id}` adds `image_url`
  - new "API" page with token management and curl examples; `scripts/automation_example.py`
- Tests expanded to 13 (repeat job + API token lifecycle).

## 1.0.1 - 2026-12-31

- Added Chinese/English UI switch (`English` / `中文`) in the sidebar and auth page.
  - language choice persisted in localStorage (`studio_lang`)
  - dynamic navigation/title/subtitle, buttons, labels, options, placeholders, status badges and key knowledge/AI/Agent labels translated
  - `<meta name="google" content="notranslate">` and `translate="no"` prevent Edge/browser auto-translation from overwriting the UI
  - user data (prompts, model names, character names, generated captions, chat output) is intentionally left as-is

## 1.0.0 - 2026-12-31

- Upgraded RAG to a real vector database + Chinese embedding:
  - optional ChromaDB persistent store (`data/chroma`, collection `knowledge_bge_small_zh_v1`)
  - BGE-small-zh-v1.5 local embedding (512 dim, query instruction prefix) via transformers/torch
  - hybrid retrieval: BM25 + Chroma dense cosine (0.45/0.55), automatic fallback to BM25 + hashed n-gram vectors when vector deps/model are missing
  - knowledge API exposes vector status; `/api/knowledge/evaluate` runs a 10-question in-project retrieval evaluation; `/api/knowledge/reindex` rebuilds the collection
  - docs/UI updated; knowledge page shows Chroma/BGE status, evaluation button, reindex button
- Packaging/install:
  - `requirements.txt` includes chromadb; new `requirements-vector.txt` for transformers/torch
  - `install.ps1 -InstallVector` installs vector extras and downloads BGE model via `scripts/download_embedding.py`
  - clean package excludes `.deps-vector`, embedding model and all data; vector index rebuilds from SQLite + downloaded model
- Real DeepSeek verification (today): RAG expansion with BGE+Chroma returned citations; 10-question eval Recall@3=1.0 / MRR=1.0 (small curated set, not a held-out benchmark); real Agent→ComfyUI job completed 2/2.

## 0.9.0 - 2026-12-31

- Added RAG knowledge base:
  - `knowledge_docs` / `knowledge_chunks` tables; seed prompt/character/LoRA reference docs
  - chunking (420 chars / 60 overlap), English-tag + Chinese-bigram tokenizer, BM25 + 512-dim hashed n-gram vector hybrid retrieval
  - `/api/knowledge` documents (list/add/delete), `/api/knowledge/search`
  - prompt expansion can use RAG (`use_rag`) and returns source citations; AI worker uses RAG by default; "知识库" UI for docs, upload and search tests
- Added bounded AI Agent workflow:
  - `agent_runs` table; tools `search_knowledge`, `inspect_workspace`, `expand_prompt`, `propose_job`, `finish`
  - ReAct-style JSON loop (max 6 steps), trace persisted; agent only drafts jobs; human must confirm `/api/agent/runs/{id}/enqueue`
  - `/api/agent/run`, `/api/agent/runs`, run get/delete/enqueue; new "AI Agent" UI with goal, project, trace, draft preview and enqueue button
- Added `docs/RAG_AGENT.md`; tests expanded for RAG and agent action parsing.

## 0.8.0 - 2026-12-31

- Added `install.ps1` for automatic integration:
  - detects existing ComfyUI from arguments/env/common paths/portable layouts; never overwrites existing ComfyUI/models/other custom nodes
  - optional `-DownloadComfyUI` downloads official Windows Portable release when ComfyUI is absent (requires 7-Zip)
  - installs plugin into `custom_nodes` only when missing; `-UpdatePlugin` for explicit updates
  - creates a Studio-local `.venv`, installs requirements, writes `.studio.json`
- Rewrote `start.ps1`: reads `.studio.json`, auto-detects ComfyUI/Python/plugin, auto-starts ComfyUI if not running, and starts Studio.
- Added `package.ps1` clean release zip: excludes local `data/` history, accounts, outputs, datasets, backups, AI key config, `.deps`, `.venv`, logs and plugin `webui_outputs`; keeps local data untouched.
- Added vendor plugin copy inside release package; installer picks it up when no sibling plugin exists.

## 0.7.0 - 2026-12-31

- Workbench automation for prompts:
  - 「✨ AI 优化并补充提示词」button: batch-expands current prompts inline, replaces successful lines, keeps failures, and switches expansion mode to `none` to avoid double LLM calls
  - default prompt-processing mode becomes `ai` when an LLM is configured (persisted per browser in localStorage; falls back to plugin-local when unconfigured)
  - style quick-append presets (赛璐璐/厚涂/赛博朋克/柔和逆光) for repetitive supplementary words
  - AI mode runs in the job worker before ComfyUI submission and records `ai_expansion` in metadata
- Fixed async view-render race when switching pages quickly; stale renders are now ignored.

## 0.6.0 - 2026-12-31

- Added AI prompt integration (OpenAI-compatible API):
  - admin AI settings (Base URL / API Key / model / temperature / max_tokens), stored locally in `data/ai_config.json`; env fallback `STUDIO_LLM_*`; key never returned by the API
  - LangChain chain `ChatPromptTemplate | ChatOpenAI | StrOutputParser` for prompt expansion and prompt coach chat; raw OpenAI-compatible fallback when LangChain is unavailable
  - `/api/ai/settings`, `/api/ai/test`, `/api/ai/expand`, `/api/ai/expand-batch`, `/api/ai/chat`
  - new "AI 提示词" view: settings, prompt workshop, batch expansion, prompt coach, LangChain learning notes
  - dashboard "提示词处理" select now supports none / plugin-local / AI expansion; AI mode runs in the job worker and records `ai_expansion` in item metadata
- Added `docs/LANGCHAIN_PROMPTS.md` for learning; optional local deps in `.deps/`

## 0.5.1 - 2026-12-31

- Dataset upload now supports real drag-and-drop on the detail page:
  - `#ds-dropzone` highlights on dragenter/dragover, accepts multiple image files on drop, and supports keyboard focus/Enter
  - sequential upload progress (current file, progress bar, success/failure summary)
  - file picker still available; accepts PNG/JPG/JPEG/WEBP
- Browser E2E verified with headless Edge over CDP: login → LoRA 数据 → create dataset → synthetic drag/drop of a JPEG → WD14 auto-caption → validate → plan → prepare → delete image → delete dataset (all passed).

## 0.5.0 - 2026-12-31

- Added delete flows across the Studio API and UI:
  - project rename/delete (blocks deleting projects that still have jobs; keeps at least one project)
  - job delete (cancels active jobs, removes DB rows and output files)
  - gallery image delete (soft-deletes the item, removes image + metadata files)
  - dataset delete and per-image delete (removes DB rows, image, caption `.txt`, and training folder)
  - admin user delete (protects self and the last active admin)
- Added unit coverage for delete helpers.

## 0.4.0 - 2026-12-31

- Added a LoRA dataset annotation and training workspace:
  - datasets table + image uploads under `data/datasets/ds_<id>/images`
  - captions stored in DB and as `.txt` next to each image
  - automatic captioning via ComfyUI plugin `/cdp/caption` (WD14 local; optional vision providers)
  - per-image caption edit, caption-all, dataset validation
  - training plan / prepare / start / status proxied to the plugin's `/cdp/lora/*` APIs
  - frontend view: LoRA 数据
- Added tests coverage remains at 9 unit tests; dataset API flow needs live ComfyUI/plugin for captioning/prepare.

## 0.3.0 - 2026-12-31

- Character library expanded to 56 Wuthering Waves cards from `anima_wuwa_characters_v1` metadata tags; Studio sync button + startup import of missing cards.
- Job creation now resolves character cards to LoRA + strength (`lora_source=character-card`) and records character/model family.
- Added `scripts/backup.py` (SQLite backup + outputs zip) and `scripts/restore.py` (safe restore requiring --force).
- Optional local safetensors metadata reads via `COMFYUI_ROOT`; README updated with backup/restore and current boundaries.

## 0.2.0 - 2026-12-31

- Auto model is resolved to an actual local checkpoint at job creation and stored in job metadata (`model`, `model_requested`, `model_family`).
- Per-item retry: `POST /api/jobs/{job_id}/items/{idx}/retry`; UI button on failed/canceled items.
- CSV/TXT import in the dashboard; optional per-row seed (`seed,prompt`) passed through `seeds`.
- Gallery review workflow: `unreviewed / approved / rejected`, filter and buttons.
- Account management: admin can change role, enable/disable, reset password; users can change their own password.
- Character card CRUD API and admin delete button.
- Optional local safetensors metadata read when `COMFYUI_ROOT` is set.
- Tests expanded from 5 to 9 unit tests; live API/E2E verification for account states, review, character CRUD, auto-model resolution and per-item seeds.
- Fixed the frontend gallery project filter rewrite.

## 0.1.0 - 2026-12-30

- Initial local Anime Studio WebUI MVP: FastAPI + SQLite + static frontend.
- Local accounts (admin/artist/viewer), projects, batch queue, single worker, retry/cancel, ZIP export, gallery, character cards seeded from the plugin, model scan, audit log, per-job local prompt expansion option.
- Verified with a real 2-prompt batch (94.3s), exported ZIP and browser login/dashboard smoke test.
