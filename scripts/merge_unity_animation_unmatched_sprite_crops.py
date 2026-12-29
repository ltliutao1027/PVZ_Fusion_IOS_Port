#!/usr/bin/env python3
"""Merge exact-identity unmatched Sprite crop evidence into the animation index."""
import json
from collections import Counter
from pathlib import Path

INDEX = Path("unity-animation-resource-index.json")
CROPS = Path("unity-animation-unmatched-sprite-crop-report.json")


def identity(value):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return None
    collection, path_id = value
    if not collection or path_id in (None, "", 0, "0"):
        return None
    return (str(collection).replace("\\\\", "/").casefold(), str(path_id))


def merge(index, crop_report):
    by_sprite = {}
    for row in crop_report.get("sprite_records", []):
        obj = row.get("sprite_object") or {}
        key = identity((obj.get("assets_file"), obj.get("path_id")))
        if key:
            by_sprite[key] = row

    seen = set()
    merged = 0
    for clip in index.get("clips", []):
        for sprite in clip.get("sprite_objects", []):
            key = identity(sprite.get("sprite_key"))
            if not key:
                continue
            row = by_sprite.get(key)
            if not row:
                continue
            seen.add(key)
            assets = sprite.setdefault("assets", [])
            asset = {
                "kind": "unmatched_direct_texture",
                "crop_file": row.get("output_file") if row.get("status") == "cropped_unmatched_sprite" else None,
                "crop_status": row.get("status"),
                "texture_ref": row.get("texture_ref"),
                "sprite_rect": row.get("sprite_rect"),
                "link_basis": row.get("link_basis"),
            }
            if not any(x.get("kind") == asset["kind"] for x in assets):
                assets.append(asset)
                merged += 1

    # Count unique Sprite identities, not repeated appearances across clips.
    unique = {}
    for clip in index.get("clips", []):
        for sprite in clip.get("sprite_objects", []):
            key = identity(sprite.get("sprite_key"))
            if key:
                unique.setdefault(key, sprite.get("assets", []))
    counts = Counter()
    for assets in unique.values():
        usable = any(x.get("crop_file") for x in assets if isinstance(x, dict))
        if usable:
            counts["has_crop"] += 1
        elif not assets:
            counts["no_crop_link"] += 1
        else:
            statuses = sorted({str(x.get("crop_status") or "crop_status_missing") for x in assets})
            counts["crop_unavailable:" + "|".join(statuses)] += 1

    summary = index.setdefault("summary", {})
    summary["unique_animated_sprite_object_count"] = len(unique)
    summary["animated_sprite_objects_with_crop"] = counts.get("has_crop", 0)
    summary["animated_sprite_objects_without_crop"] = len(unique) - counts.get("has_crop", 0)
    summary["animated_sprite_crop_status_counts"] = dict(sorted(counts.items()))
    summary["unmatched_sprite_crop_records"] = len(by_sprite)
    summary["unmatched_sprite_crop_records_linked"] = len(seen)
    index.setdefault("limitations", []).append(
        "Unmatched Sprite crops are linked by exact serialized Sprite collection + PathID and exact Texture2D PPtr."
    )
    return {"merged_assets": merged, "crop_records": len(by_sprite),
            "unique_sprites_linked": len(seen), "summary": summary}


def main():
    if not INDEX.is_file() or not CROPS.is_file():
        raise SystemExit("Animation index and unmatched Sprite crop report are required")
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    crops = json.loads(CROPS.read_text(encoding="utf-8"))
    result = merge(index, crops)
    INDEX.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["unique_sprites_linked"] != result["crop_records"]:
        raise SystemExit("Some unmatched Sprite crop records did not join to the animation index")


if __name__ == "__main__":
    main()
