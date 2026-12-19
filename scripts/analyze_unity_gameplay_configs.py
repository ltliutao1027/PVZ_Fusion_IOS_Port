#!/usr/bin/env python3
"""Extract gameplay configuration values from AssetRipper-exported Unity .bytes files."""
import json
from collections import Counter
from pathlib import Path

ROOT = Path("work/primary-export")
OUT = Path("unity-gameplay-config-report.json")
if not ROOT.is_dir():
    raise SystemExit(f"Missing AssetRipper export directory: {ROOT}")

def load_json(path):
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8"):
        try:
            return json.loads(raw.decode(encoding))
        except (UnicodeDecodeError, json.JSONDecodeError):
            pass
    return None

def walk_values(value, path="$"):
    if isinstance(value, dict):
        yield path, value
        for key, child in value.items():
            yield from walk_values(child, f"{path}.{key}")
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from walk_values(child, f"{path}[{i}]")

files = sorted(ROOT.rglob("*.bytes"))
parsed = []
errors = []
key_counts = Counter()
level_files = []
iz_files = []
fusion_candidates = []
plant_data_candidates = []
other_gameplay = []

for file in files:
    data = load_json(file)
    rel = file.relative_to(ROOT).as_posix()
    if data is None:
        errors.append({"file": rel, "reason": "not-readable-json"})
        continue
    parsed.append(rel)
    top_keys = list(data.keys()) if isinstance(data, dict) else []
    key_counts.update(top_keys)
    lower = rel.lower()
    if "/leveldata/" in lower or "/leveldata" in lower:
        level_files.append({"file": rel, "data": data})
    elif "/izleveldata/" in lower:
        iz_files.append({"file": rel, "data": data})

    serialized = json.dumps(data, ensure_ascii=False).lower()
    if any(term in lower for term in ("fusion", "recipe", "mix")) or any(
        term in serialized for term in ("fusionrecipe", "fusion_recipes", "plantfusion", "mixrecipe")
    ):
        fusion_candidates.append({"file": rel, "data": data})
    if any(term in lower for term in ("plant", "zombie", "bullet")):
        plant_data_candidates.append({"file": rel, "data": data})
    if any(k in top_keys for k in ("zombiesToAppear", "zombietTypes", "plants", "spawnDatas", "spawnData")):
        other_gameplay.append({"file": rel, "data": data})

def summarize(records):
    out = []
    for rec in records:
        data = rec["data"]
        entry = {"file": rec["file"], "top_level_keys": list(data.keys()) if isinstance(data, dict) else [],
                 "data": data}
        out.append(entry)
    return out

# Keep complete level payloads: they contain exact spawn type IDs, preset plants,
# wave settings, starting sun, and difficulty multipliers.
report = {
    "source_root": str(ROOT),
    "bytes_file_count": len(files),
    "json_parsed_count": len(parsed),
    "non_json_count": len(errors),
    "top_level_key_frequency": key_counts.most_common(100),
    "leveldata_file_count": len(level_files),
    "leveldata": summarize(level_files),
    "izleveldata_file_count": len(iz_files),
    "izleveldata": summarize(iz_files),
    "fusion_candidate_file_count": len(fusion_candidates),
    "fusion_candidates": summarize(fusion_candidates),
    "plant_zombie_bullet_candidate_file_count": len(plant_data_candidates),
    "plant_zombie_bullet_candidates": summarize(plant_data_candidates),
    "other_gameplay_config_file_count": len(other_gameplay),
    "other_gameplay_configs": summarize(other_gameplay),
    "parse_errors": errors[:200],
    "limitations": [
        "This report preserves parsed .bytes JSON values as exported; it does not infer undocumented enum meanings.",
        "A fusion recipe is reported only if an exported configuration file or its content identifies one."
    ]
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "bytes_file_count": len(files), "json_parsed_count": len(parsed),
    "leveldata_file_count": len(level_files), "izleveldata_file_count": len(iz_files),
    "fusion_candidate_file_count": len(fusion_candidates),
    "plant_zombie_bullet_candidate_file_count": len(plant_data_candidates),
    "other_gameplay_config_file_count": len(other_gameplay),
    "top_keys": key_counts.most_common(30)
}, ensure_ascii=False, indent=2))
