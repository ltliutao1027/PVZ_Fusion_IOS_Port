#!/usr/bin/env python3
"""Join unmatched animated Sprite identities to exact serialized Texture2D PPtrs."""
from collections import Counter
from pathlib import Path
import json

ANIMATION = Path("unity-animation-resource-index.json")
RAW = Path("unity-raw-object-index-report.json")
OUT = Path("unity-animation-unmatched-sprite-texture-map.json")

def norm_file(value):
    return str(value or "").replace("\\", "/").casefold()

def identity(collection, path_id):
    if not collection or path_id in (None, "", 0, "0"):
        return None
    return (norm_file(collection), str(path_id))

def nested_fields(value):
    if not isinstance(value, dict):
        return {}
    fields = value.get("fields")
    return fields if isinstance(fields, dict) else value

def rect_values(sprite):
    render = nested_fields(sprite.get("sprite_render_data", {}))
    rect = nested_fields(render.get("texture_rect", {}))
    if not rect:
        rect = nested_fields(sprite.get("sprite_serialized_identity", {}).get("m_Rect", {}))
    aliases = {
        "x": ("x", "m_X"), "y": ("y", "m_Y"),
        "width": ("width", "m_Width"), "height": ("height", "m_Height"),
    }
    result = {}
    for output, names in aliases.items():
        for name in names:
            if rect.get(name) is not None:
                result[output] = rect[name]
                break
    return result if len(result) == 4 else None

def main():
    for path in (ANIMATION, RAW):
        if not path.is_file():
            raise SystemExit(f"Required report missing: {path}")
    animation = json.loads(ANIMATION.read_text(encoding="utf-8"))
    raw = json.loads(RAW.read_text(encoding="utf-8"))
    objects = raw.get("target_objects", [])
    sprite_by_id, texture_by_id = {}, {}
    for obj in objects:
        if not isinstance(obj, dict):
            continue
        key = identity(obj.get("assets_file"), obj.get("path_id"))
        if not key:
            continue
        if obj.get("type") == "Sprite":
            sprite_by_id[key] = obj
        elif obj.get("type") == "Texture2D":
            top = obj.get("top_level_fields") or {}
            texture_by_id[key] = {
                "assets_file": obj.get("assets_file"), "path_id": str(obj.get("path_id")),
                "name": top.get("m_Name"), "width": top.get("m_Width"),
                "height": top.get("m_Height"),
            }

    animated = {}
    for clip in animation.get("clips", []):
        for item in clip.get("sprite_objects", []):
            # Only map Sprite identities that have no usable direct or atlas crop yet.
            if any(asset.get("crop_file") for asset in item.get("assets", []) if isinstance(asset, dict)):
                continue
            sk = item.get("sprite_key")
            if isinstance(sk, list) and len(sk) == 2:
                key = identity(sk[0], sk[1])
                if key:
                    entry = animated.setdefault(key, {
                        "sprite_object": {"assets_file": sk[0], "path_id": str(sk[1])},
                        "sprite_name": item.get("sprite_name"), "clips": set(),
                    })
                    entry["clips"].add(clip.get("clip_name") or "")
    rows, counts = [], Counter()
    for sk, item in sorted(animated.items()):
        sprite = sprite_by_id.get(sk)
        if not sprite:
            counts["sprite_object_missing"] += 1
            continue
        render = nested_fields(sprite.get("sprite_render_data", {}))
        ptr = render.get("texture")
        if not isinstance(ptr, dict):
            counts["texture_pointer_missing"] += 1
            continue
        texture_key = identity(sprite.get("assets_file"), ptr.get("path_id"))
        texture = texture_by_id.get(texture_key) if texture_key else None
        if not texture:
            counts["texture_object_missing"] += 1
            continue
        rect = rect_values(sprite)
        if not rect:
            counts["sprite_rect_missing"] += 1
            continue
        row = {
            "sprite_object": item["sprite_object"], "sprite_name": item["sprite_name"],
            "texture_ref": texture, "sprite_rect": rect,
            "mesh_status": (sprite.get("sprite_mesh") or {}).get("status"),
            "settings_raw": (sprite.get("sprite_mesh") or {}).get("settings_raw"),
            "clips": sorted(x for x in item["clips"] if x),
            "link_basis": "exact Sprite identity + serialized m_RD.texture PPtr in same assets file",
        }
        rows.append(row)
        counts["mapped"] += 1
    report = {
        "schema_version": 1,
        "identity_policy": "Exact normalized assets_file + PathID; texture references come from the Sprite m_RD.texture PPtr.",
        "animated_sprite_count": len(animated), "mapped_sprite_count": len(rows),
        "status_counts": dict(sorted(counts.items())), "sprite_records": rows,
        "limitations": [
            "Texture references and rectangles are serialized evidence; this report does not prove visual orientation.",
            "Only Sprite objects with exact raw-object entries, a local Texture2D PPtr and a readable rectangle are mapped.",
        ],
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"animated_sprite_count": len(animated), "mapped_sprite_count": len(rows),
                      "status_counts": dict(counts), "report": str(OUT)}, ensure_ascii=False, indent=2))
    if len(rows) != len(animated):
        raise SystemExit(f"Only {len(rows)}/{len(animated)} animated Sprite objects mapped; inspect status_counts")

if __name__ == "__main__":
    main()
