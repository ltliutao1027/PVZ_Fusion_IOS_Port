#!/usr/bin/env python3
"""Inspect exported assets under the game's Reanim resource tree.

This is a structural inventory only: directory names and sprite references do
not by themselves establish runtime animation playback or frame timing.
"""
from collections import Counter, defaultdict
from pathlib import Path
import json
import re

ROOT = Path("work/primary-export")
OUT = Path("unity-reanim-resource-report.json")
MAX_FILES = 10000
MAX_SAMPLES = 250
MAX_DEPTH = 32
MAX_NODES = 100000
SENSITIVE = re.compile(r"token|secret|password|passwd|api.?key|authorization|credential|cookie|session", re.I)
REF_KEYS = re.compile(r"sprite|texture|atlas|image|material|asset|object|guid|pathid|name|rect|pivot|pixels|border|render", re.I)
ANIM_KEYS = re.compile(r"anim|reanim|frame|track|layer|pose|transform|sprite|atlas|texture|image|rate|fps|duration|loop|time", re.I)

def safe(v, limit=240):
    if not isinstance(v, str) or not v or len(v) > limit or SENSITIVE.search(v):
        return None
    if any(ord(c) < 32 for c in v):
        return None
    return v

def walk(obj, loc="$", depth=0, budget=None):
    if budget is None:
        budget = [MAX_NODES]
    if budget[0] <= 0 or depth > MAX_DEPTH:
        return [], True
    budget[0] -= 1
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            ks = str(k)
            if ANIM_KEYS.search(ks):
                sample = {"key": ks, "location": (loc + "." + ks)[:280], "type": type(v).__name__}
                if isinstance(v, (list, dict)):
                    sample["length" if isinstance(v, list) else "keys"] = len(v) if isinstance(v, list) else list(v.keys())[:16]
                elif isinstance(v, (str, int, float, bool)) or v is None:
                    sample["value"] = v if not isinstance(v, str) else safe(v, 100)
                out.append(sample)
            if isinstance(v, (dict, list)):
                child, truncated = walk(v, (loc + "." + ks)[:350], depth + 1, budget)
                out.extend(child)
                if truncated:
                    return out, True
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:5000]):
            if isinstance(v, (dict, list)):
                child, truncated = walk(v, f"{loc}[{i}]", depth + 1, budget)
                out.extend(child)
                if truncated:
                    return out, True
    return out, budget[0] <= 0

all_files = sorted(p for p in ROOT.rglob("*") if p.is_file()) if ROOT.exists() else []
reanim_files = [p for p in all_files if "/reanim/" in ("/" + str(p.relative_to(ROOT)).replace("\\", "/").lower())]
reanim_files = reanim_files[:MAX_FILES]
ext_counts = Counter(p.suffix.lower() or "<no-extension>" for p in reanim_files)
dir_counts = Counter(str(p.parent.relative_to(ROOT)).replace("\\", "/") for p in reanim_files)
json_count = parsed = invalid = oversize = walk_truncated = 0
root_keys = Counter()
field_counts = Counter()
names = Counter()
file_samples = []
field_samples = []
reference_samples = []
atlas_candidates = []
for p in reanim_files:
    rel = str(p.relative_to(ROOT)).replace("\\", "/")
    if p.suffix.lower() != ".json":
        continue
    json_count += 1
    try:
        if p.stat().st_size > 32 * 1024 * 1024:
            oversize += 1
            continue
        doc = json.loads(p.read_text(encoding="utf-8"))
        parsed += 1
    except Exception:
        invalid += 1
        continue
    if not isinstance(doc, dict):
        continue
    root_keys.update(str(k) for k in doc.keys())
    name = safe(doc.get("m_Name") or doc.get("name"))
    if name:
        names[name] += 1
    fields, truncated = walk(doc)
    walk_truncated += int(truncated)
    field_counts.update(x["key"] for x in fields)
    if len(file_samples) < MAX_SAMPLES:
        file_samples.append({
            "file": rel, "size": p.stat().st_size, "name": name,
            "root_keys": list(doc.keys())[:100],
            "field_samples": fields[:50],
        })
    if len(field_samples) < MAX_SAMPLES:
        field_samples.extend({"file": rel, **x} for x in fields[:MAX_SAMPLES-len(field_samples)])
    # Preserve only small, non-sensitive scalar references and Unity object-reference shapes.
    stack = [(doc, "$", 0)]
    budget = MAX_NODES
    while stack and budget > 0 and len(reference_samples) < MAX_SAMPLES:
        obj, loc, depth = stack.pop()
        budget -= 1
        if depth > MAX_DEPTH:
            continue
        if isinstance(obj, dict):
            for k, v in obj.items():
                ks = str(k)
                if REF_KEYS.search(ks):
                    item = {"file": rel, "key": ks, "location": (loc + "." + ks)[:280], "type": type(v).__name__}
                    if isinstance(v, dict):
                        item["value"] = {str(a): b for a, b in list(v.items())[:12] if isinstance(b, (str, int, float, bool)) or b is None}
                    elif isinstance(v, list):
                        item["length"] = len(v)
                        item["sample"] = v[:5] if all(isinstance(z, (str, int, float, bool)) or z is None for z in v[:5]) else None
                    elif isinstance(v, (str, int, float, bool)) or v is None:
                        item["value"] = safe(v, 140) if isinstance(v, str) else v
                    reference_samples.append(item)
                if isinstance(v, (dict, list)):
                    stack.append((v, (loc + "." + ks)[:350], depth + 1))
        elif isinstance(obj, list):
            for i, v in enumerate(obj[:5000]):
                if isinstance(v, (dict, list)):
                    stack.append((v, f"{loc}[{i}]", depth + 1))
    if "atlas" in rel.lower() or "atlas" in (name or "").lower():
        atlas_candidates.append({"file": rel, "name": name, "root_keys": list(doc.keys())[:100], "field_samples": fields[:100]})

# Match Reanim component basenames against other exported asset names.
by_stem = defaultdict(list)
for p in all_files:
    by_stem[p.stem.lower()].append(str(p.relative_to(ROOT)).replace("\\", "/"))
stem_matches = []
for p in reanim_files:
    if p.suffix.lower() not in (".json", ".bytes", ".asset"):
        continue
    stem = p.stem.lower()
    matches = [x for x in by_stem.get(stem, []) if "/reanim/" not in ("/" + x.lower())]
    if matches and len(stem_matches) < MAX_SAMPLES:
        stem_matches.append({"reanim_file": str(p.relative_to(ROOT)).replace("\\", "/"), "same_stem_assets": matches[:20]})

report = {
    "export_file_count": len(all_files),
    "reanim_file_count": len(reanim_files),
    "reanim_extension_counts": dict(ext_counts),
    "reanim_directory_counts": dir_counts.most_common(100),
    "reanim_json_count": json_count, "reanim_json_parsed": parsed,
    "reanim_json_invalid": invalid, "reanim_json_oversize": oversize,
    "reanim_json_walk_truncated": walk_truncated,
    "reanim_root_key_counts": root_keys.most_common(100),
    "reanim_relevant_field_counts": field_counts.most_common(100),
    "reanim_named_object_counts": names.most_common(100),
    "reanim_file_structure_samples": file_samples,
    "reanim_field_samples": field_samples,
    "reanim_reference_samples": reference_samples,
    "atlas_candidates": atlas_candidates[:100],
    "same_stem_cross_asset_candidates": stem_matches,
    "interpretation": [
        "The Reanim directory name identifies a resource family, not proof that each file is a timeline or animation clip.",
        "Sprite, atlas, texture, and same-stem matches are structural candidates; they do not prove runtime playback links.",
        "A verified animation model requires explicit frame/timeline/track data or runtime/reference evidence."
    ]
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "reanim_file_count": len(reanim_files), "extensions": dict(ext_counts),
    "json_count": json_count, "json_parsed": parsed, "json_invalid": invalid,
    "root_keys": root_keys.most_common(30),
    "relevant_fields": field_counts.most_common(40),
    "atlas_candidates": len(atlas_candidates),
    "same_stem_matches": len(stem_matches),
    "report": str(OUT)
}, ensure_ascii=False, indent=2))
