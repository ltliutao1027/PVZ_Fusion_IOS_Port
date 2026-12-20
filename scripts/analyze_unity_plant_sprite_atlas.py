#!/usr/bin/env python3
"""Cross-correlate plant Sprite object candidates with SpriteAtlas entries by normalized name."""
import json, re
from pathlib import Path

def norm(value):
    return re.sub(r"[^a-z0-9\\u4e00-\\u9fff]+", "", str(value).lower())

objects = json.loads(Path("unity-plant-sprite-object-correlation-report.json").read_text(encoding="utf-8"))
atlas = json.loads(Path("unity-sprite-atlas-map-report.json").read_text(encoding="utf-8"))
atlas_by_name = {}
for report in atlas.get("atlas_reports", []):
    for entry in report.get("sprite_entries", []):
        name = entry.get("sprite_name")
        key = norm(name)
        if key:
            atlas_by_name.setdefault(key, []).append({
                "atlas_file": report.get("file"),
                "atlas_name": report.get("name"),
                "sprite_name": name,
                "atlas_index": entry.get("index"),
                "texture_ref": entry.get("texture_ref"),
                "alpha_texture_ref": entry.get("alpha_texture_ref"),
                "texture_rect": entry.get("texture_rect"),
                "png_candidates": entry.get("png_candidates", [])
            })

plants = []
total_hits = 0
for plant in objects.get("plants", []):
    linked = []
    for obj in plant.get("sprite_objects", []):
        key = norm(obj.get("sprite_name"))
        matches = atlas_by_name.get(key, [])
        for m in matches:
            linked.append({
                "sprite_object_name": obj.get("sprite_name"),
                "sprite_path_id": obj.get("path_id"),
                "sprite_assets_file": obj.get("assets_file"),
                "sprite_atlas_refs": obj.get("atlas_refs", []),
                **m,
                "link_basis": "normalized exact name match between raw Sprite object and SpriteAtlas entry"
            })
    linked.sort(key=lambda x: (x.get("atlas_name") or "", x.get("sprite_name") or "", str(x.get("sprite_path_id"))))
    total_hits += len(linked)
    plants.append({
        "plant_type": plant.get("plant_type"),
        "plant_id": plant.get("plant_id"),
        "raw_sprite_candidate_count": plant.get("sprite_object_count", 0),
        "atlas_link_count": len(linked),
        "atlas_linked_sprites": linked[:300]
    })

report = {
    "plant_count": len(plants),
    "plants_with_atlas_links": sum(bool(p["atlas_linked_sprites"]) for p in plants),
    "total_atlas_links": total_hits,
    "plants": plants,
    "limitations": [
        "Links are based on normalized exact sprite-name equality; duplicate names can yield multiple atlas entries.",
        "This establishes a name cross-link, not proof the runtime plant renderer selects the Sprite.",
        "Atlas texture references and rectangles are retained as candidates; references may remain unresolved."
    ]
}
Path("unity-plant-sprite-atlas-correlation-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "plant_count": report["plant_count"],
    "plants_with_atlas_links": report["plants_with_atlas_links"],
    "total_atlas_links": report["total_atlas_links"],
    "report": "unity-plant-sprite-atlas-correlation-report.json"
}, ensure_ascii=False, indent=2))
