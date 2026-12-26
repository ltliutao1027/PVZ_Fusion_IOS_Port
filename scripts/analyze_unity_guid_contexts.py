#!/usr/bin/env python3
"""Inspect the structural context around GUID-shaped values shared by JSON files.

This is a heuristic report. It does not claim that AssetRipper JSON preserves
Unity's original serialized object-reference semantics.
"""
from pathlib import Path
from collections import defaultdict, Counter
import json
import re

ROOT = Path("work/primary-export")
OUT = Path("unity-guid-context-report.json")
GUID_RE = re.compile(r"^[0-9a-fA-F]{32}$")
SENSITIVE = re.compile(r"token|secret|password|passwd|api.?key|authorization|credential|cookie|session", re.I)
MAX_FILES = 25000
MAX_BYTES = 32 * 1024 * 1024
MAX_NODES = 100000
MAX_DEPTH = 32
MAX_CONTEXTS_PER_GUID = 25
MAX_SHARED_GUIDS = 1000
VALUE_KEYS = {
    "m_name", "name", "m_type", "type", "m_classtype", "m_classname",
    "m_assetpath", "assetpath", "m_path", "path", "m_fileid", "fileid",
    "m_objecthideflags", "m_script", "m_sprite", "m_texture"
}

def category(path):
    p = "/" + path.lower().lstrip("/")
    if "/plants/" in p: return "plants"
    if "/zombies/" in p: return "zombies"
    if "/ui/" in p or "/menu/" in p or "button" in p or "dialog" in p: return "ui"
    if "/level" in p or "/stage" in p or "/map" in p: return "levels"
    if "/background/" in p: return "background"
    if "/effects/" in p or "/effect/" in p: return "effects"
    if "/items/" in p: return "items"
    return "other"

def safe_scalar(value):
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return value[:120]
    return None

files = sorted(ROOT.rglob("*.json"))[:MAX_FILES] if ROOT.exists() else []
index = defaultdict(list)
field_counts = Counter()
parsed = invalid = oversize = truncated = 0

for path in files:
    try:
        if path.stat().st_size > MAX_BYTES:
            oversize += 1
            continue
        doc = json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
        parsed += 1
        rel = str(path.relative_to(ROOT)).replace("\\", "/")[:400]
        stack = [(doc, "$", 0)]
        budget = MAX_NODES
        while stack and budget:
            obj, loc, depth = stack.pop()
            budget -= 1
            if depth > MAX_DEPTH:
                continue
            if isinstance(obj, dict):
                keys = sorted(str(k) for k in obj.keys() if not SENSITIVE.search(str(k)))
                for key, value in obj.items():
                    k = str(key)
                    if SENSITIVE.search(k):
                        continue
                    child_loc = (loc + "." + k)[:500]
                    if "guid" in k.lower():
                        field_counts[k] += 1
                        if isinstance(value, str) and GUID_RE.fullmatch(value):
                            selected = {}
                            for sibling_key, sibling_value in obj.items():
                                sk = str(sibling_key)
                                if sk.lower() in VALUE_KEYS and not SENSITIVE.search(sk):
                                    scalar = safe_scalar(sibling_value)
                                    if scalar is not None:
                                        selected[sk] = scalar
                            index[value.lower()].append({
                                "file": rel,
                                "category": category(rel),
                                "field": k,
                                "location": child_loc,
                                "parent_keys": keys[:50],
                                "sibling_values": selected
                            })
                    if isinstance(value, (dict, list)):
                        stack.append((value, child_loc, depth + 1))
            elif isinstance(obj, list):
                for i, value in enumerate(obj):
                    if isinstance(value, (dict, list)):
                        stack.append((value, f"{loc}[{i}]"[:500], depth + 1))
        if budget == 0:
            truncated += 1
    except Exception:
        invalid += 1

shared = []
signature_counts = Counter()
field_path_counts = Counter()
for guid, occurrences in index.items():
    distinct_files = {x["file"] for x in occurrences}
    if len(distinct_files) < 2:
        continue
    contexts = []
    seen = set()
    for item in occurrences:
        signature = (item["field"], tuple(item["parent_keys"]))
        signature_counts[".".join(signature[0:1]) + " | " + ",".join(signature[1])] += 1
        field_path_counts[item["field"]] += 1
        marker = (item["file"], item["location"])
        if marker not in seen:
            seen.add(marker)
            contexts.append(item)
    shared.append({
        "guid": guid,
        "occurrence_count": len(occurrences),
        "distinct_file_count": len(distinct_files),
        "category_counts": dict(Counter(x["category"] for x in occurrences)),
        "field_counts": dict(Counter(x["field"] for x in occurrences)),
        "contexts": contexts[:MAX_CONTEXTS_PER_GUID]
    })

shared.sort(key=lambda x: (x["distinct_file_count"], x["occurrence_count"]), reverse=True)
report = {
    "input_json_count": len(files),
    "parsed_count": parsed,
    "invalid_count": invalid,
    "oversize_skipped": oversize,
    "truncated_walk_count": truncated,
    "distinct_guid_values": len(index),
    "guid_values_shared_across_files": len(shared),
    "shared_guid_contexts_recorded": sum(len(x["contexts"]) for x in shared[:MAX_SHARED_GUIDS]),
    "field_counts_for_shared_guids": dict(field_path_counts.most_common()),
    "top_context_signatures": [
        {"signature": key, "occurrences": count}
        for key, count in signature_counts.most_common(40)
    ],
    "shared_guid_contexts": shared[:MAX_SHARED_GUIDS],
    "note": "Contextual evidence for repeated GUID-shaped strings only. AssetRipper exports may rewrite metadata; these are not verified Unity object references."
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
summary = {k: v for k, v in report.items() if k != "shared_guid_contexts"}
print(json.dumps(summary, ensure_ascii=False, indent=2))
print("report_file:", OUT, "report_size_bytes:", OUT.stat().st_size)
