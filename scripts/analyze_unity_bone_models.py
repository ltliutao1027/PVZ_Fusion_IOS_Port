#!/usr/bin/env python3
"""Analyze exported m_Bones skeleton arrays and compare their names with GLB nodes.

All hierarchy and model matches are heuristic: AssetRipper JSON and GLB exports
may not preserve a one-to-one runtime relationship.
"""
from collections import Counter, defaultdict
from pathlib import Path
import json
import re
import struct
import unicodedata

ROOT = Path("work/primary-export")
OUT = Path("unity-bone-model-report.json")
SENSITIVE = re.compile(r"token|secret|password|passwd|api.?key|authorization|credential|cookie|session", re.I)
GENERIC_BONE = re.compile(r"^(bone|joint|root|armature|node)[_\-\s]*\d*$", re.I)
MAX_JSON_BYTES = 32 * 1024 * 1024
MAX_JSON_FILES = 25000
MAX_WALK_NODES = 100000
MAX_DEPTH = 32
MAX_GLB_FILES = 5000
MAX_EXAMPLES = 300
MAX_MATCHES = 2500

def norm(value):
    value = unicodedata.normalize("NFKC", str(value)).casefold()
    return re.sub(r"[^\w]", "", value, flags=re.UNICODE)

def safe_name(value):
    if not isinstance(value, str) or not value or len(value) > 120 or SENSITIVE.search(value):
        return None
    if any(ord(c) < 32 for c in value):
        return None
    return value

def category(path):
    p = "/" + path.lower().lstrip("/")
    if "/plants/" in p: return "plants"
    if "/zombies/" in p: return "zombies"
    if "/ui/" in p or "/menu/" in p: return "ui"
    if "/level" in p or "/stage" in p or "/map" in p: return "levels"
    if "/background/" in p: return "background"
    if "/effects/" in p or "/effect/" in p: return "effects"
    return "other"

def read_glb(path):
    try:
        size = path.stat().st_size
        with path.open("rb") as f:
            header = f.read(12)
            if len(header) != 12:
                return None
            magic, version, total = struct.unpack("<4sII", header)
            if magic != b"glTF" or version != 2 or total > size or total < 20:
                return None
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
                    return json.loads(chunk.decode("utf-8").rstrip(" \t\r\n\0"))
                if length > 64 * 1024 * 1024:
                    break
    except Exception:
        return None
    return None

def scalar(value):
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str) and len(value) <= 120 and not SENSITIVE.search(value):
        return value
    return None

def find_bone_arrays(doc):
    found = []
    stack = [(doc, "$", 0)]
    budget = MAX_WALK_NODES
    while stack and budget:
        obj, loc, depth = stack.pop()
        budget -= 1
        if depth > MAX_DEPTH:
            continue
        if isinstance(obj, dict):
            for key, value in obj.items():
                child_loc = (loc + "." + str(key))[:400]
                if str(key).lower() == "m_bones" and isinstance(value, list):
                    found.append((child_loc, value))
                if isinstance(value, (dict, list)):
                    stack.append((value, child_loc, depth + 1))
        elif isinstance(obj, list):
            for i, value in enumerate(obj):
                if isinstance(value, (dict, list)):
                    stack.append((value, f"{loc}[{i}]"[:400], depth + 1))
    return found, budget == 0

def hierarchy(bones):
    records = []
    name_to_indices = defaultdict(list)
    guid_to_indices = defaultdict(list)
    for i, bone in enumerate(bones):
        if not isinstance(bone, dict):
            continue
        name = safe_name(bone.get("m_Name") or bone.get("name"))
        guid = scalar(bone.get("m_Guid") or bone.get("guid"))
        parent = scalar(bone.get("m_ParentId") if "m_ParentId" in bone else bone.get("parentId"))
        rec = {"index": i, "name": name, "guid": guid, "parent": parent}
        records.append(rec)
        if name: name_to_indices[name].append(i)
        if guid is not None: guid_to_indices[str(guid)].append(i)

    by_index = {x["index"]: x for x in records}
    parent_map = {}
    method_counts = Counter()
    unresolved = 0
    for rec in records:
        p = rec["parent"]
        if p is None or p == "" or p == -1 or p == 0:
            continue
        candidates = []
        method = None
        if str(p) in guid_to_indices:
            candidates, method = guid_to_indices[str(p)], "guid"
        elif isinstance(p, str) and p in name_to_indices:
            candidates, method = name_to_indices[p], "name"
        elif isinstance(p, int) and p in by_index:
            candidates, method = [p], "index"
        if candidates:
            target = next((x for x in candidates if x != rec["index"]), None)
            if target is not None:
                parent_map[rec["index"]] = target
                method_counts[method] += 1
                continue
        unresolved += 1

    roots = [x["index"] for x in records if x["index"] not in parent_map]
    depths = {}
    for rec in records:
        cur = rec["index"]
        seen = set()
        depth = 0
        while cur in parent_map and cur not in seen and depth <= len(records):
            seen.add(cur)
            cur = parent_map[cur]
            depth += 1
        depths[rec["index"]] = depth
    return records, parent_map, roots, depths, method_counts, unresolved

json_files = sorted(ROOT.rglob("*.json"))[:MAX_JSON_FILES] if ROOT.exists() else []
glb_files = sorted(ROOT.rglob("*.glb"))[:MAX_GLB_FILES] if ROOT.exists() else []
glb_index = defaultdict(list)
glb_stem_index = defaultdict(list)
glb_data = {}
glb_invalid = 0
for path in glb_files:
    rel = str(path.relative_to(ROOT)).replace("\\", "/")
    doc = read_glb(path)
    if not isinstance(doc, dict):
        glb_invalid += 1
        continue
    names = []
    for node in doc.get("nodes", []) if isinstance(doc.get("nodes"), list) else []:
        if isinstance(node, dict):
            name = safe_name(node.get("name"))
            if name:
                names.append(name)
                key = norm(name)
                if len(key) >= 3:
                    glb_index[key].append({"model": rel, "node": name})
    glb_data[rel] = {"path": rel, "stem": norm(path.stem), "names": sorted(set(names)),
                     "category": category(rel)}
    stem_key = norm(path.stem)
    if len(stem_key) >= 3:
        glb_stem_index[stem_key].append(rel)

report = {
    "json_file_count": len(json_files), "json_parsed_count": 0,
    "json_invalid_count": 0, "json_oversize_skipped": 0,
    "json_walk_truncated_count": 0, "glb_file_count": len(glb_files),
    "glb_parsed_count": len(glb_data), "glb_invalid_count": glb_invalid,
    "bone_array_count": 0, "bone_array_file_count": 0,
    "bone_entry_count": 0, "named_bone_count": 0,
    "bone_category_counts": Counter(), "bone_name_frequency": Counter(),
    "parent_value_type_counts": Counter(), "parent_resolution_method_counts": Counter(),
    "resolved_parent_links": 0, "unresolved_parent_values": 0,
    "skeleton_root_count_total": 0, "max_bones_in_array": 0,
    "max_hierarchy_depth": 0, "informative_bone_name_count": 0,
    "exact_glb_node_name_match_count": 0, "same_stem_glb_candidate_count": 0,
    "bone_glb_matches": [], "skeleton_examples": [],
}
for path in json_files:
    try:
        if path.stat().st_size > MAX_JSON_BYTES:
            report["json_oversize_skipped"] += 1
            continue
        doc = json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
        report["json_parsed_count"] += 1
    except Exception:
        report["json_invalid_count"] += 1
        continue
    rel = str(path.relative_to(ROOT)).replace("\\", "/")
    arrays, walk_truncated = find_bone_arrays(doc)
    if walk_truncated:
        report["json_walk_truncated_count"] += 1
    if len(arrays) == 0:
        continue
    report["bone_array_file_count"] += 1
    for location, bones in arrays[:20]:
        report["bone_array_count"] += 1
        records, parent_map, roots, depths, methods, unresolved = hierarchy(bones)
        names = [x["name"] for x in records if x["name"]]
        report["bone_entry_count"] += len(bones)
        report["named_bone_count"] += len(names)
        report["bone_category_counts"][category(rel)] += 1
        report["max_bones_in_array"] = max(report["max_bones_in_array"], len(bones))
        report["skeleton_root_count_total"] += len(roots)
        report["max_hierarchy_depth"] = max(report["max_hierarchy_depth"], max(depths.values(), default=0))
        report["resolved_parent_links"] += len(parent_map)
        report["unresolved_parent_values"] += unresolved
        report["parent_resolution_method_counts"].update(methods)
        for rec in records:
            p = rec["parent"]
            if p is not None:
                report["parent_value_type_counts"][type(p).__name__] += 1
            if rec["name"]:
                report["bone_name_frequency"][rec["name"]] += 1
                if not GENERIC_BONE.match(rec["name"]):
                    report["informative_bone_name_count"] += 1

        local_matches = []
        for name in sorted(set(names)):
            key = norm(name)
            if len(key) < 3 or GENERIC_BONE.match(name):
                continue
            hits = glb_index.get(key, [])
            if hits:
                report["exact_glb_node_name_match_count"] += 1
                for hit in hits[:8]:
                    local_matches.append({"bone_name": name, **hit})
                    if len(report["bone_glb_matches"]) < MAX_MATCHES:
                        report["bone_glb_matches"].append({
                            "skeleton_file": rel, "skeleton_location": location,
                            "category": category(rel), "bone_name": name,
                            "match_kind": "exact_normalized_node_name",
                            "model_file": hit["model"], "glb_node_name": hit["node"],
                        })
        same_stem = glb_stem_index.get(norm(path.stem), [])
        report["same_stem_glb_candidate_count"] += len(same_stem)
        if (len(report["skeleton_examples"]) < MAX_EXAMPLES and
            (len(bones) > 0 or local_matches or same_stem)):
            report["skeleton_examples"].append({
                "file": rel, "location": location, "category": category(rel),
                "bone_count": len(bones), "named_bone_count": len(names),
                "resolved_parent_links": len(parent_map),
                "parent_resolution_methods": dict(methods),
                "root_count_candidate": len(roots),
                "max_depth_candidate": max(depths.values(), default=0),
                "bone_names": names[:60],
                "exact_glb_node_matches": local_matches[:30],
                "same_stem_glb_candidates": same_stem[:10],
            })

report["bone_category_counts"] = dict(report["bone_category_counts"].most_common())
report["parent_value_type_counts"] = dict(report["parent_value_type_counts"].most_common())
report["parent_resolution_method_counts"] = dict(report["parent_resolution_method_counts"].most_common())
report["bone_name_frequency"] = report["bone_name_frequency"].most_common(150)
report["note"] = (
    "m_Bones hierarchy links are candidates inferred from m_ParentId matching GUID, name, or array index. "
    "Root/depth values are not authoritative unless the parent resolution method is validated. "
    "GLB matches require exact normalized informative bone/node names; matching names alone do not prove "
    "that a particular GLB is the runtime model for the JSON skeleton."
)
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
summary_keys = [
    "json_file_count", "json_parsed_count", "json_invalid_count", "json_oversize_skipped",
    "json_walk_truncated_count", "glb_file_count", "glb_parsed_count", "glb_invalid_count",
    "bone_array_count", "bone_array_file_count", "bone_entry_count", "named_bone_count",
    "bone_category_counts", "parent_value_type_counts", "parent_resolution_method_counts",
    "resolved_parent_links", "unresolved_parent_values", "skeleton_root_count_total",
    "max_bones_in_array", "max_hierarchy_depth", "informative_bone_name_count",
    "exact_glb_node_name_match_count", "same_stem_glb_candidate_count"
]
summary = {k: report[k] for k in summary_keys}
summary["skeleton_examples"] = report["skeleton_examples"][:25]
summary["bone_glb_matches"] = report["bone_glb_matches"][:40]
summary["report_file"] = str(OUT)
summary["report_size_bytes"] = OUT.stat().st_size
print(json.dumps(summary, ensure_ascii=False, indent=2))
