#!/usr/bin/env python3
"""Inspect exported glTF binary models and build bounded hierarchy/reference summaries."""
from collections import Counter
from pathlib import Path
import json
import re
import struct
import unicodedata

ROOT = Path("work/primary-export")
OUT = Path("unity-glb-structure-report.json")
SENSITIVE = re.compile(r"token|secret|password|passwd|api.?key|authorization|credential|cookie|session", re.I)
CATEGORY_WORDS = {
    "plants": ("plant", "pea", "sunflower", "wallnut", "potato", "cherry", "cactus", "gatling", "torchwood"),
    "zombies": ("zombie", "gargantuar", "imp", "conehead", "buckethead", "football", "newspaper"),
    "projectiles": ("projectile", "bullet", "pea", "laser", "fireball", "missile"),
    "effects": ("effect", "particle", "explosion", "smoke", "flame", "spark", "blast"),
    "ui": ("ui", "button", "panel", "icon", "hud", "menu"),
}
MAX_MODELS = 5000
MAX_EXAMPLES = 120
MAX_NAMES_PER_MODEL = 35

def norm(value):
    value = unicodedata.normalize("NFKC", str(value)).casefold()
    return re.sub(r"[^\w]", "", value, flags=re.UNICODE)

def safe_name(value):
    if not isinstance(value, str) or not value or len(value) > 120 or SENSITIVE.search(value):
        return None
    if any(ord(ch) < 32 for ch in value):
        return None
    return value

def category(path):
    low = path.lower()
    hits = [name for name, words in CATEGORY_WORDS.items() if any(word in low for word in words)]
    return hits[0] if len(hits) == 1 else ("mixed" if hits else "other")

def parse_glb(path):
    size = path.stat().st_size
    with path.open("rb") as f:
        header = f.read(12)
        if len(header) != 12:
            return None, "short_header"
        magic, version, total_length = struct.unpack("<4sII", header)
        if magic != b"glTF":
            return None, "bad_magic"
        if version != 2:
            return None, "unsupported_version"
        if total_length > size or total_length < 20:
            return None, "invalid_length"
        json_data = None
        consumed = 12
        while consumed + 8 <= min(total_length, size):
            chunk_header = f.read(8)
            if len(chunk_header) != 8:
                break
            chunk_length, chunk_type = struct.unpack("<II", chunk_header)
            consumed += 8
            if chunk_length > total_length - consumed:
                break
            chunk = f.read(chunk_length)
            consumed += chunk_length
            if chunk_type == 0x4E4F534A:
                json_data = chunk
                break
            if chunk_length > 64 * 1024 * 1024:
                break
        if json_data is None:
            return None, "missing_json_chunk"
    try:
        doc = json.loads(json_data.decode("utf-8").rstrip(" \t\r\n\0"))
    except Exception:
        return None, "invalid_json_chunk"
    return doc, None

files = [p for p in ROOT.rglob("*") if p.is_file()] if ROOT.exists() else []
glbs = sorted(p for p in files if p.suffix.lower() == ".glb")[:MAX_MODELS]
stem_index = {}
for p in files:
    key = norm(p.stem)
    if len(key) >= 3 and not SENSITIVE.search(p.stem):
        stem_index.setdefault(key, []).append(str(p.relative_to(ROOT)))

report = {
    "export_file_count": len(files),
    "glb_file_count": len(glbs),
    "parsed_glb_count": 0,
    "invalid_glb_count": 0,
    "invalid_reasons": Counter(),
    "category_counts": Counter(),
    "scene_count": 0,
    "node_count": 0,
    "mesh_count": 0,
    "material_count": 0,
    "texture_count": 0,
    "animation_count": 0,
    "max_nodes_in_model": 0,
    "max_hierarchy_depth": 0,
    "node_name_reference_count": 0,
    "node_name_match_count": 0,
    "model_examples": [],
    "hierarchy_examples": [],
    "node_asset_matches": [],
}
for path in glbs:
    rel = str(path.relative_to(ROOT))
    doc, error = parse_glb(path)
    if error:
        report["invalid_glb_count"] += 1
        report["invalid_reasons"][error] += 1
        continue
    report["parsed_glb_count"] += 1
    category_name = category(rel)
    report["category_counts"][category_name] += 1
    nodes = doc.get("nodes") if isinstance(doc.get("nodes"), list) else []
    meshes = doc.get("meshes") if isinstance(doc.get("meshes"), list) else []
    materials = doc.get("materials") if isinstance(doc.get("materials"), list) else []
    textures = doc.get("textures") if isinstance(doc.get("textures"), list) else []
    animations = doc.get("animations") if isinstance(doc.get("animations"), list) else []
    scenes = doc.get("scenes") if isinstance(doc.get("scenes"), list) else []
    report["scene_count"] += len(scenes)
    report["node_count"] += len(nodes)
    report["mesh_count"] += len(meshes)
    report["material_count"] += len(materials)
    report["texture_count"] += len(textures)
    report["animation_count"] += len(animations)
    report["max_nodes_in_model"] = max(report["max_nodes_in_model"], len(nodes))

    parents = set()
    for node in nodes:
        if isinstance(node, dict):
            for child in node.get("children", []) if isinstance(node.get("children"), list) else []:
                if isinstance(child, int):
                    parents.add(child)
    roots = [i for i in range(len(nodes)) if i not in parents]
    max_depth = 0
    stack = [(i, 1, frozenset()) for i in roots]
    visited = set()
    while stack:
        idx, depth, ancestors = stack.pop()
        if idx < 0 or idx >= len(nodes) or idx in ancestors:
            continue
        visited.add(idx)
        max_depth = max(max_depth, depth)
        node = nodes[idx]
        if isinstance(node, dict):
            next_ancestors = ancestors | {idx}
            for child in node.get("children", []) if isinstance(node.get("children"), list) else []:
                if isinstance(child, int):
                    stack.append((child, depth + 1, next_ancestors))
    report["max_hierarchy_depth"] = max(report["max_hierarchy_depth"], max_depth)

    node_names = []
    for node in nodes:
        if isinstance(node, dict):
            name = safe_name(node.get("name"))
            if name and name not in node_names:
                node_names.append(name)
    mesh_names = [safe_name(x.get("name")) for x in meshes if isinstance(x, dict)]
    mesh_names = [x for x in mesh_names if x]
    if len(report["model_examples"]) < MAX_EXAMPLES:
        report["model_examples"].append({
            "file": rel, "category": category_name, "bytes": path.stat().st_size,
            "scene_count": len(scenes), "node_count": len(nodes),
            "mesh_count": len(meshes), "material_count": len(materials),
            "texture_count": len(textures), "animation_count": len(animations),
        })
    if len(report["hierarchy_examples"]) < MAX_EXAMPLES and (len(nodes) > 1 or node_names):
        report["hierarchy_examples"].append({
            "file": rel, "root_node_count": len(roots),
            "max_depth": max_depth, "node_names": node_names[:MAX_NAMES_PER_MODEL],
            "mesh_names": mesh_names[:MAX_NAMES_PER_MODEL],
        })
    for name in node_names:
        key = norm(name)
        if len(key) < 3:
            continue
        report["node_name_reference_count"] += 1
        candidates = [candidate for candidate in stem_index.get(key, []) if candidate != rel]
        if candidates:
            report["node_name_match_count"] += 1
            if len(report["node_asset_matches"]) < 300:
                report["node_asset_matches"].append({
                    "model_file": rel, "node_name": name,
                    "candidate_asset_paths": candidates[:5],
                })

for key in ("invalid_reasons", "category_counts"):
    report[key] = dict(report[key].most_common())
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
summary = {k: report[k] for k in (
    "export_file_count", "glb_file_count", "parsed_glb_count", "invalid_glb_count",
    "invalid_reasons", "category_counts", "scene_count", "node_count", "mesh_count",
    "material_count", "texture_count", "animation_count", "max_nodes_in_model",
    "max_hierarchy_depth", "node_name_reference_count", "node_name_match_count",
)}
summary["model_examples"] = report["model_examples"][:30]
summary["hierarchy_examples"] = report["hierarchy_examples"][:30]
summary["node_asset_matches"] = report["node_asset_matches"][:30]
summary["report_file"] = str(OUT)
summary["report_size_bytes"] = OUT.stat().st_size
print(json.dumps(summary, ensure_ascii=False, indent=2))
