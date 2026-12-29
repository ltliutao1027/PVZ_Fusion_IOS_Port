#!/usr/bin/env python3
"""Exact serialized Texture2D reference and decoded PNG linkage helpers."""
from pathlib import Path


def normalized_key(collection, path_id):
    if collection is None or not str(collection).strip() or path_id in (None, 0, "0", ""):
        return None
    return (str(collection).replace("\\", "/").casefold(), str(path_id))


def build_texture_index(records):
    index = {}
    for record in records if isinstance(records, list) else []:
        if not isinstance(record, dict):
            continue
        identity = normalized_key(record.get("assets_file"), record.get("path_id"))
        if identity is not None:
            index.setdefault(identity, []).append(record)
    return index


def resolve_texture(index, reference):
    if not isinstance(reference, dict):
        return {"status": "invalid_reference"}
    identity = normalized_key(reference.get("m_Collection"), reference.get("m_PathID"))
    if identity is None:
        return {"status": "null_or_incomplete_reference"}
    candidates = index.get(identity, [])
    if not candidates:
        return {"status": "unmatched_exact_identity", "identity": identity}
    if len(candidates) != 1:
        return {"status": "ambiguous_duplicate_identity", "identity": identity,
                "candidate_count": len(candidates)}
    record = candidates[0]
    decoded = record.get("decoded_image") or {}
    if decoded.get("status") != "decoded":
        return {"status": "texture_not_decoded", "record": record}
    path = decoded.get("path")
    if not path or not Path(path).is_file():
        return {"status": "decoded_png_missing", "record": record}
    return {"status": "resolved", "record": record, "path": Path(path)}


def validate_crop_link(sprite_record, texture_record, source_png):
    decoded = (texture_record or {}).get("decoded_image") or {}
    if decoded.get("status") != "decoded":
        return "texture_not_decoded"
    if not source_png or str(source_png) != str(decoded.get("path")):
        return "source_png_mismatch"
    rect = (sprite_record or {}).get("texture_rect") or {}
    try:
        x, y = float(rect["m_X"]), float(rect["m_Y"])
        width, height = float(rect["m_Width"]), float(rect["m_Height"])
        image_width, image_height = int(decoded["width"]), int(decoded["height"])
    except (KeyError, TypeError, ValueError):
        return "invalid_rect_or_dimensions"
    if x < 0 or y < 0 or width <= 0 or height <= 0:
        return "invalid_rect_bounds"
    if round(x) < 0 or round(y) < 0 or round(x + width) > image_width or round(y + height) > image_height:
        return "rect_out_of_bounds"
    return "valid"
