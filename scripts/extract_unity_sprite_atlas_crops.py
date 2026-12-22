#!/usr/bin/env python3
"""Crop SpriteAtlas entries from decoded Texture2D PNGs using Unity textureRect."""
from collections import Counter
from pathlib import Path
import json
import re

from PIL import Image

ATLAS_REPORT = Path("unity-sprite-atlas-map-report.json")
RAW_REPORT = Path("unity-texture2d-raw-extraction-report.json")
OUT_DIR = Path("work/sprite-crops")
OUT_REPORT = Path("unity-sprite-crop-report.json")


def safe(value):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(value or "unnamed")).strip("_") or "unnamed"


def key(collection, path_id):
    return (str(collection or "").replace("\\", "/").casefold(), str(path_id))


if not ATLAS_REPORT.exists() or not RAW_REPORT.exists():
    raise SystemExit("Missing SpriteAtlas map or Texture2D raw extraction report")

atlas_report = json.loads(ATLAS_REPORT.read_text(encoding="utf-8"))
raw_report = json.loads(RAW_REPORT.read_text(encoding="utf-8"))
texture_images = {}
for record in raw_report.get("texture_records", []):
    decoded = record.get("decoded_image") or {}
    if decoded.get("status") != "decoded":
        continue
    image_path = Path(decoded.get("path", ""))
    if not image_path.is_file():
        continue
    texture_images[key(record.get("assets_file"), record.get("path_id"))] = {
        "path": image_path, "record": record
    }

OUT_DIR.mkdir(parents=True, exist_ok=True)
rows = []
statuses = Counter()
for atlas in atlas_report.get("atlas_reports", []):
    atlas_name = safe(atlas.get("name") or Path(atlas.get("file", "atlas")).stem)
    for sprite in atlas.get("sprite_entries", []):
        texture_ref = sprite.get("texture_ref") or {}
        texture_key = key(texture_ref.get("m_Collection"), texture_ref.get("m_PathID"))
        source = texture_images.get(texture_key)
        rect = sprite.get("texture_rect") or {}
        row = {
            "atlas": atlas.get("name"), "atlas_file": atlas.get("file"),
            "sprite_index": sprite.get("index"), "sprite_name": sprite.get("sprite_name"),
            "texture_ref": texture_ref, "texture_rect": rect,
            "texture_rect_offset": sprite.get("texture_rect_offset"),
            "atlas_rect_offset": sprite.get("atlas_rect_offset"),
            "uv_transform": sprite.get("uv_transform"),
            "alpha_texture_ref": sprite.get("alpha_texture_ref"),
            "source_texture_png": str(source["path"]) if source else None,
        }
        if source is None:
            row.update(status="missing_decoded_texture", detail="Referenced Texture2D has no decoded PNG")
            statuses[row["status"]] += 1
            rows.append(row)
            continue
        try:
            x, y = float(rect["m_X"]), float(rect["m_Y"])
            width, height = float(rect["m_Width"]), float(rect["m_Height"])
            if width <= 0 or height <= 0 or min(x, y) < 0:
                raise ValueError("TextureRect has non-positive size or negative origin")
            with Image.open(source["path"]) as image:
                image.load()
                image_width, image_height = image.size
                # Unity TextureRect uses a bottom-left origin; Pillow uses top-left.
                left, right = round(x), round(x + width)
                top, bottom = round(image_height - (y + height)), round(image_height - y)
                if left < 0 or top < 0 or right > image_width or bottom > image_height:
                    raise ValueError(
                        f"TextureRect bounds {(left, top, right, bottom)} exceed source {(image_width, image_height)}"
                    )
                crop = image.crop((left, top, right, bottom))
                expected = (round(width), round(height))
                if crop.size != expected:
                    raise ValueError(f"Rounded crop size {crop.size} differs from expected {expected}")
                target_dir = OUT_DIR / atlas_name
                target_dir.mkdir(parents=True, exist_ok=True)
                filename = f"{int(sprite.get('index', 0)):05d}_{safe(sprite.get('sprite_name'))}.png"
                target = target_dir / filename
                crop.save(target, format="PNG")
                row.update(status="cropped", output_file=str(target),
                    output_width=crop.width, output_height=crop.height,
                    source_width=image_width, source_height=image_height,
                    crop_bounds_top_left=[left, top, right, bottom],
                    coordinate_conversion="Unity bottom-left TextureRect -> Pillow top-left")
        except Exception as exc:
            row.update(status="crop_error", error=f"{type(exc).__name__}: {str(exc)[:400]}")
        statuses[row["status"]] += 1
        rows.append(row)

report = {
    "atlas_count": len(atlas_report.get("atlas_reports", [])),
    "decoded_texture_count": len(texture_images),
    "sprite_entry_count": len(rows),
    "status_counts": dict(statuses),
    "cropped_sprite_count": statuses.get("cropped", 0),
    "sprite_records": rows,
    "limitations": [
        "This pass crops unrotated TextureRect regions only; it records but does not apply UV rotation transforms.",
        "Separate alpha textures are recorded but not composited in this pass.",
        "TextureRect geometry and pixel bounds are checked; visual correctness still requires image inspection."
    ]
}
OUT_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "decoded_textures": len(texture_images), "sprite_entries": len(rows),
    "status_counts": dict(statuses), "output_directory": str(OUT_DIR),
    "report": str(OUT_REPORT)
}, ensure_ascii=False, indent=2))
if statuses.get("crop_error", 0):
    raise SystemExit("One or more SpriteAtlas TextureRect crops failed validation")
