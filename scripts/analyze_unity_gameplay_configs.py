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

# Build normalized indexes for level setup, zombie availability, and plant evolution.
def level_summary(rec):
    data = rec["data"] if isinstance(rec.get("data"), dict) else {}
    zombies = data.get("zombiesToAppear", data.get("zombietTypes", []))
    preset = data.get("prePlant", data.get("plants", []))
    plant_ids = []
    if isinstance(preset, list):
        for plant in preset:
            if isinstance(plant, dict):
                plant_ids.append(plant.get("thePlantType", plant.get("plantType")))
    wave_keys = {}
    for key, value in data.items():
        low = str(key).lower()
        if "wave" in low or "spawn" in low:
            wave_keys[key] = value
    return {
        "file": rec["file"],
        "level": data.get("level", data.get("levelNumber")),
        "level_type": data.get("levelType"),
        "scene_type": data.get("sceneType"),
        "max_wave": data.get("maxWave"),
        "starting_sun": data.get("theSun"),
        "zombie_type_ids": zombies if isinstance(zombies, list) else [],
        "available_zombie_type_count": len(zombies) if isinstance(zombies, list) else 0,
        "preset_plant_count": len(preset) if isinstance(preset, list) else 0,
        "preset_plant_type_ids": sorted({x for x in plant_ids if isinstance(x, int)}),
        "usable_plant_ids": data.get("usePlant", []),
        "wave_timing_and_spawn_fields": wave_keys,
        "zombie_health_multiplier": data.get("zombieHealthMultiplier"),
        "zombie_speed_adder": data.get("zombieSpeedAdder"),
    }

level_summaries = [level_summary(x) for x in level_files]
izlevel_summaries = [level_summary(x) for x in iz_files]

# Expand PlantEvolutionData into a compact, queryable route/stage index.
evolution_index = []
for rec in plant_data_candidates:
    if "PlantEvolutionData" not in rec["file"]:
        continue
    roots = rec["data"].get("plants", []) if isinstance(rec["data"], dict) else []
    for plant in roots if isinstance(roots, list) else []:
        if not isinstance(plant, dict):
            continue
        value = plant.get("value", {})
        routes = value.get("routes", []) if isinstance(value, dict) else []
        for route in routes if isinstance(routes, list) else []:
            stages = route.get("stages", []) if isinstance(route, dict) else []
            evolution_index.append({
                "base_plant": value.get("basePlant", plant.get("key")),
                "route_name": route.get("routeName"),
                "stage_costs": route.get("stageCost", []),
                "stages": stages,
            })

# Search exported assets (not only .bytes) for the ScriptableObject type and
# recipe field names. PlantFusionRecipes is a ScriptableObject whose serialized
# recipe list may be exported separately from JSON configuration files.
fusion_asset_candidates = []
fusion_tokens = (b"PlantFusionRecipes", b"PlantFusionRecipes.Recipe")
for file in sorted(ROOT.rglob("*")):
    if not file.is_file() or file.suffix.lower() not in (".asset", ".prefab", ".unity", ".json", ".bytes", ".yaml", ".yml", ".txt", ".cs"):
        continue
    try:
        if file.stat().st_size > 20 * 1024 * 1024:
            continue
        raw = file.read_bytes()
    except OSError:
        continue
    if any(token in raw for token in fusion_tokens):
        sample = raw[:20000].decode("utf-8", errors="replace")
        fusion_asset_candidates.append({
            "file": file.relative_to(ROOT).as_posix(),
            "size_bytes": len(raw),
            "contains_plant_fusion_type": True,
            "contains_recipe_field_names": all(x in raw for x in (b"incoming", b"existing", b"result")),
            "text_excerpt": sample[:4000],
        })

report.update({
    "level_summaries": level_summaries,
    "izlevel_summaries": izlevel_summaries,
    "plant_evolution_route_count": len(evolution_index),
    "plant_evolution_routes": evolution_index,
    "fusion_asset_candidate_count": len(fusion_asset_candidates),
    "fusion_asset_candidates": fusion_asset_candidates,
})

OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "bytes_file_count": len(files), "json_parsed_count": len(parsed),
    "leveldata_file_count": len(level_files), "izleveldata_file_count": len(iz_files),
    "fusion_candidate_file_count": len(fusion_candidates),
    "plant_zombie_bullet_candidate_file_count": len(plant_data_candidates),
    "other_gameplay_config_file_count": len(other_gameplay),
    "top_keys": key_counts.most_common(30)
}, ensure_ascii=False, indent=2))
