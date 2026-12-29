#!/usr/bin/env python3
"""Crop unmatched animated Sprite objects from their exact Texture2D PNG references."""
from collections import Counter
from pathlib import Path
import json
import re
from PIL import Image

MAP = Path("unity-animation-unmatched-sprite-texture-map.json")
RAW = Path("unity-texture2d-raw-extraction-report.json")
OUT = Path("unity-animation-unmatched-sprite-crop-report.json")
OUT_DIR = Path("work/unmatched-animation-sprite-crops")

def identity(file_name, path_id):
    if not file_name or path_id in (None, "", 0, "0"):
        return None
    return (str(file_name).replace("\\", "/").casefold(), str(path_id))

def safe(value):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(value or "unnamed")).strip("_") or "unnamed"

def crop_bounds(rect, width, height):
    x, y = float(rect["x"]), float(rect["y"])
    w, h = float(rect["width"]), float(rect["height"])
    left, bottom = round(x), round(y)
    right, top = round(x + w), round(y + h)
    if min(left, bottom) < 0 or right <= left or top <= bottom or right > width or top > height:
        raise ValueError("Sprite rect is outside decoded Texture2D bounds")
    # UnityPy-decoded Texture2D PNGs preserve the serialized Sprite Rect row origin.
    # Visual comparison against source atlases shows that flipping y here selects
    # unrelated/transparent pixels for many sprites; use rect y directly as PNG rows.
    return (left, bottom, right, top)

def main():
    for path in (MAP, RAW):
        if not path.is_file():
            raise SystemExit(f"Required report missing: {path}")
    mapping = json.loads(MAP.read_text(encoding="utf-8"))
    raw = json.loads(RAW.read_text(encoding="utf-8"))
    texture_index = {}
    for record in raw.get("texture_records", []):
        key = identity(record.get("assets_file"), record.get("path_id"))
        if key:
            texture_index.setdefault(key, []).append(record)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows, counts = [], Counter()
    for source in mapping.get("sprite_records", []):
        item = dict(source)
        texture = source.get("texture_ref") or {}
        key = identity(texture.get("assets_file"), texture.get("path_id"))
        candidates = texture_index.get(key, []) if key else []
        if len(candidates) != 1:
            item["status"] = "missing_texture_record" if not candidates else "ambiguous_texture_identity"
            counts[item["status"]] += 1
            rows.append(item)
            continue
        decoded = candidates[0].get("decoded_image") or {}
        png = decoded.get("path")
        if decoded.get("status") != "decoded" or not png or not Path(png).is_file():
            item["status"] = "decoded_png_missing"
            counts[item["status"]] += 1
            rows.append(item)
            continue
        try:
            with Image.open(png) as image:
                image.load()
                expected = (texture.get("width"), texture.get("height"))
                if all(value is not None for value in expected) and expected != image.size:
                    raise ValueError(f"Texture dimensions disagree: report={expected}, PNG={image.size}")
                bounds = crop_bounds(source.get("sprite_rect") or {}, *image.size)
                crop = image.crop(bounds).convert("RGBA")
                target_dir = OUT_DIR / safe(texture.get("name"))
                target_dir.mkdir(parents=True, exist_ok=True)
                sid = (source.get("sprite_object") or {}).get("path_id", "unknown")
                target = target_dir / (safe(source.get("sprite_name")) + "_" + safe(sid) + ".png")
                crop.save(target, format="PNG")
                item.update(status="cropped_unmatched_sprite", source_texture_png=str(png),
                    output_file=str(target), source_dimensions=list(image.size),
                    crop_bounds_top_left=list(bounds), output_dimensions=list(crop.size),
                    coordinate_conversion="serialized Sprite Rect y mapped directly to UnityPy-decoded PNG rows",
                    orientation="source-texture visual spot checks support direct y mapping; broader visual review required")
        except Exception as exc:
            item.update(status="crop_error", error=f"{type(exc).__name__}: {str(exc)[:300]}")
        counts[item["status"]] += 1
        rows.append(item)
    report = {
        "input_sprite_count": len(mapping.get("sprite_records", [])),
        "cropped_sprite_count": counts.get("cropped_unmatched_sprite", 0),
        "status_counts": dict(counts), "sprite_records": rows,
        "limitations": [
            "Crop coordinates use the serialized Sprite Rect and exact Texture2D PPtr.",
            "Sprite Rect y is applied directly to UnityPy-decoded PNG rows; this was corrected after visual comparison exposed transparent/wrong-region crops with vertical flipping.",
            "Representative visual orientation, alpha semantics, and all animation frames still require broader review.",
            "This crop report is separate from SpriteAtlas and direct Sprite crop reports.",
        ],
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"input_sprites": len(rows), "status_counts": dict(counts),
        "report": str(OUT), "output_directory": str(OUT_DIR)}, ensure_ascii=False, indent=2))
    if counts.get("crop_error", 0) or counts.get("missing_texture_record", 0) or counts.get("decoded_png_missing", 0):
        raise SystemExit("Unmatched Sprite crop inputs are incomplete or invalid")

if __name__ == "__main__":
    main()
