#!/usr/bin/env python3
"""Build a bounded cross-reference graph from Unity configs, GLB nodes, and exported asset names.

All matches are candidates based on exact normalized names/path components; they are not
proof of Unity runtime references. Sensitive-key values are never collected.
"""
from collections import Counter, defaultdict
from pathlib import Path
import json
import re
import struct
import unicodedata

ROOT = Path("work/primary-export")
OUT = Path("unity-object-link-report.json")
SENSITIVE = re.compile(r"token|secret|password|passwd|api.?key|authorization|credential|cookie|session", re.I)
REFERENCE_KEYS = re.compile(
    r"^(name|.*name|id|.*id|plant|plants|zombie|zombies|zombiettypes|"
    r"scenetype|level|levelname|prefab|model|icon|texture|sprite|audio|"
    r"effect|projectile|bullet|wave|boss|card|seed|mode|world|map|"
    r"resource|path|guid|class|type)$", re.I
)
GENERIC = {
    "assets", "resources", "resource", "prefab", "prefabs", "texture", "textures",
    "sprite", "sprites", "default", "game", "plant", "plants", "zombie", "zombies",
    "ui", "audio", "effect", "effects", "material", "materials", "animation",
    "animations", "image", "images", "model", "models", "particle", "particles"
}
MAX_CONFIGS = 1000
MAX_REFS_PER_CONFIG = 400
MAX_EDGES = 12000
MAX_EXAMPLES = 250

def norm(value):
    value = unicodedata.normalize("NFKC", str(value)).casefold()
    return re.sub(r"[^\w]", "", value, flags=re.UNICODE)

def safe_value(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str) and 2 <= len(value) <= 100 and not SENSITIVE.search(value):
        if not any(ord(ch) < 32 for ch in value):
            return value
    return None

def collect_refs(data):
    refs = []
    stack = [(data, "", 0)]
    seen = set()
    while stack and len(refs) < MAX_REFS_PER_CONFIG:
        value, key, depth = stack.pop()
        if depth > 12 or SENSITIVE.search(str(key)):
            continue
        if isinstance(value, dict):
            for k, v in list(value.items())[:500]:
                stack.append((v, str(k), depth + 1))
        elif isinstance(value, list):
            for item in value[:1000]:
                stack.append((item, key, depth + 1))
        elif REFERENCE_KEYS.match(str(key)):
            scalar = safe_value(value)
            if scalar is not None:
                marker = (str(key), str(scalar))
                if marker not in seen:
                    seen.add(marker)
                    refs.append({"field": str(key)[:80], "value": scalar})
    return refs

def read_glb_names(path):
    names = []
    try:
        size = path.stat().st_size
        with path.open("rb") as f:
            header = f.read(12)
            if len(header) != 12:
                return names
            magic, version, total = struct.unpack("<4sII", header)
            if magic != b"glTF" or version != 2 or total > size or total < 20:
                return names
            consumed = 12
            while consumed + 8 <= min(total, size):
                chunk_header = f.read(8)
                if len(chunk_header) != 8:
                    break
                length, kind = struct.unpack("<II", chunk_header)
                consumed += 8
                if length > total - consumed:
                    break
                chunk = f.read(length)
                consumed += length
                if kind == 0x4E4F534A:
                    doc = json.loads(chunk.decode("utf-8").rstrip(" \t\r\n\0"))
                    for node in doc.get("nodes", []) if isinstance(doc, dict) else []:
                        if isinstance(node, dict):
                            name = node.get("name")
                            if isinstance(name, str) and 2 <= len(name) <= 100 and not SENSITIVE.search(name):
                                names.append(name)
                    break
                if length > 64 * 1024 * 1024:
                    break
    except Exception:
        return []
    return names

files = sorted(p for p in ROOT.rglob("*") if p.is_file()) if ROOT.exists() else []
asset_index = defaultdict(list)
for path in files:
    rel = str(path.relative_to(ROOT))
    if SENSITIVE.search(path.name):
        continue
    parts = list(path.relative_to(ROOT).parts[:-1]) + [path.stem]
    for part in parts:
        key = norm(part)
        if len(key) >= 3 and key not in GENERIC and rel not in asset_index[key]:
            asset_index[key].append(rel)

glb_index = defaultdict(list)
glb_count = 0
for path in files:
    if path.suffix.lower() != ".glb":
        continue
    glb_count += 1
    rel = str(path.relative_to(ROOT))
    for name in set(read_glb_names(path)):
        key = norm(name)
        if len(key) >= 3:
            glb_index[key].append({"model": rel, "node": name})

config_paths = sorted(ROOT.rglob("*.bytes"))[:MAX_CONFIGS]
report = {
    "export_file_count": len(files),
    "glb_file_count_scanned": glb_count,
    "config_file_count_scanned": len(config_paths),
    "config_file_count_total": sum(1 for p in ROOT.rglob("*.bytes")) if ROOT.exists() else 0,
    "config_json_count": 0,
    "config_parse_error_count": 0,
    "reference_value_count": 0,
    "asset_path_match_count": 0,
    "glb_node_match_count": 0,
    "edge_count": 0,
    "match_kind_counts": Counter(),
    "field_frequency": Counter(),
    "config_examples": [],
    "edges": [],
    "truncated": False,
}
for path in config_paths:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        report["config_parse_error_count"] += 1
        continue
    report["config_json_count"] += 1
    refs = collect_refs(data)
    report["reference_value_count"] += len(refs)
    config_rel = str(path.relative_to(ROOT))
    matches_for_config = []
    for ref in refs:
        field, value = ref["field"], ref["value"]
        report["field_frequency"][field] += 1
        if not isinstance(value, str):
            continue
        key = norm(value)
        if len(key) < 3:
            continue
        asset_hits = asset_index.get(key, [])
        glb_hits = glb_index.get(key, [])
        current_matches = []
        if asset_hits:
            report["asset_path_match_count"] += 1
            report["match_kind_counts"]["exact_asset_path_component"] += 1
            current_matches.append({"field": field, "value": value, "kind": "exact_asset_path_component",
                                    "asset_paths": asset_hits[:5]})
        if glb_hits:
            report["glb_node_match_count"] += 1
            report["match_kind_counts"]["exact_glb_node_name"] += 1
            current_matches.append({"field": field, "value": value, "kind": "exact_glb_node_name",
                                    "glb_nodes": glb_hits[:5]})
        matches_for_config.extend(current_matches)
        for edge in current_matches:
            if report["edge_count"] >= MAX_EDGES:
                report["truncated"] = True
                break
            if edge["kind"] == "exact_asset_path_component" and edge.get("asset_paths"):
                report["edges"].append({"config": config_rel, **edge})
                report["edge_count"] += 1
            elif edge["kind"] == "exact_glb_node_name" and edge.get("glb_nodes"):
                report["edges"].append({"config": config_rel, **edge})
                report["edge_count"] += 1
        if report["edge_count"] >= MAX_EDGES:
            report["truncated"] = True
            break
    if matches_for_config and len(report["config_examples"]) < MAX_EXAMPLES:
        report["config_examples"].append({
            "config": config_rel,
            "reference_count": len(refs),
            "match_count": len(matches_for_config),
            "matches": matches_for_config[:30],
        })
    if report["truncated"]:
        break

# Aggregate the bounded candidate edges into practical field and asset summaries.
field_asset_counts = Counter()
asset_match_config_counts = Counter()
glb_model_node_counts = Counter()
matched_config_files = set()
matched_asset_paths = set()
matched_glb_models = set()
for edge in report["edges"]:
    matched_config_files.add(edge["config"])
    field_asset_counts[edge["field"] + " -> " + edge["kind"]] += 1
    if edge["kind"] == "exact_asset_path_component":
        for asset_path in edge.get("asset_paths", []):
            matched_asset_paths.add(asset_path)
            asset_match_config_counts[asset_path] += 1
    elif edge["kind"] == "exact_glb_node_name":
        for node in edge.get("glb_nodes", []):
            matched_glb_models.add(node["model"])
            glb_model_node_counts[node["model"]] += 1
report["candidate_graph_summary"] = {
    "matched_config_file_count": len(matched_config_files),
    "distinct_asset_path_count": len(matched_asset_paths),
    "distinct_glb_model_count": len(matched_glb_models),
    "field_kind_edge_counts": field_asset_counts.most_common(100),
    "asset_paths_matched_by_multiple_configs": [
        {"asset_path": path, "config_match_count": count}
        for path, count in asset_match_config_counts.most_common(100)
    ],
    "glb_models_with_most_node_matches": [
        {"model": model, "matched_node_count": count}
        for model, count in glb_model_node_counts.most_common(50)
    ],
    "interpretation": "Aggregated exact-name candidate links only; these do not prove serialized Unity references or runtime behavior."
}

report["match_kind_counts"] = dict(report["match_kind_counts"])
report["field_frequency"] = report["field_frequency"].most_common(100)
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    key: report[key] for key in (
        "export_file_count", "glb_file_count_scanned", "config_file_count_scanned",
        "config_file_count_total", "config_json_count", "config_parse_error_count",
        "reference_value_count", "asset_path_match_count", "glb_node_match_count",
        "edge_count", "match_kind_counts", "field_frequency", "truncated"
    )
} | {
    "config_examples": report["config_examples"][:25],
    "report_file": str(OUT),
    "report_size_bytes": OUT.stat().st_size,
}, ensure_ascii=False, indent=2))
