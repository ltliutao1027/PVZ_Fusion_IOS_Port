#!/usr/bin/env python3
"""Build a safe index linking Unity .bytes configuration references to exported asset paths."""
from collections import Counter
from pathlib import Path
import json
import re
import unicodedata

ROOT = Path("work/primary-export")
OUT = Path("unity-config-link-report.json")
SENSITIVE = re.compile(r"token|secret|password|passwd|api.?key|authorization|credential|cookie|session", re.I)
# Only collect values under these known game/config reference fields. Never dump arbitrary strings.
REFERENCE_KEYS = re.compile(
    r"^(name|.*name|id|.*id|plant|plants|zombie|zombies|zombiettypes|"
    r"scenetype|level|levelname|prefab|model|icon|texture|sprite|audio|"
    r"effect|projectile|bullet|wave|boss|card|seed|mode|world|map|"
    r"resource|path|guid|class|type)$", re.I
)
MAX_VALUES_PER_FILE = 300
MAX_MATCHES_PER_FILE = 80
MAX_REPORT_ENTRIES = 1000

def norm(value):
    value = unicodedata.normalize("NFKC", str(value)).casefold()
    return re.sub(r"[^\w]", "", value, flags=re.UNICODE)

def safe_scalar(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value
    if isinstance(value, str) and 0 < len(value) <= 100:
        return value
    return None

asset_files = sorted(p for p in ROOT.rglob("*") if p.is_file()) if ROOT.exists() else []
asset_index = {}
for path in asset_files:
    rel = str(path.relative_to(ROOT))
    stem = path.stem
    key = norm(stem)
    if len(key) >= 2:
        asset_index.setdefault(key, []).append(rel)

configs = sorted(ROOT.rglob("*.bytes")) if ROOT.exists() else []
report = {
    "asset_file_count": len(asset_files),
    "bytes_file_count": len(configs),
    "json_config_count": 0,
    "non_json_count": 0,
    "reference_value_count": 0,
    "matched_reference_count": 0,
    "top_level_key_frequency": Counter(),
    "config_entries": [],
    "matched_asset_examples": [],
}
for path in configs:
    rel = str(path.relative_to(ROOT))
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        report["non_json_count"] += 1
        continue
    report["json_config_count"] += 1
    if isinstance(data, dict):
        report["top_level_key_frequency"].update(str(k) for k in data.keys())

    refs = []
    def walk(value, key="", inherited=False, depth=0):
        if depth > 12 or len(refs) >= MAX_VALUES_PER_FILE:
            return
        if SENSITIVE.search(key):
            return
        allowed = inherited or bool(REFERENCE_KEYS.match(str(key)))
        if isinstance(value, dict):
            for k, v in list(value.items())[:500]:
                walk(v, str(k), allowed, depth + 1)
        elif isinstance(value, list):
            for item in value[:1000]:
                walk(item, key, allowed, depth + 1)
        elif allowed:
            scalar = safe_scalar(value)
            if scalar is not None:
                refs.append({"field": key[:80], "value": scalar})

    walk(data)
    # Deduplicate while retaining order.
    seen = set()
    unique_refs = []
    for ref in refs:
        marker = (ref["field"], str(ref["value"]))
        if marker not in seen:
            seen.add(marker)
            unique_refs.append(ref)
    report["reference_value_count"] += len(unique_refs)

    matches = []
    for ref in unique_refs:
        value = ref["value"]
        if not isinstance(value, str):
            continue
        key = norm(value)
        if len(key) < 3:
            continue
        candidates = asset_index.get(key, [])
        if not candidates:
            # Conservative substring matching; avoid broad matches for short names.
            candidates = [asset for asset_key, paths in asset_index.items()
                          if len(asset_key) >= 4 and (key in asset_key or asset_key in key)
                          for asset in paths[:3]][:MAX_MATCHES_PER_FILE]
        if candidates:
            matches.append({
                "field": ref["field"],
                "value": value,
                "asset_paths": candidates[:5],
            })
    report["matched_reference_count"] += len(matches)
    if len(report["config_entries"]) < MAX_REPORT_ENTRIES:
        report["config_entries"].append({
            "file": rel,
            "top_level_keys": list(data.keys())[:100] if isinstance(data, dict) else [],
            "reference_values": unique_refs[:MAX_VALUES_PER_FILE],
            "asset_matches": matches[:MAX_MATCHES_PER_FILE],
        })
    for match in matches:
        if len(report["matched_asset_examples"]) < 500:
            report["matched_asset_examples"].append({
                "config_file": rel,
                "field": match["field"],
                "value": match["value"],
                "asset_paths": match["asset_paths"],
            })

report["top_level_key_frequency"] = report["top_level_key_frequency"].most_common(150)
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "asset_file_count": report["asset_file_count"],
    "bytes_file_count": report["bytes_file_count"],
    "json_config_count": report["json_config_count"],
    "non_json_count": report["non_json_count"],
    "reference_value_count": report["reference_value_count"],
    "matched_reference_count": report["matched_reference_count"],
    "top_level_key_frequency": report["top_level_key_frequency"][:40],
    "config_entry_count": len(report["config_entries"]),
    "matched_asset_examples": report["matched_asset_examples"][:40],
    "report_file": str(OUT),
    "report_size_bytes": OUT.stat().st_size,
}, ensure_ascii=False, indent=2))
