#!/usr/bin/env python3
"""Inspect AssetRipper JSON exports for Unity object names, schemas and game-specific references."""
from collections import Counter
from pathlib import Path
import json
import re

ROOT = Path("work/primary-export")
OUT = Path("unity-content-report.json")
MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_NODES_PER_FILE = 100_000
MAX_TOTAL_NODES = 20_000_000
MAX_UNIQUE_STRINGS = 50_000
MAX_EXAMPLES = 300

GROUPS = {
    "plants": re.compile(r"plant|pea|sunflower|wall.?nut|potato|cherry|cactus|gatling|torchwood|melon|bamboo|imitat", re.I),
    "zombies": re.compile(r"zombie|gargantuar|imp|conehead|buckethead|football|newspaper|dancing|zomboss", re.I),
    "levels_modes": re.compile(r"level|stage|world|map|battle|challenge|mini.?game|survival|adventure|arena|boss", re.I),
    "gameplay": re.compile(r"projectile|bullet|damage|health|cooldown|sun.?cost|attack|weapon|wave|spawn|grid|card|seed|upgrade|skill", re.I),
    "ui": re.compile(r"canvas|button|panel|menu|hud|toggle|slider|textmesh|font|icon", re.I),
    "audio_effects": re.compile(r"audio|sound|music|particle|effect|explosion|animation|animator", re.I),
}
KEY_RE = re.compile(r"plant|zombie|level|stage|battle|projectile|bullet|wave|boss|sun|seed|card|damage|health|spawn|fusion|game|mode|scene|prefab|script|audio|particle|effect", re.I)

def walk(value, counters, examples, budget, depth=0):
    if budget[0] <= 0 or depth > 35:
        return
    budget[0] -= 1
    if isinstance(value, dict):
        for key, child in value.items():
            counters["keys"][str(key)] += 1
            if KEY_RE.search(str(key)) and len(examples["key_hits"]) < MAX_EXAMPLES:
                examples["key_hits"].append(str(key))
            walk(child, counters, examples, budget, depth + 1)
    elif isinstance(value, list):
        counters["array_lengths"][str(min(len(value), 1000000))] += 1
        for child in value:
            walk(child, counters, examples, budget, depth + 1)
    elif isinstance(value, str):
        if len(value) <= 500 and (value in counters["string_values"] or len(counters["string_values"]) < MAX_UNIQUE_STRINGS):
            counters["string_values"][value] += 1
        if KEY_RE.search(value):
            counters["keyword_strings"] += 1
            for group, pattern in GROUPS.items():
                if pattern.search(value) and len(examples[group]) < MAX_EXAMPLES:
                    examples[group].append(value[:300])

files = sorted(ROOT.rglob("*.json")) if ROOT.exists() else []
report = {
    "export_root": str(ROOT),
    "json_file_count": len(files),
    "parsed_file_count": 0,
    "skipped_large_file_count": 0,
    "invalid_json_count": 0,
    "truncated_walk_count": 0,
    "root_types": Counter(),
    "keys": Counter(),
    "string_values": Counter(),
    "array_lengths": Counter(),
    "keyword_strings": 0,
    "file_keyword_matches": {name: [] for name in GROUPS},
    "named_objects": [],
    "errors": [],
}
total_nodes_remaining = MAX_TOTAL_NODES
for path in files:
    if total_nodes_remaining <= 0:
        break
    rel = str(path.relative_to(ROOT))
    for group, pattern in GROUPS.items():
        if pattern.search(rel) and len(report["file_keyword_matches"][group]) < MAX_EXAMPLES:
            report["file_keyword_matches"][group].append(rel)
    try:
        size = path.stat().st_size
        if size > MAX_FILE_BYTES:
            report["skipped_large_file_count"] += 1
            continue
        data = json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
        report["parsed_file_count"] += 1
        report["root_types"][type(data).__name__] += 1
        examples = {**{name: [] for name in GROUPS}, "key_hits": []}
        local = {"keys": Counter(), "string_values": Counter(), "array_lengths": Counter(), "keyword_strings": 0}
        budget = [min(MAX_NODES_PER_FILE, total_nodes_remaining)]
        walk(data, local, examples, budget)
        visited = min(MAX_NODES_PER_FILE, total_nodes_remaining) - budget[0]
        total_nodes_remaining -= visited
        if budget[0] <= 0:
            report["truncated_walk_count"] += 1
        for name in ("keys", "string_values", "array_lengths"):
            report[name].update(local[name])
        report["keyword_strings"] += local["keyword_strings"]
        for group in GROUPS:
            dest = report.setdefault("value_keyword_matches", {}).setdefault(group, [])
            for value in examples[group]:
                if len(dest) < MAX_EXAMPLES and value not in dest:
                    dest.append(value)
        if isinstance(data, dict):
            # AssetRipper exports often expose Unity object names and type metadata at the root.
            name = data.get("m_Name") or data.get("name") or data.get("Name")
            if name and len(report["named_objects"]) < 1000:
                report["named_objects"].append({
                    "name": str(name)[:240],
                    "file": rel,
                    "root_keys": list(data.keys())[:80],
                })
    except Exception as exc:
        report["invalid_json_count"] += 1
        if len(report["errors"]) < 100:
            report["errors"].append({"file": rel, "error": str(exc)[:300]})

report["nodes_scanned_upper_bound"] = MAX_TOTAL_NODES - total_nodes_remaining
report["remaining_files_not_walked"] = max(0, len(files) - report["parsed_file_count"] - report["skipped_large_file_count"] - report["invalid_json_count"])
report["top_keys"] = report.pop("keys").most_common(250)
report["top_string_values"] = report.pop("string_values").most_common(300)
report["common_array_lengths"] = report.pop("array_lengths").most_common(40)
report["root_types"] = dict(report["root_types"])
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "json_file_count": report["json_file_count"],
    "parsed_file_count": report["parsed_file_count"],
    "skipped_large_file_count": report["skipped_large_file_count"],
    "invalid_json_count": report["invalid_json_count"],
    "truncated_walk_count": report["truncated_walk_count"],
    "root_types": report["root_types"],
    "keyword_strings": report["keyword_strings"],
    "top_keys": report["top_keys"][:80],
    "named_object_samples": report["named_objects"][:40],
    "report_file": str(OUT),
    "report_size_bytes": OUT.stat().st_size,
}, ensure_ascii=False, indent=2))
