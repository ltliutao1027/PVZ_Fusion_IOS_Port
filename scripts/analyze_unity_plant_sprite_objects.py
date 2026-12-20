#!/usr/bin/env python3
"""Correlate NewPVZ plant names with raw Unity Sprite objects and atlas references."""
import json
import re
from pathlib import Path

catalog = json.loads(Path("il2cpp-plant-runtime-catalog-report.json").read_text(encoding="utf-8"))
raw = json.loads(Path("unity-raw-object-index-report.json").read_text(encoding="utf-8"))
correlation = json.loads(Path("unity-plant-asset-correlation-report.json").read_text(encoding="utf-8"))


def norm(value):
    return re.sub(r"[^a-z0-9\\u4e00-\\u9fff]+", "", str(value).lower())


plants = []
for plant in correlation["plants"]:
    terms = [norm(plant["plant_type"])] + [
        norm(alias) for alias in plant.get("aliases", []) if norm(alias)
    ]
    terms = [term for term in terms if len(term) >= 4]
    matches = []

    for obj in raw.get("target_objects", []):
        if obj.get("type") != "Sprite":
            continue
        fields = obj.get("top_level_fields", {})
        name = fields.get("m_Name", "")
        normalized_name = norm(name)
        if not normalized_name:
            continue
        hit_terms = [term for term in terms if term in normalized_name]
        if not hit_terms:
            continue

        atlas_refs = [
            ref for ref in obj.get("pointer_refs", [])
            if ref.get("field_path") == "$.m_SpriteAtlas"
        ]
        matches.append({
            "sprite_name": name,
            "path_id": obj.get("path_id"),
            "assets_file": obj.get("assets_file"),
            "byte_size": obj.get("byte_size"),
            "matched_terms": hit_terms,
            "atlas_refs": atlas_refs,
            "match_kind": "exact_name" if normalized_name in terms else "name_contains_plant_term",
        })

    matches.sort(key=lambda item: (
        item["match_kind"] != "exact_name",
        item["sprite_name"],
        str(item["path_id"]),
    ))
    # Keep every matched Sprite object. The previous 100-item cap silently hid
    # candidates from downstream atlas correlation and made unmatched totals incomplete.
    plants.append({
        "plant_type": plant["plant_type"],
        "plant_id": plant["id"],
        "sprite_object_count": len(matches),
        "indexed_sprite_object_count": len(matches),
        "sprite_objects": matches,
    })

report = {
    "plant_count": len(plants),
    "plants_with_sprite_objects": sum(bool(plant["sprite_objects"]) for plant in plants),
    "total_sprite_candidates": sum(plant["sprite_object_count"] for plant in plants),
    "total_indexed_sprite_objects": sum(plant["indexed_sprite_object_count"] for plant in plants),
    "sprite_objects_truncated": False,
    "plants": plants,
    "limitations": [
        "Sprite name correlation is heuristic; object names may denote component fragments rather than whole-plant previews.",
        "Atlas PPtr references are retained for downstream linkage; path IDs need resolution against serialized files.",
        "A Sprite may match more than one plant term or plant alias; per-plant candidate totals are not necessarily globally unique.",
    ],
}
Path("unity-plant-sprite-object-correlation-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(json.dumps({
    "plant_count": report["plant_count"],
    "plants_with_sprite_objects": report["plants_with_sprite_objects"],
    "total_sprite_candidates": report["total_sprite_candidates"],
    "total_indexed_sprite_objects": report["total_indexed_sprite_objects"],
    "sprite_objects_truncated": report["sprite_objects_truncated"],
    "report": "unity-plant-sprite-object-correlation-report.json",
}, ensure_ascii=False, indent=2))
