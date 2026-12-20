#!/usr/bin/env python3
"""Correlate plant Sprite objects with SpriteAtlas entries and SpriteAtlas object PPtrs."""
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
atlas_by_object_ref = {}
for report in atlas.get("atlas_reports", []):
    atlas_object = report.get("atlas_object_ref") or {}
    atlas_object_key = ref_key(atlas_object.get("m_Collection"), atlas_object.get("m_PathID"))
    atlas_summary = {
        "atlas_file": report.get("file"),
        "atlas_name": report.get("name"),
        "atlas_object_ref": atlas_object or None,
        "sprite_name_count": report.get("sprite_name_count", 0),
        "packed_sprite_count": report.get("packed_sprite_count", 0),
    }
    if atlas_object_key:
        # AssetRipper may export one serialized SpriteAtlas under several paths.
        # Merge those export aliases so a single Unity object is never counted repeatedly.
        group = atlas_by_object_ref.setdefault(atlas_object_key, {
            "atlas_name": report.get("name"),
            "atlas_object_ref": atlas_object,
            "atlas_files": [],
            "sprite_name_count": report.get("sprite_name_count", 0),
            "packed_sprite_count": report.get("packed_sprite_count", 0),
        })
        if report.get("file") not in group["atlas_files"]:
            group["atlas_files"].append(report.get("file"))
    for entry in report.get("sprite_entries", []):
        packed = entry.get("packed_sprite_entry") or {}
        key = ref_key(packed.get("m_Collection"), packed.get("m_PathID"))
        record = {
            **atlas_summary,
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
totals = {
    "direct_path_id_entry_links": 0,
    "sprite_atlas_pointer_links": 0,
    "normalized_name_fallback_entry_links": 0,
    "unmatched_sprite_objects": 0,
}
for plant in objects.get("plants", []):
    entry_links = []
    atlas_object_links = []
    unmatched = []
    for obj in plant.get("sprite_objects", []):
        obj_key = ref_key(obj.get("assets_file"), obj.get("path_id"))
        direct = atlas_by_ref.get(obj_key, []) if obj_key else []
        if direct:
            for match in direct:
                entry_links.append({
                    "sprite_object_name": obj.get("sprite_name"),
                    "sprite_path_id": obj.get("path_id"),
                    "sprite_assets_file": obj.get("assets_file"),
                    "sprite_atlas_refs": obj.get("atlas_refs", []),
                    **match,
                    "link_basis": "exact packed Sprite PPtr collection + PathID",
                    "confidence": "high",
                })
                totals["direct_path_id_entry_links"] += 1
        else:
            unmatched.append(obj)

        for atlas_ref in obj.get("atlas_refs", []):
            atlas_key = ref_key(atlas_ref.get("assets_file") or obj.get("assets_file"), atlas_ref.get("path_id"))
            if not atlas_key:
                continue
            match = atlas_by_object_ref.get(atlas_key)
            if match:
                atlas_object_links.append({
                    "sprite_object_name": obj.get("sprite_name"),
                    "sprite_path_id": obj.get("path_id"),
                    "sprite_assets_file": obj.get("assets_file"),
                    "sprite_atlas_ref": atlas_ref,
                    **match,
                    "link_basis": "exact Sprite.m_SpriteAtlas PPtr collection + PathID",
                    "confidence": "medium",
                })

    # Name fallback is only retained when neither exact packed identity nor an atlas-object
    # PPtr can establish a relationship for this Sprite object.
    # One Sprite may reference several Atlas objects; count unique Sprite→Atlas pairs.
    unique_atlas_links = {}
    for link in atlas_object_links:
        key = (str(link.get("sprite_assets_file")), str(link.get("sprite_path_id")),
               str((link.get("sprite_atlas_ref") or {}).get("path_id")))
        unique_atlas_links[key] = link
    atlas_object_links = list(unique_atlas_links.values())
    totals["sprite_atlas_pointer_links"] += len(atlas_object_links)
    linked_path_ids = {str(x.get("sprite_path_id")) for x in entry_links}
    atlas_linked_path_ids = {str(x.get("sprite_path_id")) for x in atlas_object_links}
    for obj in unmatched:
        if str(obj.get("path_id")) in atlas_linked_path_ids:
            continue
        matches = atlas_by_name.get(norm(obj.get("sprite_name")), [])
        if matches:
            for match in matches:
                entry_links.append({
                    "sprite_object_name": obj.get("sprite_name"),
                    "sprite_path_id": obj.get("path_id"),
                    "sprite_assets_file": obj.get("assets_file"),
                    "sprite_atlas_refs": obj.get("atlas_refs", []),
                    **match,
                    "link_basis": "normalized exact name fallback; no serialized PPtr relationship",
                    "confidence": "low",
                })
                totals["normalized_name_fallback_entry_links"] += 1
        else:
            totals["unmatched_sprite_objects"] += 1

    entry_links.sort(key=lambda x: (
        0 if x.get("confidence") == "high" else 1 if x.get("confidence") == "medium" else 2,
        x.get("atlas_name") or "",
        x.get("sprite_name") or "",
        str(x.get("sprite_path_id")),
    ))
    plants.append({
        "plant_type": plant.get("plant_type"),
        "plant_id": plant.get("plant_id"),
        "raw_sprite_candidate_count": plant.get("sprite_object_count", 0),
        "atlas_entry_link_count": len(entry_links),
        "direct_path_id_entry_link_count": sum(x.get("confidence") == "high" for x in entry_links),
        "name_fallback_entry_link_count": sum(x.get("confidence") == "low" for x in entry_links),
        "sprite_atlas_pointer_link_count": len(atlas_object_links),
        "sprite_atlas_object_links": atlas_object_links[:200],
        "atlas_linked_sprites": entry_links[:500],
    })

report = {
    "plant_count": len(plants),
    "plants_with_atlas_entry_links": sum(bool(p["atlas_linked_sprites"]) for p in plants),
    "plants_with_sprite_atlas_pointer_links": sum(bool(p["sprite_atlas_object_links"]) for p in plants),
    "total_atlas_entry_links": sum(p["atlas_entry_link_count"] for p in plants),
    "total_sprite_atlas_pointer_links": sum(p["sprite_atlas_pointer_link_count"] for p in plants),
    "unique_sprite_atlas_objects_referenced": len(atlas_by_object_ref),
    "sprite_atlas_objects": list(atlas_by_object_ref.values()),
    "link_method_counts": totals,
    "plants": plants,
    "limitations": [
        "High-confidence entry links require exact equality of packed Sprite PPtr collection and PathID.",
        "Medium-confidence links resolve Sprite.m_SpriteAtlas directly to a serialized SpriteAtlas object; they establish atlas ownership/reference, not a specific packed entry.",
        "Low-confidence fallback links use normalized exact names only when no serialized PPtr relationship resolves.",
        "A serialized atlas reference establishes an asset relationship, not proof of runtime renderer selection.",
        "Some Unity builds may use collection aliases; unresolved references remain unmatched rather than guessed.",
    ],
}
Path("unity-plant-sprite-atlas-correlation-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(json.dumps({
    "plant_count": report["plant_count"],
    "plants_with_atlas_entry_links": report["plants_with_atlas_entry_links"],
    "plants_with_sprite_atlas_pointer_links": report["plants_with_sprite_atlas_pointer_links"],
    "total_atlas_entry_links": report["total_atlas_entry_links"],
    "total_sprite_atlas_pointer_links": report["total_sprite_atlas_pointer_links"],
    "link_method_counts": totals,
    "report": "unity-plant-sprite-atlas-correlation-report.json",
}, ensure_ascii=False, indent=2))
