#!/usr/bin/env python3
"""Correlate plant Sprite objects with SpriteAtlas entries and SpriteAtlas object PPtrs."""
import json
import re
from pathlib import Path


def norm(value):
    return re.sub(r"[^a-z0-9\\u4e00-\\u9fff]+", "", str(value).lower())


def ref_key(collection, path_id):
    if path_id in (None, "", 0, "0"):
        return None
    return (str(collection or "").replace("\\\\", "/").lower(), str(path_id))


def sprite_key(obj):
    return (str(obj.get("assets_file") or "").replace("\\\\", "/").lower(),
            str(obj.get("path_id")))


def atlas_entry_key(record):
    packed = record.get("packed_sprite_ref") or {}
    atlas_object = record.get("atlas_object_ref") or {}
    identity = ref_key(atlas_object.get("m_Collection"), atlas_object.get("m_PathID"))
    if identity is None:
        identity = (str(record.get("atlas_file") or "").replace("\\\\", "/").lower(),
                    str(record.get("atlas_name") or ""))
    return (identity, str(record.get("atlas_index")),
            str(packed.get("m_Collection") or "").lower(), str(packed.get("m_PathID") or ""))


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
        packed_key = ref_key(packed.get("m_Collection"), packed.get("m_PathID"))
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
        if packed_key:
            atlas_by_ref.setdefault(packed_key, {})[atlas_entry_key(record)] = record
        name_key = norm(entry.get("sprite_name"))
        if name_key:
            atlas_by_name.setdefault(name_key, {})[atlas_entry_key(record)] = record

plants = []
totals = {
    "direct_path_id_entry_links": 0,
    "sprite_atlas_pointer_links": 0,
    "unique_name_fallback_entry_candidates": 0,
    "ambiguous_name_fallback_names": 0,
    "unmatched_sprite_objects": 0,
}
for plant in objects.get("plants", []):
    entry_links = {}
    atlas_object_links = {}
    unmatched = []

    for obj in plant.get("sprite_objects", []):
        obj_key = sprite_key(obj)
        obj_ref = ref_key(obj.get("assets_file"), obj.get("path_id"))
        direct = list(atlas_by_ref.get(obj_ref, {}).values()) if obj_ref else []
        for match in direct:
            link_key = (obj_key, atlas_entry_key(match))
            entry_links[link_key] = {
                "sprite_object_name": obj.get("sprite_name"),
                "sprite_path_id": obj.get("path_id"),
                "sprite_assets_file": obj.get("assets_file"),
                "sprite_atlas_refs": obj.get("atlas_refs", []),
                **match,
                "link_basis": "exact packed Sprite PPtr collection + PathID",
                "confidence": "high",
            }
        if not direct:
            unmatched.append(obj)

        for atlas_ref in obj.get("atlas_refs", []):
            atlas_key = ref_key(atlas_ref.get("assets_file") or obj.get("assets_file"),
                                atlas_ref.get("path_id"))
            if not atlas_key or atlas_key not in atlas_by_object_ref:
                continue
            object_link_key = (obj_key, atlas_key)
            atlas_object_links[object_link_key] = {
                "sprite_object_name": obj.get("sprite_name"),
                "sprite_path_id": obj.get("path_id"),
                "sprite_assets_file": obj.get("assets_file"),
                "sprite_atlas_ref": atlas_ref,
                **atlas_by_object_ref[atlas_key],
                "link_basis": "exact Sprite.m_SpriteAtlas PPtr collection + PathID",
                "confidence": "medium",
            }

    totals["direct_path_id_entry_links"] += len(entry_links)
    totals["sprite_atlas_pointer_links"] += len(atlas_object_links)

    # Name fallback is aggregated by normalized Sprite name and unique serialized
    # Atlas entry. Repeated Sprite instances and duplicate AssetRipper export aliases
    # must not inflate the apparent number of relationships.
    objects_by_name = {}
    for obj in unmatched:
        name_key = norm(obj.get("sprite_name"))
        if name_key:
            objects_by_name.setdefault(name_key, {})[sprite_key(obj)] = obj

    fallback_links = {}
    fallback_matched_objects = set()
    ambiguous_names = 0
    for name_key, same_name_objects in objects_by_name.items():
        matches = list(atlas_by_name.get(name_key, {}).values())
        if not matches:
            continue
        if len(matches) > 1:
            ambiguous_names += 1
        fallback_matched_objects.update(same_name_objects)
        sample_obj = next(iter(same_name_objects.values()))
        for match in matches:
            key = (name_key, atlas_entry_key(match))
            fallback_links[key] = {
                "sprite_object_name": sample_obj.get("sprite_name"),
                "normalized_sprite_name": name_key,
                "matched_sprite_object_count": len(same_name_objects),
                "matched_sprite_path_ids_sample": [
                    x.get("path_id") for x in list(same_name_objects.values())[:50]
                ],
                **match,
                "link_basis": "normalized exact name only; no serialized PPtr relationship",
                "confidence": "low",
                "ambiguous_name_mapping": len(matches) > 1,
            }

    unmatched_count = len(unmatched) - len(fallback_matched_objects)
    totals["unique_name_fallback_entry_candidates"] += len(fallback_links)
    totals["ambiguous_name_fallback_names"] += ambiguous_names
    totals["unmatched_sprite_objects"] += unmatched_count

    combined = list(entry_links.values()) + list(atlas_object_links.values()) + list(fallback_links.values())
    combined.sort(key=lambda x: (
        0 if x.get("confidence") == "high" else 1 if x.get("confidence") == "medium" else 2,
        x.get("atlas_name") or "",
        x.get("sprite_name") or "",
        str(x.get("sprite_path_id")),
        str(x.get("atlas_index")),
    ))
    plants.append({
        "plant_type": plant.get("plant_type"),
        "plant_id": plant.get("plant_id"),
        "raw_sprite_candidate_count": plant.get("sprite_object_count", 0),
        "unique_sprite_object_count": len({sprite_key(x) for x in plant.get("sprite_objects", [])}),
        "direct_path_id_entry_link_count": len(entry_links),
        "sprite_atlas_pointer_link_count": len(atlas_object_links),
        "unique_name_fallback_entry_candidate_count": len(fallback_links),
        "ambiguous_name_fallback_name_count": ambiguous_names,
        "unmatched_sprite_object_count": unmatched_count,
        "sprite_atlas_object_links": list(atlas_object_links.values())[:500],
        "atlas_linked_sprites": combined[:2000],
    })

report = {
    "plant_count": len(plants),
    "plants_with_atlas_entry_links": sum(bool(p["atlas_linked_sprites"]) for p in plants),
    "plants_with_sprite_atlas_pointer_links": sum(bool(p["sprite_atlas_object_links"]) for p in plants),
    "total_direct_path_id_entry_links": sum(p["direct_path_id_entry_link_count"] for p in plants),
    "total_sprite_atlas_pointer_links": sum(p["sprite_atlas_pointer_link_count"] for p in plants),
    "total_unique_name_fallback_entry_candidates": sum(p["unique_name_fallback_entry_candidate_count"] for p in plants),
    "total_ambiguous_name_fallback_names": sum(p["ambiguous_name_fallback_name_count"] for p in plants),
    "total_unmatched_sprite_objects": sum(p["unmatched_sprite_object_count"] for p in plants),
    "unique_sprite_atlas_objects_referenced": len(atlas_by_object_ref),
    "sprite_atlas_objects": list(atlas_by_object_ref.values()),
    "link_method_counts": totals,
    "plants": plants,
    "limitations": [
        "High-confidence entry links require exact equality of packed Sprite PPtr collection and PathID.",
        "Medium-confidence links resolve Sprite.m_SpriteAtlas directly to a serialized SpriteAtlas object; they establish atlas ownership/reference, not a specific packed entry.",
        "Low-confidence fallback candidates are deduplicated by normalized Sprite name and serialized Atlas entry; they are not proof of object identity or runtime use.",
        "Name fallback candidates mapping one name to multiple entries are explicitly marked ambiguous.",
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
    "total_direct_path_id_entry_links": report["total_direct_path_id_entry_links"],
    "total_sprite_atlas_pointer_links": report["total_sprite_atlas_pointer_links"],
    "total_unique_name_fallback_entry_candidates": report["total_unique_name_fallback_entry_candidates"],
    "total_ambiguous_name_fallback_names": report["total_ambiguous_name_fallback_names"],
    "total_unmatched_sprite_objects": report["total_unmatched_sprite_objects"],
    "link_method_counts": totals,
    "report": "unity-plant-sprite-atlas-correlation-report.json",
}, ensure_ascii=False, indent=2))
