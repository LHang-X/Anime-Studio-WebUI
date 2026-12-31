# -*- coding: utf-8 -*-
"""Build character cards from a local LoRA file or a caption dataset."""
import json
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import config, db

QUALITY_TAGS = {
    "masterpiece", "best quality", "high quality", "highres", "absurdres", "low quality",
    "worst quality", "normal quality", "lowres", "signature", "watermark", "text", "error",
    "missing fingers", "extra digit", "fewer digits", "cropped", "jpeg artifacts", "blurry",
    "username", "artist name", "patreon username", "web address", "logo", "bad anatomy",
    "bad hands", "bad proportions", "gross proportions", "duplicate", "mutated", "malformed limbs",
    "extra limbs", "extra arms", "extra legs", "fused fingers", "too many fingers", "long neck",
}
DEFAULT_NEGATIVE = "worst quality, low quality, blurry, jpeg artifacts, sepia"


def _clean_name(text: str) -> str:
    s = re.sub(r"\.(safetensors|ckpt|pt|bin)$", "", os.path.basename(str(text or "")), flags=re.I)
    s = re.sub(r"(?i)[-_ ]v\d+(?:\D.*)?$", "", s)
    s = re.sub(r"[_\-]+", " ", s).strip()
    return s or "未命名角色"


def _split_tags(text: str) -> List[str]:
    out = []
    for part in re.split(r"[,，。.;；\n]+", str(text or "")):
        tag = re.sub(r"\s+", " ", part).strip().lower()
        if tag:
            out.append(tag)
    return out


def _json_dict(value: Any) -> Dict[str, Any]:
    if isinstance(value, dict):
        return value
    try:
        data = json.loads(str(value or ""))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def parse_tag_frequency(metadata: Dict[str, Any]) -> Dict[str, Counter]:
    """Return tag counts, grouped by section when the LoRA has tag-frequency metadata."""
    raw = metadata.get("ss_tag_frequency") or metadata.get("ss_tag_frequency".lower())
    data = _json_dict(raw)
    sections: Dict[str, Counter] = {}
    for section, tags in data.items():
        counter: Counter = Counter()
        if isinstance(tags, dict):
            for tag, count in tags.items():
                name = str(tag).strip().lower()
                if name:
                    try:
                        counter[name] += int(count)
                    except Exception:
                        counter[name] += 1
        elif isinstance(tags, list):
            counter.update(str(t).strip().lower() for t in tags if str(t).strip())
        if counter:
            sections[str(section)] = counter
    return sections


def _top_tags(counts: Counter, limit: int = 18) -> List[str]:
    return [tag for tag, _ in counts.most_common() if tag not in QUALITY_TAGS][:limit]


def _trigger_candidates(metadata: Dict[str, Any], tags: List[str]) -> List[str]:
    found: List[str] = []

    def add(value: Any):
        for part in re.split(r"[,，\n]+", str(value or "")):
            token = part.strip()
            if token and token.lower() not in {x.lower() for x in found}:
                found.append(token)

    for key in ("ss_trigger_words", "modelspec.trigger_phrase", "trigger_words"):
        if metadata.get(key):
            add(metadata[key])
    for tag in tags:
        if "(" in tag and ")" in tag:
            add(tag)
    comment = str(metadata.get("ss_training_comment") or "")
    for match in re.findall(r"trigger(?:s| word| words)?\s*[:：]\s*([^;\n]+)", comment, flags=re.I):
        add(match)
    return found[:8]


def _strength_from_metadata(metadata: Dict[str, Any]) -> float:
    comment = str(metadata.get("ss_training_comment") or "")
    m = re.search(r"strength\s*[:：=]?\s*([0-9]+(?:\.[0-9]+)?)", comment, flags=re.I)
    if m:
        try:
            return max(0.1, min(1.5, float(m.group(1))))
        except Exception:
            pass
    return 0.8


def _family_from_metadata(metadata: Dict[str, Any]) -> str:
    text = " ".join(str(v) for k, v in metadata.items() if k in (
        "ss_base_model_version", "modelspec.architecture", "ss_sd_model_name", "modelspec.description"
    )).lower()
    if "anima" in text:
        return "Anima"
    if "illustrious" in text:
        return "Illustrious"
    if "sdxl" in text or "sd_xl" in text:
        return "SDXL"
    if "sd1.5" in text or "sd15" in text or "v1-5" in text:
        return "SD1.5"
    if "sd3" in text:
        return "SD3"
    return ""


def _card(name: str, aliases: List[str], prompt: str, metadata: Dict[str, Any],
          lora_name: str, source: str) -> Dict[str, Any]:
    clean_aliases = []
    seen = {name.lower()}
    for a in aliases:
        a = str(a or "").strip()
        if a and a.lower() not in seen:
            seen.add(a.lower())
            clean_aliases.append(a)
    return {
        "name": name.strip()[:60],
        "aliases": ", ".join(clean_aliases),
        "prompt": prompt.strip(),
        "negative": DEFAULT_NEGATIVE,
        "lora": lora_name,
        "lora_strength": _strength_from_metadata(metadata),
        "base_family": _family_from_metadata(metadata),
        "source": source,
    }


def _read_lora_metadata(lora_name: str) -> Dict[str, Any]:
    safe = os.path.basename(str(lora_name or ""))
    if not safe or not re.search(r"\.(safetensors|ckpt|pt|bin)$", safe, flags=re.I):
        raise ValueError("LoRA 文件名无效")
    if not config.COMFYUI_ROOT:
        raise ValueError("未找到 ComfyUI 目录，无法读取 LoRA 元数据")
    path = (config.COMFYUI_ROOT / "models" / "loras" / safe).resolve()
    if not str(path).startswith(str((config.COMFYUI_ROOT / "models" / "loras").resolve())):
        raise ValueError("LoRA 路径无效")
    if not path.is_file():
        raise ValueError("本机没有这个 LoRA 文件：" + safe)
    try:
        from safetensors import safe_open
        with safe_open(str(path), framework="pt") as fh:
            md = fh.metadata() or {}
        return {str(k): v for k, v in md.items()}
    except Exception as exc:
        raise ValueError("读取 LoRA 元数据失败：" + str(exc))


def _normalize_family(value: Any) -> str:
    low = str(value or "").lower()
    if "anima" in low:
        return "Anima"
    if "illustrious" in low:
        return "Illustrious"
    if "sdxl" in low:
        return "SDXL"
    if "sd1.5" in low or "sd15" in low:
        return "SD1.5"
    return str(value or "").strip()


def _registry_cards(lora_name: str, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Use characters.json entries that point at this LoRA file."""
    path = config.PLUGIN_CHARACTERS
    if not path or not Path(path).is_file():
        return []
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return []
    cards = []
    for key, entry in (data or {}).items():
        if not isinstance(entry, dict) or entry.get("lora") != lora_name:
            continue
        aliases = entry.get("aliases") or []
        if isinstance(aliases, str):
            aliases = [x.strip() for x in aliases.split(",") if x.strip()]
        card = {
            "name": str(entry.get("name") or key)[:60],
            "aliases": ", ".join(str(x) for x in aliases if x),
            "prompt": str(entry.get("prompt") or ""),
            "negative": str(entry.get("negative") or DEFAULT_NEGATIVE),
            "lora": lora_name,
            "lora_strength": float(entry.get("lora_strength") or 0.8),
            "base_family": _normalize_family(entry.get("base_family")) or _family_from_metadata(metadata),
            "source": "plugin-registry",
        }
        if card["name"]:
            cards.append(card)
    return cards


def analyze_lora(lora_name: str) -> Dict[str, Any]:
    metadata = _read_lora_metadata(lora_name)
    sections = parse_tag_frequency(metadata)
    all_counts: Counter = Counter()
    for counter in sections.values():
        all_counts.update(counter)
    tags = _top_tags(all_counts)
    triggers = _trigger_candidates(metadata, tags)
    title = str(metadata.get("modelspec.title") or metadata.get("ss_output_name") or "").strip()
    title_clean = _clean_name(title) if title else ""
    if not title_clean or re.search(r"stable diffusion|base lora|^lora$|unknown", title_clean, flags=re.I):
        name = _clean_name(os.path.basename(lora_name))
    else:
        name = title_clean
    metadata_summary = {
        "title": title,
        "base_model": str(metadata.get("ss_base_model_version") or metadata.get("ss_sd_model_name") or ""),
        "architecture": str(metadata.get("modelspec.architecture") or ""),
        "network_dim": metadata.get("ss_network_dim"),
        "network_alpha": metadata.get("ss_network_alpha"),
        "epochs": metadata.get("ss_epoch"),
        "steps": metadata.get("ss_steps"),
        "train_images": metadata.get("ss_num_train_images"),
        "resolution": metadata.get("ss_resolution") or metadata.get("modelspec.resolution"),
        "comment": str(metadata.get("ss_training_comment") or ""),
        "base_family": _family_from_metadata(metadata),
        "recommended_strength": _strength_from_metadata(metadata),
    }

    cards = _registry_cards(lora_name, metadata)
    notes = []
    if cards:
        notes.append("匹配到插件角色登记表中的 %d 个角色" % len(cards))
    elif len(sections) > 1:
        # Multi-section tag-frequency: one card per character section.
        for section, counter in sections.items():
            section_name = _clean_name(re.sub(r"^\d+[_-]", "", section))
            top = _top_tags(counter)
            section_triggers = _trigger_candidates({}, top)
            if not section_triggers:
                section_triggers = [section_name]
            prompt = ", ".join(section_triggers + [t for t in top if t not in section_triggers])
            card = _card(section_name, section_triggers, prompt, metadata, lora_name, "lora-tag-frequency")
            cards.append(card)
        notes.append("从 LoRA 标签频率拆分出 %d 个角色" % len(cards))
    else:
        trigger_list = triggers or [name]
        prompt = ", ".join(trigger_list + [t for t in tags if t not in trigger_list])
        if not prompt:
            prompt = ", ".join(trigger_list + ["anime character, detailed"])
        card = _card(name, trigger_list + [name], prompt, metadata, lora_name, "lora-metadata")
        cards = [card]
        notes.append("根据 LoRA 元数据和文件名生成 1 个角色草稿")

    return {
        "ok": True,
        "lora_name": lora_name,
        "metadata": metadata_summary,
        "candidates": cards,
        "notes": notes,
    }


def _base_family_from_filename(name: str) -> str:
    low = str(name or "").lower()
    if "anima" in low:
        return "Anima"
    if "illustrious" in low or "noob" in low or "wai" in low:
        return "Illustrious"
    if "sdxl" in low:
        return "SDXL"
    if "sd15" in low or "sd1.5" in low or "v1-5" in low:
        return "SD1.5"
    return ""


def analyze_dataset(dataset_id: int, lora_name: str = "") -> Dict[str, Any]:
    ds = db.get_dataset(dataset_id)
    if not ds:
        raise ValueError("数据集不存在")
    images = ds.get("images") or []
    trigger = (ds.get("trigger_word") or "").strip()
    counts: Counter = Counter()
    captioned = 0
    for img in images:
        cap = str(img.get("caption") or "").strip()
        if not cap:
            continue
        captioned += 1
        for tag in _split_tags(cap):
            if trigger and tag == trigger.lower():
                continue
            counts[tag] += 1
    top = _top_tags(counts, 25)
    name = (ds.get("subject") or ds.get("name") or "未命名角色").strip()[:60]
    aliases = [a for a in (ds.get("name"), trigger) if a]
    prompt_parts = ([trigger] if trigger else []) + top
    if not prompt_parts:
        prompt_parts = [name, "anime character, detailed"]
    lora = str(lora_name or "").strip()
    if not lora:
        lora = "none"
        out = Path(ds.get("output_dir") or (config.DATA_DIR / "datasets" / ("ds_%d" % dataset_id) / "training"))
        model_dir = out / "model_output"
        if model_dir.is_dir():
            files = sorted(model_dir.glob("*.safetensors"), key=lambda p: p.stat().st_mtime, reverse=True)
            if files:
                lora = files[0].name
    card = {
        "name": name,
        "aliases": ", ".join(dict.fromkeys(aliases)),
        "prompt": ", ".join(prompt_parts),
        "negative": DEFAULT_NEGATIVE,
        "lora": lora,
        "lora_strength": 0.8,
        "base_family": _base_family_from_filename(ds.get("base_model") or ""),
        "source": "dataset:%d" % dataset_id,
    }
    notes = []
    if not images:
        notes.append("数据集里还没有图片，只生成了触发词草稿")
    elif captioned < len(images):
        notes.append("%d 张图片还没有标注" % (len(images) - captioned))
    return {
        "ok": True,
        "dataset_id": dataset_id,
        "candidate": card,
        "tag_counts": dict(counts.most_common(30)),
        "image_count": len(images),
        "captioned": captioned,
        "notes": notes,
    }
