#!/usr/bin/env python3
"""Build a reverse index of GUID-shaped values across AssetRipper JSON exports.

The output is a candidate cross-link map only: AssetRipper may rewrite or omit
Unity asset metadata, so shared GUIDs do not prove original serialized links.
"""
from pathlib import Path
from collections import defaultdict, Counter
import json, re

ROOT = Path("work/primary-export")
OUT = Path("unity-guid-crosslink-report.json")
GUID_RE = re.compile(r"^[0-9a-fA-F]{32}$")
SENSITIVE = re.compile(r"token|secret|password|passwd|api.?key|authorization|credential|cookie|session", re.I)
MAX_FILES = 25000
MAX_BYTES = 32 * 1024 * 1024
MAX_NODES = 100000
MAX_DEPTH = 32

def category(path):
    p = path.lower()
    if "/plants/" in p: return "plants"
    if "/zombies/" in p: return "zombies"
    if "/ui/" in p or "/menu/" in p or "button" in p or "dialog" in p: return "ui"
    if "/level" in p or "/stage" in p or "/map" in p: return "levels"
    if "/background/" in p: return "background"
    if "/effects/" in p or "/effect/" in p: return "effects"
    if "/items/" in p: return "items"
    return "other"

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
                for key, value in obj.items():
                    k = str(key)
                    if SENSITIVE.search(k):
                        continue
                    child_loc = (loc + "." + k)[:500]
                    if "guid" in k.lower():
                        field_counts[k] += 1
                        if isinstance(value, str) and GUID_RE.fullmatch(value):
                            guid = value.lower()
                            index[guid].append({
                                "file": rel,
                                "field": k,
                                "location": child_loc,
                                "category": category(rel)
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

multi_file = []
same_file_repeats = 0
category_edges = Counter()
for guid, occurrences in index.items():
    by_file = defaultdict(list)
    cats = Counter()
    for item in occurrences:
        by_file[item["file"]].append(item["field"])
        cats[item["category"]] += 1
    if len(by_file) > 1:
        category_names = sorted(cats)
        for i, left in enumerate(category_names):
            for right in category_names[i+1:]:
                category_edges[left + " <-> " + right] += 1
        multi_file.append({
            "guid": guid,
            "occurrence_count": len(occurrences),
            "distinct_file_count": len(by_file),
            "category_counts": dict(cats),
            "files": [
                {"path": name, "category": category(name), "fields": fields}
                for name, fields in sorted(by_file.items())
            ]
        })
    same_file_repeats += sum(max(0, len(fields)-1) for fields in by_file.values())

# Preserve examples for each cross-category candidate family, not just aggregate counts.
category_pair_examples = defaultdict(list)
for item in multi_file:
    categories = sorted(item["category_counts"])
    for i, left in enumerate(categories):
        for right in categories[i+1:]:
            pair = left + " <-> " + right
            if len(category_pair_examples[pair]) < 20:
                category_pair_examples[pair].append({
                    "guid": item["guid"],
                    "distinct_file_count": item["distinct_file_count"],
                    "occurrence_count": item["occurrence_count"],
                    "category_counts": item["category_counts"],
                    "files": [entry["path"] for entry in item["files"][:12]]
                })

multi_file.sort(key=lambda x: (x["distinct_file_count"], x["occurrence_count"]), reverse=True)
report = {
    "input_json_count": len(files),
    "parsed_count": parsed,
    "invalid_count": invalid,
    "oversize_skipped": oversize,
    "truncated_walk_count": truncated,
    "distinct_guid_values": len(index),
    "total_guid_occurrences": sum(len(v) for v in index.values()),
    "guid_field_counts": dict(field_counts),
    "guid_values_shared_across_files": len(multi_file),
    "same_file_repeat_occurrences": same_file_repeats,
    "cross_category_candidate_counts": dict(category_edges.most_common()),
    "cross_category_candidate_examples": dict(category_pair_examples),
    "shared_guid_candidates": multi_file[:2000],
    "note": "These are candidate co-occurrences of GUID-shaped strings in exported JSON. They are not verified Unity object references or proof of original asset dependency."
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
summary = {k:v for k,v in report.items() if k != "shared_guid_candidates"}
print(json.dumps(summary, ensure_ascii=False, indent=2))
print("shared_guid_candidate_examples:")
print(json.dumps(multi_file[:15], ensure_ascii=False, indent=2))
print("report_file:", OUT, "report_size_bytes:", OUT.stat().st_size)
