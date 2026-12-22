#!/usr/bin/env python3
"""Crop SpriteAtlas entries from decoded Texture2D PNGs using Unity textureRect."""
from collections import Counter
from pathlib import Path
import json
import re

from PIL import Image, ImageDraw

ATLAS_REPORT = Path("unity-sprite-atlas-map-report.json")
RAW_REPORT = Path("unity-texture2d-raw-extraction-report.json")
OUT_DIR = Path("work/sprite-crops")
OUT_REPORT = Path("unity-sprite-crop-report.json")


def safe(value):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(value or "unnamed")).strip("_") or "unnamed"


def key(collection, path_id):
    return (str(collection or "").replace("\\", "/").casefold(), str(path_id))


def has_reference(value):
    if not isinstance(value, dict):
        return False
    path_id = value.get("m_PathID")
    return path_id not in (None, 0, "0", "")


def triangle_area2(points):
    (x1, y1), (x2, y2), (x3, y3) = points
    return x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2)


def solve_affine(src_points, dst_points):
    """Return Pillow output-to-input affine coefficients for three point pairs."""
    det = triangle_area2(dst_points)
    if abs(det) < 1e-10:
        raise ValueError("Degenerate destination triangle")
    def solve(values):
        (v1, v2, v3) = values
        a = (v1 * (y2 - y3) + v2 * (y3 - y1) + v3 * (y1 - y2)) / det
        b = (v1 * (x3 - x2) + v2 * (x1 - x3) + v3 * (x2 - x1)) / det
        d = (v1 * (x2 * y3 - x3 * y2) + v2 * (x3 * y1 - x1 * y3) + v3 * (x1 * y2 - x2 * y1)) / det
        return a, b, d
    sx = solve([point[0] for point in src_points])
    sy = solve([point[1] for point in src_points])
    return (*sx, *sy)


def render_tight_mesh(texture, mesh):
    """Reconstruct a tight-packed Sprite by affine-warping each indexed UV triangle."""
    vertices = mesh.get("vertices") or []
    uv_values = mesh.get("uv0") or []
    triangle_groups = mesh.get("triangles") or []
    if not vertices or len(vertices) != len(uv_values):
        raise ValueError("Tight Sprite mesh is missing matching vertices and UV0 coordinates")
    triangles = [triangle for group in triangle_groups for triangle in group]
    if not triangles:
        raise ValueError("Tight Sprite mesh contains no triangles")
    axes = [[float(vertex[i]) for vertex in vertices] for i in range(3)]
    constant_axis = next((i for i in (2, 1, 0) if len(set(axes[i])) == 1), None)
    if constant_axis is None:
        raise ValueError("Cannot reconstruct a 3D Sprite mesh as a 2D image")
    remaining = [i for i in range(3) if i != constant_axis]
    x_values, y_values = axes[remaining[0]], axes[remaining[1]]
    x_min, y_min = min(x_values), min(y_values)
    x_max, y_max = max(x_values), max(y_values)
    pixels_to_units = float(mesh.get("pixels_to_units") or 0)
    if pixels_to_units <= 0:
        raise ValueError("Sprite pixelsToUnits is missing or invalid")
    output_size = (round((x_max - x_min) * pixels_to_units),
                   round((y_max - y_min) * pixels_to_units))
    if min(output_size) <= 0:
        raise ValueError(f"Invalid tight Sprite output dimensions: {output_size}")
    dst_points = [(round((x - x_min) * pixels_to_units),
                   round((y - y_min) * pixels_to_units)) for x, y in zip(x_values, y_values)]
    src_points = [(float(uv[0]) * texture.width, float(uv[1]) * texture.height)
                  for uv in uv_values]
    output = Image.new("RGBA", output_size, (0, 0, 0, 0))
    rendered_triangles = 0
    skipped_degenerate_triangles = 0
    for triangle in triangles:
        if len(triangle) != 3 or any(int(index) < 0 or int(index) >= len(vertices) for index in triangle):
            raise ValueError(f"Invalid triangle indices: {triangle}")
        indices = [int(index) for index in triangle]
        source_triangle = [src_points[index] for index in indices]
        destination_triangle = [dst_points[index] for index in indices]
        # Meshes can contain zero-area triangles, and rounding model-space
        # vertices to output pixels can also collapse very small triangles.
        # Such triangles cover no output pixels and must not abort the Sprite.
        if abs(triangle_area2(destination_triangle)) < 1e-10 or abs(triangle_area2(source_triangle)) < 1e-10:
            skipped_degenerate_triangles += 1
            continue
        coefficients = solve_affine(source_triangle, destination_triangle)
        warped = texture.transform(output_size, Image.Transform.AFFINE, coefficients)
        mask = Image.new("L", output_size, 0)
        ImageDraw.Draw(mask).polygon(destination_triangle, fill=255)
        output.paste(warped, (0, 0), mask)
        rendered_triangles += 1
    if rendered_triangles == 0:
        raise ValueError("Tight Sprite mesh contains no non-degenerate renderable triangles")
    return output.transpose(Image.Transpose.FLIP_TOP_BOTTOM), rendered_triangles, skipped_degenerate_triangles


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
        # Do not silently produce visually incorrect crops. Unity can rotate/
        # transform packed sprites and can store alpha in a separate texture.
        # Until those serialized transforms are interpreted, keep the source
        # mapping in the report and defer this sprite rather than guessing.
        # UnityPy's SpriteHelper crops SpriteAtlasData.textureRect directly and
        # does not apply uvTransform as an additional image-space transform.
        # Preserve uvTransform in the report for audit, but use settingsRaw for
        # the actual packed-sprite rotation below.
        alpha_ref = sprite.get("alpha_texture_ref") or {}
        alpha_source = texture_images.get(key(alpha_ref.get("m_Collection"), alpha_ref.get("m_PathID"))) if has_reference(alpha_ref) else None
        if has_reference(alpha_ref) and alpha_source is None:
            row.update(status="missing_decoded_alpha_texture",
                detail="Separate alpha Texture2D is referenced but has no decoded PNG")
            statuses[row["status"]] += 1
            rows.append(row)
            continue
        render_value = sprite.get("render_map_value") or {}
        # AssetRipper JSON preserves Unity serialized field names (m_SettingsRaw),
        # while UnityPy's parsed Python object exposes settingsRaw. Accept both
        # spellings so packing mode/rotation are never silently defaulted.
        settings_raw = sprite.get("settings_raw")
        if settings_raw is None:
            settings_raw = render_value.get("m_SettingsRaw", render_value.get("settingsRaw"))
        packing_mode = (int(settings_raw) >> 1) & 1 if settings_raw is not None else 0
        if packing_mode == 1:
            mesh = sprite.get("packed_sprite_mesh") or {}
            if mesh.get("status") != "decoded":
                row.update(status="tight_mesh_unavailable",
                    detail="Packed Sprite mesh could not be decoded from its serialized Sprite object",
                    mesh_status=mesh.get("status"), mesh_error=mesh.get("error"))
                statuses[row["status"]] += 1
                rows.append(row)
                continue
            try:
                with Image.open(source["path"]) as image:
                    image.load()
                    texture = image.convert("RGBA")
                    if alpha_source is not None:
                        with Image.open(alpha_source["path"]) as alpha_image:
                            alpha_image.load()
                            if alpha_image.size != image.size:
                                raise ValueError("Alpha texture dimensions differ from color texture")
                            texture.putalpha(alpha_image.convert("RGBA").getchannel("R"))
                    tight_crop, rendered_triangles, skipped_degenerate_triangles = render_tight_mesh(texture, mesh)
                target_dir = OUT_DIR / atlas_name
                target_dir.mkdir(parents=True, exist_ok=True)
                filename = f"{int(sprite.get('index', 0)):05d}_{safe(sprite.get('sprite_name'))}.png"
                target = target_dir / filename
                tight_crop.save(target, format="PNG")
                row.update(status="cropped_tight_mesh", output_file=str(target),
                    output_width=tight_crop.width, output_height=tight_crop.height,
                    alpha_composited=alpha_source is not None,
                    alpha_source_texture_png=str(alpha_source["path"]) if alpha_source else None,
                    mesh_vertex_count=mesh.get("vertex_count"),
                    mesh_submesh_triangle_counts=mesh.get("submesh_triangle_counts"),
                    mesh_render_method="per-triangle UV affine reconstruction",
                    mesh_rendered_triangle_count=rendered_triangles,
                    mesh_skipped_degenerate_triangle_count=skipped_degenerate_triangles)
            except Exception as mesh_exc:
                row.update(status="tight_mesh_error",
                    error=f"{type(mesh_exc).__name__}: {str(mesh_exc)[:400]}")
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
                # Match UnityPy SpriteHelper: Texture2D conversion has already
                # vertically flipped the texture, so textureRect is cropped directly.
                left, right = round(x), round(x + width)
                top, bottom = round(y), round(y + height)
                if left < 0 or top < 0 or right > image_width or bottom > image_height:
                    raise ValueError(
                        f"TextureRect bounds {(left, top, right, bottom)} exceed source {(image_width, image_height)}"
                    )
                crop = image.crop((left, top, right, bottom))
                expected = (round(width), round(height))
                if crop.size != expected:
                    raise ValueError(f"Rounded crop size {crop.size} differs from expected {expected}")
                if alpha_source is not None:
                    with Image.open(alpha_source["path"]) as alpha_image:
                        alpha_image.load()
                        if alpha_image.size != image.size:
                            raise ValueError(
                                f"Alpha texture size {alpha_image.size} differs from color texture {image.size}"
                            )
                        alpha_crop = alpha_image.crop((left, top, right, bottom)).convert("RGBA").getchannel("R")
                        crop = crop.convert("RGBA")
                        crop.putalpha(alpha_crop)
                rotation_code = (int(settings_raw) >> 2) & 0xF if settings_raw is not None else 0
                rotation_names = {0: "none", 1: "flip_horizontal", 2: "flip_vertical",
                                  3: "rotate_180", 4: "rotate_90"}
                if rotation_code == 1:
                    crop = crop.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                elif rotation_code == 2:
                    crop = crop.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                elif rotation_code == 3:
                    crop = crop.transpose(Image.Transpose.ROTATE_180)
                elif rotation_code == 4:
                    crop = crop.transpose(Image.Transpose.ROTATE_270)
                elif rotation_code not in rotation_names:
                    raise ValueError(f"Unsupported SpritePackingRotation value: {rotation_code}")
                # UnityPy SpriteHelper flips the cropped sprite vertically after
                # applying packing rotation; mirror that behavior for consistency.
                crop = crop.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                target_dir = OUT_DIR / atlas_name
                target_dir.mkdir(parents=True, exist_ok=True)
                filename = f"{int(sprite.get('index', 0)):05d}_{safe(sprite.get('sprite_name'))}.png"
                target = target_dir / filename
                crop.save(target, format="PNG")
                row.update(status="cropped", output_file=str(target),
                    output_width=crop.width, output_height=crop.height,
                    source_width=image_width, source_height=image_height,
                    crop_bounds_top_left=[left, top, right, bottom],
                    alpha_composited=alpha_source is not None,
                    alpha_source_texture_png=str(alpha_source["path"]) if alpha_source else None,
                    settings_raw=settings_raw, packing_rotation=rotation_names.get(rotation_code),
                    uv_transform=sprite.get("uv_transform"),
                    coordinate_conversion="UnityPy Texture2D flip -> direct textureRect crop -> packing rotation -> vertical sprite flip")
        except Exception as exc:
            row.update(status="crop_error", error=f"{type(exc).__name__}: {str(exc)[:400]}")
        statuses[row["status"]] += 1
        rows.append(row)

report = {
    "atlas_count": len(atlas_report.get("atlas_reports", [])),
    "decoded_texture_count": len(texture_images),
    "sprite_entry_count": len(rows),
    "status_counts": dict(statuses),
    "cropped_sprite_count": statuses.get("cropped", 0) + statuses.get("cropped_tight_mesh", 0),
    "cropped_tight_mesh_count": statuses.get("cropped_tight_mesh", 0),
    "tight_mesh_error_count": statuses.get("tight_mesh_error", 0),
    "tight_mesh_unavailable_count": statuses.get("tight_mesh_unavailable", 0),
    "deferred_uv_transform_count": statuses.get("requires_uv_transform_review", 0),
    "deferred_alpha_composite_count": statuses.get("requires_alpha_composite", 0),
    "missing_decoded_alpha_texture_count": statuses.get("missing_decoded_alpha_texture", 0),
    "sprite_records": rows,
    "limitations": [
        "UV transform is recorded but not separately applied, matching UnityPy SpriteHelper behavior; Sprite textureRect and settingsRaw drive cropping/rotation.",
        "Separate alpha textures are composited from their red channel; color/alpha dimensions must match.",
        "Packing rotation is applied from settingsRaw for rectangle-packed sprites; tight-packed sprites use their serialized UV mesh directly.",

        "Tight-packed sprites are reconstructed from SpriteRenderData vertices, UV0 and triangle indices using per-triangle affine texture mapping.",
        "Tight mesh output requires valid 2D geometry and pixelsToUnits; unsupported or incomplete meshes are reported rather than approximated.",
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
    raise SystemExit("One or more rectangle SpriteAtlas crops failed validation")
# Tight-mesh failures are isolated per Sprite and preserved in the report; they
# must not discard successful crops or prevent downstream report artifacts.
