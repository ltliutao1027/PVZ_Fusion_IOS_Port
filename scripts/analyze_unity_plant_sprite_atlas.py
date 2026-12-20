#!/usr/bin/env python3
"""Correlate plant Sprite objects with SpriteAtlas entries using PPtr identity first."""
import json
import re
from pathlib import Path


def norm(value):
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", str(value).lower())


def ref_key(collection, path_id):
    if path_id in (None, "", 0, "0"):
        return None
    return (str(collection or "").replace("\\", "/").lower(), str(path_id))


objects = json.loads(Path("unity-plant-sprite-object-correlation-report.json").read_text(encoding="utf-8"))
atlas = json.loads(Path("unity-sprite-atlas-map-report.json").read_text(encoding="utf-8"))

atlas_by_ref = {}
atlas_by_name = {}
for report in atlas.get("atlas_reports", []):
    for entry in report.get("sprite_entries", []):
        packed = entry.get("packed_sprite_entry") or {}
        key = ref_key(packed.get("m_Collection"), packed.get("m_PathID"))
        record = {
            "atlas_file": report.get("file"),
            "atlas_name": report.get("name"),
            "sprite_name": entry.get("sprite_name"),
            "atlas_index": entry.get("index"),
            "packed_sprite_ref": packed,
            "texture_ref": entry.get("texture_ref"),
            "alpha_texture_ref": entry.get("alpha_texture_ref"),
            "texture_rect": entry.get("texture_rect"),
            "png_candidates": entry.get("png_candidates", []),
        }
        if key:
            atlas_by_ref.setdefault(key, []).append(record)
        name_key = norm(entry.get("sprite_name"))
        if name_key:
            atlas_by_name.setdefault(name_key, []).append(record)

plants = []
totals = {"direct_path_id": 0, "normalized_name_fallback": 0, "unmatched_sprite_objects": 0}
for plant in objects.get("plants", []):
    linked = []
    unmatched = []
    for obj in plant.get("sprite_objects", []):
        obj_key = ref_key(obj.get("assets_file"), obj.get("path_id"))
        direct = atlas_by_ref.get(obj_key, []) if obj_key else []
        if direct:
            for match in direct:
                linked.append({
                    "sprite_object_name": obj.get("sprite_name"),
                    "sprite_path_id": obj.get("path_id"),
                    "sprite_assets_file": obj.get("assets_file"),
                    "sprite_atlas_refs": obj.get("atlas_refs", []),
                    **match,
                    "link_basis": "exact packed Sprite PPtr collection + PathID",
                    "confidence": "high",
                })
                totals["direct_path_id"] += 1
        else:
            unmatched.append(obj)

    # Name fallback is intentionally separate and only used when PPtr identity did not resolve.
    for obj in unmatched:
        matches = atlas_by_name.get(norm(obj.get("sprite_name")), [])
        if matches:
            for match in matches:
                linked.append({
                    "sprite_object_name": obj.get("sprite_name"),
                    "sprite_path_id": obj.get("path_id"),
                    "sprite_assets_file": obj.get("assets_file"),
                    "sprite_atlas_refs": obj.get("atlas_refs", []),
                    **match,
                    "link_basis": "normalized exact name fallback; no packed PPtr identity match",
                    "confidence": "low",
                })
                totals["normalized_name_fallback"] += 1
        else:
            totals["unmatched_sprite_objects"] += 1

    linked.sort(key=lambda x: (
        0 if x.get("confidence") == "high" else 1,
        x.get("atlas_name") or "",
        x.get("sprite_name") or "",
        str(x.get("sprite_path_id")),
    ))
    plants.append({
        "plant_type": plant.get("plant_type"),
        "plant_id": plant.get("plant_id"),
        "raw_sprite_candidate_count": plant.get("sprite_object_count", 0),
        "atlas_link_count": len(linked),
        "direct_path_id_link_count": sum(x.get("confidence") == "high" for x in linked),
        "name_fallback_link_count": sum(x.get("confidence") == "low" for x in linked),
        "unmatched_sprite_object_count": sum(
            not any(str(x.get("sprite_path_id")) == str(o.get("path_id")) for x in linked)
            for o in plant.get("sprite_objects", [])
        ),
        "atlas_linked_sprites": linked[:500],
    })

report = {
    "plant_count": len(plants),
    "plants_with_atlas_links": sum(bool(p["atlas_linked_sprites"]) for p in plants),
    "total_atlas_links": sum(p["atlas_link_count"] for p in plants),
    "link_method_counts": totals,
    "plants": plants,
    "limitations": [
        "High-confidence links require exact equality of packed Sprite PPtr collection and PathID.",
        "Low-confidence fallback links use normalized exact names only when no PPtr identity match exists.",
        "A serialized atlas reference establishes an asset relationship, not proof of runtime renderer selection.",
        "Some Unity builds may use collection aliases; unresolved references remain unmatched rather than guessed.",
    ],
}
Path("unity-plant-sprite-atlas-correlation-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(json.dumps({
    "plant_count": report["plant_count"],
    "plants_with_atlas_links": report["plants_with_atlas_links"],
    "total_atlas_links": report["total_atlas_links"],
    "link_method_counts": totals,
    "report": "unity-plant-sprite-atlas-correlation-report.json",
}, ensure_ascii=False, indent=2))
