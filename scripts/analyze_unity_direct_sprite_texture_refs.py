#!/usr/bin/env python3
"""Resolve animation-bound Sprite objects that are not represented by SpriteAtlas entries."""
from collections import Counter, defaultdict
from pathlib import Path
import json

BINDINGS = Path("unity-animation-sprite-binding-report.json")
RAW_INDEX = Path("unity-raw-object-index-report.json")
ATLAS_REPORT = Path("unity-sprite-atlas-map-report.json")
OUT = Path("unity-animation-direct-sprite-texture-report.json")


def load(path):
    if not path.is_file():
        raise SystemExit(f"Required report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def identity(collection, path_id):
    if collection is None or path_id in (None, "", 0, "0"):
        return None
    return (str(collection).replace("\\", "/").casefold(), str(path_id))


def main():
    bindings = load(BINDINGS)
    raw = load(RAW_INDEX)
    atlas = load(ATLAS_REPORT)

    sprite_objects = {}
    texture_objects = {}
    for obj in raw.get("target_objects", []):
        key = identity(obj.get("assets_file"), obj.get("path_id"))
        if key is None:
            continue
        if obj.get("type") == "Sprite":
            sprite_objects.setdefault(key, []).append(obj)
        elif obj.get("type") == "Texture2D":
            texture_objects.setdefault(key, []).append(obj)

    atlas_sprite_refs = set()
    for report in atlas.get("atlas_reports", []):
        for entry in report.get("sprite_entries", []):
            ref = entry.get("packed_sprite_entry") or {}
            key = identity(ref.get("m_Collection"), ref.get("m_PathID"))
            if key:
                atlas_sprite_refs.add(key)

    rows = []
    statuses = Counter()
    unique_sprite_keys = set()
    unique_texture_keys = set()
    for binding in bindings.get("rows", []):
        sprite_key = None
        object_ref = binding.get("initial_sprite_object_key") or []
        if isinstance(object_ref, list) and len(object_ref) == 2:
            sprite_key = identity(object_ref[0], object_ref[1])
        if sprite_key is None:
            continue
        unique_sprite_keys.add(sprite_key)
        if sprite_key in atlas_sprite_refs:
            statuses["atlas_backed"] += 1
            continue

        candidates = sprite_objects.get(sprite_key, [])
        row = {
            "controller": binding.get("controller_name"),
            "clip": binding.get("clip_name"),
            "sprite_name": binding.get("initial_sprite_name"),
            "sprite_object": {"assets_file": object_ref[0], "path_id": str(object_ref[1])},
            "relative_paths": binding.get("candidate_relative_paths", []),
        }
        if len(candidates) != 1:
            row["status"] = "sprite_object_missing" if not candidates else "ambiguous_sprite_object_identity"
            statuses[row["status"]] += 1
            rows.append(row)
            continue

        sprite = candidates[0]
        render_fields = (sprite.get("sprite_render_data") or {}).get("fields", {})
        texture_ref = render_fields.get("texture") or {}
        texture_key = identity(sprite.get("assets_file"), texture_ref.get("path_id")) if texture_ref.get("file_id", "0") in ("0", 0) else None
        if texture_key is None:
            row.update(status="null_or_external_texture_reference", texture_ref=texture_ref or None)
            statuses[row["status"]] += 1
            rows.append(row)
            continue

        texture_candidates = texture_objects.get(texture_key, [])
        row["texture_ref"] = {"assets_file": texture_key[0], "path_id": texture_key[1]}
        row["sprite_rect"] = (sprite.get("sprite_serialized_identity") or {}).get("m_Rect")
        row["sprite_mesh"] = sprite.get("sprite_mesh")
        if len(texture_candidates) != 1:
            row["status"] = "texture_object_missing" if not texture_candidates else "ambiguous_texture_object_identity"
            statuses[row["status"]] += 1
            rows.append(row)
            continue

        texture = texture_candidates[0]
        fields = texture.get("top_level_fields", {})
        row.update(
            status="direct_texture_resolved",
            texture_name=fields.get("m_Name"),
            texture_width=fields.get("m_Width"),
            texture_height=fields.get("m_Height"),
        )
        unique_texture_keys.add(texture_key)
        statuses[row["status"]] += 1
        rows.append(row)

    report = {
        "animation_binding_row_count": len(bindings.get("rows", [])),
        "unique_animation_sprite_object_count": len(unique_sprite_keys),
        "atlas_backed_binding_count": statuses.get("atlas_backed", 0),
        "direct_sprite_binding_count": sum(1 for row in rows if row.get("status") == "direct_texture_resolved"),
        "unique_direct_texture_count": len(unique_texture_keys),
        "status_counts": dict(statuses),
        "direct_sprite_records": rows,
        "limitations": [
            "Only Sprite objects present in the serialized animation PPtr binding report are considered.",
            "Direct texture references are resolved by exact local assets-file and PathID identity; external-file PPtrs are not guessed.",
            "This report resolves source Texture2D identity and Sprite rect metadata; it does not yet decode or crop these direct Sprite textures."
        ],
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: report[key] for key in (
        "animation_binding_row_count", "unique_animation_sprite_object_count",
        "atlas_backed_binding_count", "direct_sprite_binding_count",
        "unique_direct_texture_count", "status_counts"
    )}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
