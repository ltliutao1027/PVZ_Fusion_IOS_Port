#!/usr/bin/env python3
"""Crop animation-bound direct Sprite textures without conflating them with Atlas crops."""
from collections import Counter
from pathlib import Path
import json
import re
from PIL import Image

DIRECT = Path("unity-animation-direct-sprite-texture-report.json")
RAW = Path("unity-texture2d-raw-extraction-report.json")
OUT = Path("unity-animation-direct-sprite-crop-report.json")
OUT_DIR = Path("work/direct-sprite-crops")

def identity(file_name, path_id):
    if not file_name or path_id in (None, "", 0, "0"):
        return None
    return (str(file_name).replace("\\", "/").casefold(), str(path_id))

def safe(value):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(value or "unnamed")).strip("_") or "unnamed"

def build_index(records):
    result = {}
    for record in records if isinstance(records, list) else []:
        key = identity(record.get("assets_file"), record.get("path_id")) if isinstance(record, dict) else None
        if key:
            result.setdefault(key, []).append(record)
    return result

def crop_bounds(rect, width, height):
    x, y = float(rect["x"]), float(rect["y"])
    w, h = float(rect["width"]), float(rect["height"])
    left, bottom = round(x), round(y)
    right, top = round(x + w), round(y + h)
    if min(left, bottom) < 0 or right <= left or top <= bottom or right > width or top > height:
        raise ValueError("Sprite rect is outside decoded Texture2D bounds")
    # Unity Rect coordinates use a bottom-left origin; PIL uses top-left.
    return (left, height - top, right, height - bottom)

def main():
    if not DIRECT.is_file() or not RAW.is_file():
        raise SystemExit("Missing direct Sprite or Texture2D extraction report")
    direct = json.loads(DIRECT.read_text(encoding="utf-8"))
    raw = json.loads(RAW.read_text(encoding="utf-8"))
    index = build_index(raw.get("texture_records", []))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    unique = {}
    for row in direct.get("direct_sprite_records", []):
        sid = identity((row.get("sprite_object") or {}).get("assets_file"), (row.get("sprite_object") or {}).get("path_id"))
        if sid:
            unique.setdefault(sid, row)
    records, counts = [], Counter()
    for sid, row in sorted(unique.items()):
        texture = row.get("texture_ref") or {}
        tid = identity(texture.get("assets_file"), texture.get("path_id"))
        item = {"sprite_object": row.get("sprite_object"), "sprite_name": row.get("sprite_name"),
                "texture_ref": texture, "sprite_rect": row.get("sprite_rect"),
                "animation_bindings": [{"controller": row.get("controller"), "clip": row.get("clip"),
                                        "relative_paths": row.get("relative_paths", [])}]}
        candidates = index.get(tid, []) if tid else []
        if len(candidates) != 1:
            item["status"] = "missing_texture_record" if not candidates else "ambiguous_texture_identity"
            counts[item["status"]] += 1
            records.append(item)
            continue
        tr = candidates[0]
        decoded = tr.get("decoded_image") or {}
        png = decoded.get("path")
        if decoded.get("status") != "decoded" or not png or not Path(png).is_file():
            item["status"] = "decoded_png_missing"
            counts[item["status"]] += 1
            records.append(item)
            continue
        try:
            with Image.open(png) as image:
                image.load()
                expected = (row.get("texture_width"), row.get("texture_height"))
                if expected != image.size:
                    raise ValueError(f"Texture dimensions disagree: report={expected}, PNG={image.size}")
                bounds = crop_bounds(row.get("sprite_rect") or {}, *image.size)
                crop = image.crop(bounds).convert("RGBA")
                target_dir = OUT_DIR / safe(row.get("texture_name"))
                target_dir.mkdir(parents=True, exist_ok=True)
                target = target_dir / (safe(row.get("sprite_name")) + "_" + str(sid[1]) + ".png")
                crop.save(target, format="PNG")
                item.update(status="cropped_direct_texture", source_texture_png=str(png),
                            output_file=str(target), source_dimensions=list(image.size),
                            crop_bounds_top_left=list(bounds), output_dimensions=list(crop.size),
                            coordinate_conversion="Unity bottom-left Rect to PIL top-left crop",
                            orientation="preserved after coordinate-origin conversion")
        except Exception as exc:
            item.update(status="crop_error", error=f"{type(exc).__name__}: {str(exc)[:300]}")
        counts[item["status"]] += 1
        records.append(item)
    report = {"animation_binding_row_count": direct.get("animation_binding_row_count"),
              "direct_sprite_binding_count": direct.get("direct_sprite_binding_count"),
              "unique_direct_sprite_count": len(unique),
              "unique_direct_texture_count": direct.get("unique_direct_texture_count"),
              "status_counts": dict(counts), "direct_sprite_records": records,
              "limitations": ["Direct texture crops are separate from SpriteAtlas crops.",
                              "Rect coordinates are converted from Unity bottom-left origin to PNG top-left origin.",
                              "Visual orientation still requires representative image inspection."]}
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"unique_direct_sprites": len(unique), "status_counts": dict(counts),
                      "report": str(OUT), "output_directory": str(OUT_DIR)}, ensure_ascii=False, indent=2))
    if counts.get("crop_error", 0):
        raise SystemExit("One or more direct Sprite crops failed bounds or image validation")
    if counts.get("missing_texture_record", 0) or counts.get("decoded_png_missing", 0):
        raise SystemExit("Direct Sprite crop inputs are incomplete; refusing a false-success report")

if __name__ == "__main__":
    main()
