#!/usr/bin/env python3
"""Correlate serialized plant Animator parameters with IL2CPP plant declarations.

The catalog contains a PlantType enum rather than one concrete IL2CPP class per
plant. Match controller names to enum members and attach the shared Plant base
class declarations. This remains structural/signature evidence only.
"""
from pathlib import Path
import json
import re

CATALOG = Path("il2cpp-plant-runtime-catalog-report.json")
ANIM = Path("unity-plant-animation-state-sprite-report.json")
PLANT_RUNTIME = Path("unity-plant-animation-runtime-report.json")
CONTROLLER_LINKS = Path("unity-animation-controller-links-report.json")
SPRITE_BINDINGS = Path("unity-animation-sprite-binding-report.json")
RAW_ANIM = Path("unity-raw-animation-index-report.json")
RAW_OBJECTS = Path("unity-raw-object-index-report.json")
ATLAS_MAP = Path("unity-sprite-atlas-map-report.json")
PPTR_CURVES = Path("unity-animation-pptr-curve-report.json")
ANIMATION_HIERARCHY = Path("unity-animation-hierarchy-report.json")
OUT = Path("unity-plant-animation-runtime-logic-report.json")

def load(path):
    if not path.is_file():
        raise SystemExit(f"Required report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))

catalog = load(CATALOG)
anim = load(ANIM)
plant_runtime = load(PLANT_RUNTIME)
controller_links_report = load(CONTROLLER_LINKS)
sprite_binding_report = load(SPRITE_BINDINGS)
raw_animation_report = load(RAW_ANIM)
raw_object_report = load(RAW_OBJECTS)
atlas_map_report = load(ATLAS_MAP)
atlas_sprite_candidates_by_name = {}
for atlas in atlas_map_report.get("atlas_reports", []):
    for entry in atlas.get("sprite_entries", []):
        sprite_name = entry.get("sprite_name")
        if not sprite_name:
            continue
        atlas_sprite_candidates_by_name.setdefault(sprite_name, []).append({
            "evidence_level": "same_name_candidate_only",
            "atlas_file": atlas.get("file"),
            "atlas_name": atlas.get("name"),
            "atlas_object_ref": atlas.get("atlas_object_ref"),
            "packed_sprite_entry": entry.get("packed_sprite_entry"),
            "packed_sprite_render_data_key": entry.get("packed_sprite_render_data_key"),
            "packed_sprite_render_data_key_exact_match": entry.get("packed_sprite_render_data_key_exact_match"),
            "texture_ref": entry.get("texture_ref"),
            "texture_rect": entry.get("texture_rect"),
            "texture_rect_offset": entry.get("texture_rect_offset"),
            "atlas_rect_offset": entry.get("atlas_rect_offset"),
            "uv_transform": entry.get("uv_transform"),
            "mapping_basis": entry.get("mapping_basis")
        })
raw_texture_objects_by_key = {}
for obj in raw_object_report.get("target_objects", []):
    if obj.get("type") != "Texture2D":
        continue
    try:
        texture_key = [obj.get("assets_file"), int(obj.get("path_id"))]
    except (TypeError, ValueError):
        continue
    fields = obj.get("top_level_fields", {})
    raw_texture_objects_by_key[json.dumps(texture_key, sort_keys=True)] = {
        "object_key": texture_key,
        "name": fields.get("m_Name"),
        "byte_size": obj.get("byte_size"),
        "width": fields.get("m_Width"),
        "height": fields.get("m_Height"),
        "complete_image_size": fields.get("m_CompleteImageSize"),
        "texture_format": fields.get("m_TextureFormat"),
        "mip_count": fields.get("m_MipCount")
    }
for candidates in atlas_sprite_candidates_by_name.values():
    for candidate in candidates:
        texture_ref = candidate.get("texture_ref") or {}
        try:
            texture_key = [
                texture_ref.get("m_Collection"),
                int(texture_ref.get("m_PathID"))
            ]
            candidate["texture_object_evidence"] = raw_texture_objects_by_key.get(
                json.dumps(texture_key, sort_keys=True)
            )
        except (TypeError, ValueError):
            candidate["texture_object_evidence"] = None
def sprite_render_data_key_matches(sprite_identity, atlas_key):
    render_key = (sprite_identity or {}).get("m_RenderDataKey")
    if not isinstance(render_key, list) or len(render_key) != 2 or not isinstance(render_key[0], dict):
        return None
    if not isinstance(atlas_key, dict):
        return None
    guid = render_key[0]
    pairs = (
        ("data_0_", "m_Data_0_"),
        ("data_1_", "m_Data_1_"),
        ("data_2_", "m_Data_2_"),
        ("data_3_", "m_Data_3_")
    )
    return all(guid.get(left) == atlas_key.get(right) for left, right in pairs) and render_key[1] == atlas_key.get("Value")

raw_sprite_objects_by_key = {}
for obj in raw_object_report.get("target_objects", []):
    if obj.get("type") != "Sprite":
        continue
    try:
        object_key = [obj.get("assets_file"), int(obj.get("path_id"))]
    except (TypeError, ValueError):
        continue
    fields = obj.get("top_level_fields", {})
    atlas_refs = [
        {"file_id": ref.get("file_id"), "path_id": ref.get("path_id")}
        for ref in obj.get("pointer_refs", [])
        if ref.get("field_path") == "$.m_SpriteAtlas"
    ]
    render_data = obj.get("sprite_render_data", {})
    render_fields = render_data.get("fields", {}) if isinstance(render_data, dict) else {}
    texture_ptr = render_fields.get("texture", {})
    texture_evidence = None
    if isinstance(texture_ptr, dict) and texture_ptr.get("class") == "PPtr":
        try:
            texture_key = [
                obj.get("assets_file"),
                int(texture_ptr.get("path_id"))
            ]
            texture_evidence = raw_texture_objects_by_key.get(
                json.dumps(texture_key, sort_keys=True)
            )
        except (TypeError, ValueError):
            pass
    sprite_identity = obj.get("sprite_serialized_identity") or {}
    sprite_atlas_candidates = []
    for atlas_candidate in atlas_sprite_candidates_by_name.get(fields.get("m_Name"), []):
        candidate = dict(atlas_candidate)
        candidate["animation_sprite_render_data_key_match"] = sprite_render_data_key_matches(
            sprite_identity, candidate.get("packed_sprite_render_data_key")
        )
        animation_texture_ref = render_fields.get("texture", {})
        atlas_texture_ref = candidate.get("texture_ref") or {}
        animation_file_id = str(animation_texture_ref.get("file_id", "0")) if isinstance(animation_texture_ref, dict) else "0"
        animation_path_id = str(animation_texture_ref.get("path_id", "0")) if isinstance(animation_texture_ref, dict) else "0"
        # Unity file_id 0 resolves within the Sprite object's own assets file.
        animation_collection = (
            obj.get("assets_file") if animation_file_id == "0"
            else animation_texture_ref.get("collection")
        ) if isinstance(animation_texture_ref, dict) else None
        animation_texture_key = (
            animation_collection, animation_path_id
        )
        atlas_texture_key = (
            atlas_texture_ref.get("m_Collection"),
            str(atlas_texture_ref.get("m_PathID"))
        ) if isinstance(atlas_texture_ref, dict) else (None, None)
        candidate["animation_sprite_texture_ref"] = animation_texture_ref
        candidate["animation_sprite_texture_object_key"] = list(animation_texture_key)
        candidate["animation_sprite_atlas_texture_relation"] = (
            "same_texture_object" if animation_texture_key == atlas_texture_key
            and animation_texture_key[0] is not None and animation_texture_key[1] not in ("None", "0")
            else "different_texture_objects" if all(animation_texture_key)
            and all(atlas_texture_key) and animation_texture_key[1] not in ("None", "0")
            and atlas_texture_key[1] not in ("None", "0")
            else "texture_identity_unavailable"
        )
        packed_ref = candidate.get("packed_sprite_entry") or {}
        candidate["animation_sprite_is_packed_entry_object"] = (
            packed_ref.get("m_Collection") == obj.get("assets_file")
            and str(packed_ref.get("m_PathID")) == str(obj.get("path_id"))
        )
        candidate["atlas_packed_entry_identity_verified"] = (
            candidate.get("packed_sprite_render_data_key_exact_match") is True
        )
        if candidate["animation_sprite_is_packed_entry_object"]:
            candidate["animation_sprite_atlas_relation"] = "exact_packed_sprite_object"
        elif candidate["animation_sprite_render_data_key_match"] is True:
            candidate["animation_sprite_atlas_relation"] = "render_data_key_match"
        elif candidate["animation_sprite_render_data_key_match"] is False:
            candidate["animation_sprite_atlas_relation"] = "same_name_only_identity_mismatch"
        else:
            candidate["animation_sprite_atlas_relation"] = "identity_unavailable"
        sprite_atlas_candidates.append(candidate)
    sprite_rect = (sprite_identity or {}).get("m_Rect") or {}
    sprite_width = sprite_rect.get("width")
    sprite_height = sprite_rect.get("height")
    texture_width = (texture_evidence or {}).get("width")
    texture_height = (texture_evidence or {}).get("height")
    texture_source_geometry = {
        "sprite_rect_size": {"width": sprite_width, "height": sprite_height},
        "texture_size": {"width": texture_width, "height": texture_height},
        "classification": "geometry_unavailable"
    }
    if all(isinstance(value, (int, float)) for value in (
        sprite_width, sprite_height, texture_width, texture_height
    )):
        rect_x = sprite_rect.get("x")
        rect_y = sprite_rect.get("y")
        if texture_width == sprite_width and texture_height == sprite_height:
            texture_source_geometry["classification"] = "texture_matches_sprite_dimensions"
        elif all(isinstance(value, (int, float)) for value in (rect_x, rect_y)) and (
            rect_x >= 0 and rect_y >= 0
            and rect_x + sprite_width <= texture_width
            and rect_y + sprite_height <= texture_height
        ):
            texture_source_geometry["classification"] = "sprite_rect_fits_inside_larger_texture"
        else:
            texture_source_geometry["classification"] = "sprite_rect_outside_or_incompatible_with_texture"
        if all(isinstance(value, (int, float)) for value in (rect_x, rect_y)):
            inside = (
                rect_x >= 0 and rect_y >= 0
                and rect_x + sprite_width <= texture_width
                and rect_y + sprite_height <= texture_height
            )
            texture_source_geometry["crop_region"] = {
                "serialized_rect": {
                    "x": rect_x, "y": rect_y,
                    "width": sprite_width, "height": sprite_height
                },
                "normalized_rect": {
                    "x": rect_x / texture_width,
                    "y": rect_y / texture_height,
                    "width": sprite_width / texture_width,
                    "height": sprite_height / texture_height
                },
                "top_left_origin_candidate": {
                    "x": rect_x,
                    "y": texture_height - rect_y - sprite_height,
                    "width": sprite_width,
                    "height": sprite_height
                },
                "bounds_valid": inside,
                "coordinate_note": "serialized Unity Sprite Rect is reported as stored; top-left-origin y is a candidate conversion and must be checked against decoded image orientation"
            }
    raw_sprite_objects_by_key[json.dumps(object_key, sort_keys=True)] = {
        "object_key": object_key,
        "name": fields.get("m_Name"),
        "byte_size": obj.get("byte_size"),
        "physics_shape_count": (fields.get("m_PhysicsShape") or {}).get("length"),
        "atlas_tag_count": (fields.get("m_AtlasTags") or {}).get("length"),
        "sprite_atlas_refs": atlas_refs,
        "sprite_render_data": render_data,
        "sprite_serialized_identity": sprite_identity,
        "texture_object_evidence": texture_evidence,
        "texture_source_geometry": texture_source_geometry,
        "same_name_sprite_atlas_candidates": sprite_atlas_candidates
    }
pptr_curve_report = load(PPTR_CURVES)
animation_hierarchy_report = load(ANIMATION_HIERARCHY)
animation_bindings_by_clip_key = {}
for clip in animation_hierarchy_report.get("clips", []):
    key = [clip.get("assets_file"), clip.get("path_id")]
    animation_bindings_by_clip_key[json.dumps(key, sort_keys=True)] = clip.get("bindings", [])
pptr_curves_by_clip_key = {
    json.dumps(clip.get("clip_key"), sort_keys=True): clip
    for clip in pptr_curve_report.get("clips", [])
    if isinstance(clip.get("clip_key"), list) and len(clip.get("clip_key")) == 2
}
raw_animation_by_clip_key = {}
for clip in raw_animation_report.get("animation_objects", []):
    if clip.get("type") != "AnimationClip":
        continue
    key = [clip.get("assets_file"), int(clip["path_id"])]
    fields = clip.get("top_level_fields", {})
    raw_animation_by_clip_key[json.dumps(key, sort_keys=True)] = {
        "byte_size": clip.get("byte_size"),
        "pptr_curve_count": (fields.get("m_PPtrCurves") or {}).get("length"),
        "float_curve_count": (fields.get("m_FloatCurves") or {}).get("length"),
        "position_curve_count": (fields.get("m_PositionCurves") or {}).get("length"),
        "rotation_curve_count": (fields.get("m_RotationCurves") or {}).get("length"),
        "scale_curve_count": (fields.get("m_ScaleCurves") or {}).get("length"),
        "compressed_rotation_curve_count": (fields.get("m_CompressedRotationCurves") or {}).get("length"),
        "muscle_clip_size": fields.get("m_MuscleClipSize")
    }
def pptr_clip_evidence(clip_key):
    clip = pptr_curves_by_clip_key.get(json.dumps(clip_key, sort_keys=True), {})
    mappings = clip.get("pptr_curve_mapping", [])
    bindings = clip.get("pptr_generic_bindings", [])
    resolved_mapping_count = sum(bool(row.get("resolved_sprite_name")) for row in mappings)
    if not mappings:
        sprite_mapping_status = "no_mapping_records"
    elif resolved_mapping_count == len(mappings):
        sprite_mapping_status = "all_resolved"
    elif resolved_mapping_count:
        sprite_mapping_status = "partially_unresolved"
    else:
        sprite_mapping_status = "all_unresolved"
    hierarchy_candidates = clip.get("hierarchy_candidates", [])
    serialized_bindings = animation_bindings_by_clip_key.get(json.dumps(clip_key, sort_keys=True), [])
    # A PPtr path hash that does not match a Transform binding in its own clip
    # may still occur in another serialized clip. Keep this cross-clip evidence
    # separate so it cannot be mistaken for a valid same-clip hierarchy match.
    global_non_pptr_bindings_by_hash = {}
    global_pptr_bindings_by_hash = {}
    for candidate_clip in animation_hierarchy_report.get("clips", []):
        candidate_clip_key = [candidate_clip.get("assets_file"), candidate_clip.get("path_id")]
        for candidate_binding in candidate_clip.get("bindings", []):
            candidate_hash = candidate_binding.get("path_hash")
            if candidate_hash is None:
                continue
            candidate_row = {
                "clip_key": candidate_clip_key,
                "clip_name": candidate_clip.get("name"),
                "binding_index": candidate_binding.get("binding_index"),
                "attribute": candidate_binding.get("attribute"),
                "type_id": candidate_binding.get("type_id"),
                "class_id": candidate_binding.get("class_id")
            }
            if candidate_binding.get("is_pptr_curve"):
                global_pptr_bindings_by_hash.setdefault(candidate_hash, []).append(candidate_row)
                continue
            global_non_pptr_bindings_by_hash.setdefault(candidate_hash, []).append(candidate_row)
    streamed_curves = clip.get("streamed_pptr_curves", [])
    pptr_binding_path_checks = []
    for binding in bindings:
        path_hash = binding.get("path_hash")
        same_index_streamed_curves = [
            curve for curve in streamed_curves
            if curve.get("generic_binding_index") == binding.get("generic_binding_index")
        ]
        streamed_curve_signature_matches = [
            curve for curve in same_index_streamed_curves
            if curve.get("path_hash") == binding.get("path_hash")
            and curve.get("attribute") == binding.get("attribute")
            and curve.get("type_id") == binding.get("type_id")
            and curve.get("class_id") == binding.get("class_id")
        ]
        same_hash_rows = [
            row for row in serialized_bindings
            if row.get("path_hash") == path_hash and not row.get("is_pptr_curve")
        ]
        same_index_rows = [
            row for row in serialized_bindings
            if row.get("binding_index") == binding.get("generic_binding_index")
        ]
        pptr_binding_path_checks.append({
            "generic_binding_index": binding.get("generic_binding_index"),
            "streamed_pptr_curve_same_index_count": len(same_index_streamed_curves),
            "streamed_pptr_curve_signature_match_count": len(streamed_curve_signature_matches),
            "streamed_pptr_curve_signature_match_status": (
                "matched_index_and_signature" if streamed_curve_signature_matches
                else "no_streamed_curve_signature_match"
            ),
            "streamed_pptr_curve_keyframe_count": sum(
                curve.get("keyframe_count", 0) for curve in streamed_curve_signature_matches
            ),
            "streamed_pptr_curve_time_range": (
                {
                    "first_keyframe_time": min(
                        key.get("time") for curve in streamed_curve_signature_matches
                        for key in curve.get("keyframes", [])
                        if isinstance(key.get("time"), (int, float))
                    ),
                    "last_keyframe_time": max(
                        key.get("time") for curve in streamed_curve_signature_matches
                        for key in curve.get("keyframes", [])
                        if isinstance(key.get("time"), (int, float))
                    )
                } if any(
                    isinstance(key.get("time"), (int, float))
                    for curve in streamed_curve_signature_matches
                    for key in curve.get("keyframes", [])
                ) else None
            ),
            "streamed_pptr_curve_distinct_mapping_index_count": len({
                key.get("mapping_index")
                for curve in streamed_curve_signature_matches
                for key in curve.get("keyframes", [])
                if key.get("mapping_index") is not None
            }),
            "streamed_pptr_curve_distinct_sprite_name_count": len({
                key.get("sprite_name")
                for curve in streamed_curve_signature_matches
                for key in curve.get("keyframes", [])
                if key.get("sprite_name")            }),
            "streamed_pptr_curve_keyframe_timeline": [{
                "time": key.get("time"),
                "mapping_index": key.get("mapping_index"),
                "sprite_name": key.get("sprite_name"),
                "sprite_key": key.get("sprite_key"),
                "inferred_initial": key.get("inferred_initial"),
                "resolution": key.get("resolution")
            } for curve in streamed_curve_signature_matches
              for key in curve.get("keyframes", [])],
            "streamed_pptr_curve_sprite_names": sorted({
                key.get("sprite_name")
                for curve in streamed_curve_signature_matches
                for key in curve.get("keyframes", [])
                if key.get("sprite_name")
            }),
            "serialized_binding_index_match_count": len(same_index_rows),
            "serialized_binding_index_matches": [{
                "binding_index": row.get("binding_index"),
                "path_hash": row.get("path_hash"),
                "attribute": row.get("attribute"),
                "type_id": row.get("type_id"),
                "class_id": row.get("class_id"),
                "is_pptr_curve": row.get("is_pptr_curve")
            } for row in same_index_rows],
            "serialized_binding_index_match_status": (
                "matched_exact_index" if same_index_rows
                else "no_serialized_row_at_index"
            ),
            "path_hash": path_hash,
            "matching_non_pptr_binding_count": len(same_hash_rows),
            "matching_non_pptr_binding_indices": [row.get("binding_index") for row in same_hash_rows],
            "matching_non_pptr_bindings": [{
                "binding_index": row.get("binding_index"),
                "path_hash": row.get("path_hash"),
                "attribute": row.get("attribute"),
                "type_id": row.get("type_id"),
                "class_id": row.get("class_id")
            } for row in same_hash_rows],
            "same_clip_non_pptr_path_hashes": sorted({
                row.get("path_hash") for row in serialized_bindings
                if not row.get("is_pptr_curve") and row.get("path_hash") is not None
            }),
            "has_same_clip_transform_binding": bool(same_hash_rows),
            "global_non_pptr_binding_match_count": len(global_non_pptr_bindings_by_hash.get(path_hash, [])),
            "global_non_pptr_binding_matches": global_non_pptr_bindings_by_hash.get(path_hash, [])[:50],
            "global_non_pptr_binding_matches_truncated": len(global_non_pptr_bindings_by_hash.get(path_hash, [])) > 50,
            "global_pptr_binding_match_count": len(global_pptr_bindings_by_hash.get(path_hash, [])),
            "global_pptr_binding_matches": global_pptr_bindings_by_hash.get(path_hash, [])[:50],
            "global_pptr_binding_matches_truncated": len(global_pptr_bindings_by_hash.get(path_hash, [])) > 50,
            "external_clip_pptr_binding_match_count": sum(
                row.get("clip_key") != clip_key
                for row in global_pptr_bindings_by_hash.get(path_hash, [])
            ),
            "external_clip_pptr_binding_matches": [
                row for row in global_pptr_bindings_by_hash.get(path_hash, [])
                if row.get("clip_key") != clip_key
            ][:50],
            "external_clip_pptr_binding_matches_truncated": sum(
                row.get("clip_key") != clip_key
                for row in global_pptr_bindings_by_hash.get(path_hash, [])
            ) > 50,
            "pptr_hash_reuse_status": (
                "reused_by_other_clips" if any(
                    row.get("clip_key") != clip_key
                    for row in global_pptr_bindings_by_hash.get(path_hash, [])
                ) else "only_present_in_this_clip"
            ),
            "path_hash_match_status": "matched_same_clip_binding" if same_hash_rows else "no_same_clip_binding_hash"
        })
    return {
        "pptr_generic_binding_count": len(bindings),
        "pptr_generic_binding_details": [{
            "generic_binding_index": row.get("generic_binding_index"),
            "path_hash": row.get("path_hash"),
            "attribute": row.get("attribute"),
            "type_id": row.get("type_id"),
            "class_id": row.get("class_id"),
            "is_pptr_curve": row.get("is_pptr_curve")
        } for row in bindings],
        "pptr_curve_mapping_count": len(mappings),
        "pptr_mapping_record_count": len(mappings),
        "sprite_mapping_status": sprite_mapping_status,
        "serialized_binding_count": len(serialized_bindings),
        "pptr_binding_path_checks": pptr_binding_path_checks,
        "pptr_bindings_without_same_clip_transform_binding_count": sum(not row["has_same_clip_transform_binding"] for row in pptr_binding_path_checks),
        "hierarchy_candidate_count": len(hierarchy_candidates),
        "hierarchy_candidates": hierarchy_candidates,
        "streamed_pptr_curve_count": len(clip.get("streamed_pptr_curves", [])),
        "streamed_pptr_keyframe_count": sum(curve.get("keyframe_count", 0) for curve in clip.get("streamed_pptr_curves", [])),
        "streamed_pptr_sprite_names": sorted({key.get("sprite_name") for curve in clip.get("streamed_pptr_curves", []) for key in curve.get("keyframes", []) if key.get("sprite_name")}),
        "resolved_sprite_mapping_count": sum(bool(row.get("resolved_sprite_name")) for row in mappings),
        "unresolved_sprite_mapping_count": sum(not bool(row.get("resolved_sprite_name")) for row in mappings),
        "sprite_mapping_status": (
            "no_mapping_records" if not mappings
            else "all_resolved" if all(bool(row.get("resolved_sprite_name")) for row in mappings)
            else "all_unresolved" if not any(bool(row.get("resolved_sprite_name")) for row in mappings)
            else "partially_unresolved"
        ),
        "animation_binding_count": sum(
            any(binding.get("mapping_index") == row.get("mapping_index")
                for binding in sprite_bindings_by_clip_key.get(json.dumps(clip_key, sort_keys=True), []))
            for row in mappings
        ),
        "unmatched_animation_binding_count": sum(
            not any(binding.get("mapping_index") == row.get("mapping_index")
                    for binding in sprite_bindings_by_clip_key.get(json.dumps(clip_key, sort_keys=True), []))
            for row in mappings
        ),
        "resolved_sprite_names": sorted({row.get("resolved_sprite_name") for row in mappings if row.get("resolved_sprite_name")}),
        "sprite_mapping_details": [{
            "mapping_index": row.get("mapping_index"),
            "pointer": row.get("pointer"),
            "resolved_object_key": row.get("resolved_object_key"),
            "resolved_sprite_name": row.get("resolved_sprite_name"),
            "resolution": row.get("resolution"),
            "has_resolved_sprite": bool(row.get("resolved_sprite_name")),
            "has_animation_binding": any(
                binding.get("mapping_index") == row.get("mapping_index")
                for binding in sprite_bindings_by_clip_key.get(json.dumps(clip_key, sort_keys=True), [])
            ),
            "animation_binding_status": "matched" if any(
                binding.get("mapping_index") == row.get("mapping_index")
                for binding in sprite_bindings_by_clip_key.get(json.dumps(clip_key, sort_keys=True), [])
            ) else "no_hierarchy_binding_record",
            "animation_binding": next(({
                "generic_binding_index": binding.get("generic_binding_index"),
                "path_hash": binding.get("path_hash"),
                "candidate_relative_paths": binding.get("candidate_relative_paths", []),
                "candidate_component_types": binding.get("candidate_component_types", []),
                "controller_name": binding.get("controller_name"),
                "animator_game_object_name": binding.get("animator_game_object_name")
            } for binding in sprite_bindings_by_clip_key.get(json.dumps(clip_key, sort_keys=True), [])
              if binding.get("mapping_index") == row.get("mapping_index")), None)
        } for row in mappings],
        "pptr_mapping_resolved_object_group_count": len({
            json.dumps(row.get("resolved_object_key"), sort_keys=True)
            for row in mappings if row.get("resolved_object_key") is not None
        }),
        "pptr_mapping_duplicate_resolved_object_groups": [{
            "resolved_object_key": object_key,
            "resolved_sprite_name": next((
                row.get("resolved_sprite_name") for row in mappings
                if row.get("resolved_object_key") == object_key
            ), None),
            "mapping_indices": [
                row.get("mapping_index") for row in mappings
                if row.get("resolved_object_key") == object_key
            ],
            "mapping_record_count": sum(
                row.get("resolved_object_key") == object_key for row in mappings
            )
        } for object_key in sorted({
            json.dumps(row.get("resolved_object_key"), sort_keys=True)
            for row in mappings if row.get("resolved_object_key") is not None
        }) if sum(
            row.get("resolved_object_key") == json.loads(object_key) for row in mappings
        ) > 1],
        "pptr_generic_binding_indices": [row.get("generic_binding_index") for row in bindings]
    }

sprite_bindings_by_clip_key = {}
for binding in sprite_binding_report.get("rows", []):
    clip_key = binding.get("clip_key")
    if isinstance(clip_key, list) and len(clip_key) == 2:
        sprite_bindings_by_clip_key.setdefault(json.dumps(clip_key, sort_keys=True), []).append(binding)
def compare_pptr_sprite_timelines(base_evidence, override_evidence):
    def timeline(evidence):
        return [
            key
            for check in evidence.get("pptr_binding_path_checks", [])
            for key in check.get("streamed_pptr_curve_keyframe_timeline", [])
        ]
    base_rows = timeline(base_evidence or {})
    override_rows = timeline(override_evidence or {})
    def add_sprite_object_evidence(rows):
        enriched = []
        for row in rows:
            sprite_key = row.get("sprite_key")
            object_evidence = raw_sprite_objects_by_key.get(
                json.dumps(sprite_key, sort_keys=True)
            ) if isinstance(sprite_key, list) else None
            enriched.append({**row, "sprite_object_evidence": object_evidence})
        return enriched
    base_rows = add_sprite_object_evidence(base_rows)
    override_rows = add_sprite_object_evidence(override_rows)
    if not base_rows or not override_rows:
        return {
            "comparison_status": "insufficient_timeline_evidence",
            "base_keyframe_count": len(base_rows),
            "override_keyframe_count": len(override_rows),
            "sprite_name_sequence_changed": None,
            "sprite_object_reference_sequence_changed": None
        }
    base_names = [(row.get("time"), row.get("sprite_name")) for row in base_rows]
    override_names = [(row.get("time"), row.get("sprite_name")) for row in override_rows]
    base_objects = [(row.get("time"), row.get("sprite_key")) for row in base_rows]
    override_objects = [(row.get("time"), row.get("sprite_key")) for row in override_rows]
    names_changed = base_names != override_names
    objects_changed = base_objects != override_objects
    if not objects_changed:
        identity_relation = "same_object_references"
    elif not names_changed:
        identity_relation = "different_objects_same_sprite_names"
    else:
        identity_relation = "different_objects_and_sprite_names"
    return {
        "comparison_status": "compared",
        "base_keyframe_count": len(base_rows),
        "override_keyframe_count": len(override_rows),
        "sprite_name_sequence_changed": names_changed,
        "sprite_object_reference_sequence_changed": objects_changed,
        "sprite_object_identity_relation": identity_relation,
        "base_timeline": base_rows,
        "override_timeline": override_rows
    }

# Per-AnimatorOverrideController substitutions; one base graph may be shared
# by multiple prefabs with different effective animation clips.
override_clips_by_controller_key = {}
for controller_row in controller_links_report.get("controllers", []):
    if controller_row.get("type") != "AnimatorOverrideController":
        continue
    controller_key = controller_row.get("key")
    if not isinstance(controller_key, list) or len(controller_key) != 2:
        continue
    substitutions = {}
    for link in controller_row.get("resolved_clip_links", []):
        original = link.get("m_OriginalClip", {})
        override = link.get("m_OverrideClip", {})
        original_target = original.get("target")
        override_target = override.get("target")
        if (isinstance(original_target, list) and len(original_target) == 2
                and isinstance(override_target, list) and len(override_target) == 2):            substitutions[json.dumps(original_target, sort_keys=True)] = {
                "base_clip_key": original_target,
                "base_clip_name": original.get("clip_name"),
                "base_clip_raw_evidence": raw_animation_by_clip_key.get(json.dumps(original_target, sort_keys=True)),
                "base_clip_pptr_curve_evidence": pptr_clip_evidence(original_target),
                "override_clip_key": override_target,
                "override_clip_name": override.get("clip_name"),
                "override_clip_raw_evidence": raw_animation_by_clip_key.get(json.dumps(override_target, sort_keys=True)),
                "override_clip_pptr_curve_evidence": pptr_clip_evidence(override_target),
                "base_override_sprite_timeline_comparison": compare_pptr_sprite_timelines(
                    pptr_clip_evidence(original_target),
                    pptr_clip_evidence(override_target)
                ),
                "base_override_pptr_binding_comparison": {
                    "base_bindings": pptr_clip_evidence(original_target).get("pptr_generic_binding_details", []),
                    "override_bindings": pptr_clip_evidence(override_target).get("pptr_generic_binding_details", []),
                    "binding_index_pairs": [{
                        "generic_binding_index": base_binding.get("generic_binding_index"),
                        "base_path_hash": base_binding.get("path_hash"),
                        "override_path_hash": next((
                            override_binding.get("path_hash")
                            for override_binding in pptr_clip_evidence(override_target).get("pptr_generic_binding_details", [])
                            if override_binding.get("generic_binding_index") == base_binding.get("generic_binding_index")
                        ), None),
                        "path_hash_changed": base_binding.get("path_hash") != next((
                            override_binding.get("path_hash")
                            for override_binding in pptr_clip_evidence(override_target).get("pptr_generic_binding_details", [])
                            if override_binding.get("generic_binding_index") == base_binding.get("generic_binding_index")
                        ), None)
                    } for base_binding in pptr_clip_evidence(original_target).get("pptr_generic_binding_details", [])]
                },
                "resolution": override.get("resolution"),
                "override_sprite_binding_count": len(sprite_bindings_by_clip_key.get(json.dumps(override_target, sort_keys=True), [])),
                "override_sprite_path_match_count": sum(bool(row.get("candidate_relative_paths")) for row in sprite_bindings_by_clip_key.get(json.dumps(override_target, sort_keys=True), [])),
                "override_initial_sprite_names": sorted({row.get("initial_sprite_name") for row in sprite_bindings_by_clip_key.get(json.dumps(override_target, sort_keys=True), []) if row.get("initial_sprite_name")})
            }
    override_clips_by_controller_key[json.dumps(controller_key, sort_keys=True)] = substitutions

runtime_animators = plant_runtime.get("animators", [])
runtime_types = catalog.get("runtime_types", [])
controllers = anim.get("controllers", [])
pattern = re.compile(r"shoot|anim|attack|fire|bullet|projectile", re.I)

def relevant_methods(t):
    return [
        {"line": m.get("line"), "signature": m.get("signature")}
        for m in t.get("methods", [])
        if pattern.search(m.get("signature", ""))
    ]

def relevant_fields(t):
    return [
        f for f in t.get("fields", [])
        if pattern.search(f.get("name", "") + " " + f.get("type", ""))
    ]

base = next((t for t in runtime_types if t.get("name") == "Plant"), None)
base_methods = relevant_methods(base) if base else []
base_fields = relevant_fields(base) if base else []
plant_enum = catalog.get("plant_type_enum") or {}
enum_values = plant_enum.get("values", [])
enum_by_name = {v.get("name", "").casefold(): v for v in enum_values}
rows = []
for controller in controllers:
    name = controller.get("name", "")
    candidates = [
        t for t in runtime_types
        if t.get("name", "").casefold() == name.casefold()
    ]
    enum_match = enum_by_name.get(name.casefold())
    # Correlate the controller with serialized Animator components and their
    # independently reconstructed plant hierarchy / SpriteRenderer evidence.
    assigned_animators = [
        a for a in runtime_animators
        if a.get("controller_name", "").casefold() == name.casefold()
    ]
    enum_name = enum_match.get("name") if enum_match else None
    plant_type_confirmed_animators = [
        a for a in assigned_animators
        if enum_name in (a.get("matched_plant_types") or [])
    ]
    rows.append({
        "animator_controller": name,
        "controller_key": controller.get("key"),
        "parameters": controller.get("parameters", []),
        "matching_plant_type_enum": ({
            "name": enum_match.get("name"),
            "value": enum_match.get("value"),
            "line": enum_match.get("line"),
            "type_def_index": plant_enum.get("type_def_index")
        } if enum_match else None),
        "matching_runtime_types": [{
            "name": t.get("name"),
            "type_def_index": t.get("type_def_index"),
            "declaration": t.get("declaration"),
            "relevant_fields": relevant_fields(t),
            "relevant_method_signatures": relevant_methods(t)
        } for t in candidates],
        "serialized_runtime_animator_assignments": [{
            "animator_key": a.get("animator_key"),
            "game_object_name": a.get("game_object_name"),
            "matched_plant_types": a.get("matched_plant_types", []),
            "hierarchy": a.get("hierarchy", []),
            "sprite_renderer_count": a.get("sprite_renderer_count"),
            "resolved_sprite_link_count": a.get("resolved_sprite_link_count")
        } for a in assigned_animators],
        "serialized_runtime_animators_matching_enum_plant_type": [{
            "animator_key": a.get("animator_key"),
            "game_object_name": a.get("game_object_name"),
            "matched_plant_types": a.get("matched_plant_types", []),
            "hierarchy": a.get("hierarchy", []),
            "sprite_renderer_count": a.get("sprite_renderer_count"),
            "resolved_sprite_link_count": a.get("resolved_sprite_link_count")
        } for a in plant_type_confirmed_animators],
        "base_plant_relevant_fields": base_fields,
        "base_plant_method_signatures": base_methods
    })

# Use the reconstructed plant runtime report as the authoritative inventory.
# Controller-name matching is supplemental and must not drop special prefabs.
controller_links_by_key = {}
for row in rows:
    for assignment in row["serialized_runtime_animator_assignments"]:
        key = json.dumps(assignment.get("animator_key"), sort_keys=True)
        link = controller_links_by_key.setdefault(key, {
            "controller_names": [],
            "controller_enum_plant_types": []
        })
        enum_name = (row.get("matching_plant_type_enum") or {}).get("name")
        if row["animator_controller"] not in link["controller_names"]:
            link["controller_names"].append(row["animator_controller"])
        if enum_name and enum_name not in link["controller_enum_plant_types"]:
            link["controller_enum_plant_types"].append(enum_name)

unique_animators = []
for animator in runtime_animators:
    key = json.dumps(animator.get("animator_key"), sort_keys=True)
    link = controller_links_by_key.get(key, {})
    item = {
        "animator_key": animator.get("animator_key"),
        "game_object_name": animator.get("game_object_name"),
        "controller_name": animator.get("controller_name"),
        "matched_plant_types": animator.get("matched_plant_types", []),
        "hierarchy": animator.get("hierarchy", []),
        "sprite_renderer_count": animator.get("sprite_renderer_count"),
        "resolved_sprite_link_count": animator.get("resolved_sprite_link_count"),
        "controller_names": link.get("controller_names", []),
        "controller_enum_plant_types": link.get("controller_enum_plant_types", [])
    }
    actual = set(item["matched_plant_types"])
    expected = set(item["controller_enum_plant_types"])
    item["enum_hierarchy_match"] = sorted(actual & expected)
    item["enum_hierarchy_mismatch"] = sorted(expected - actual)
    item["has_controller_name_link"] = bool(item["controller_names"])
    item["has_plant_hierarchy_type_evidence"] = bool(actual)
    item["classification"] = (
        "direct_enum_controller_match" if item["enum_hierarchy_match"]
        else "variant_or_alias_controller_with_plant_type_evidence" if actual and item["has_controller_name_link"]
        else "plant_type_evidence_without_controller_name_link" if actual
        else "unclassified_animator"
    )
    unique_animators.append(item)

# Attach the serialized animation graph to each plant Animator. This makes# the plant inventory directly traceable to its controller parameters, states,
# transitions, clips, and SpriteRenderer binding coverage.
# Resolve each serialized Animator to its exact controller object key.
# Names alone are ambiguous: multiple controller assets can share a name.
controller_key_by_animator_key = {}
controller_resolution_debug_by_animator_key = {}
override_clips_by_animator_key = {}
for linked_animator in controller_links_report.get("animators", []):
    animator_key = linked_animator.get("key")
    # AnimatorOverrideController is a wrapper around a base AnimatorController.
    # Prefer the resolved underlying controller PPtr; direct controllers use
    # their own target. This avoids joining the override wrapper as a graph.
    controller_target = linked_animator.get("base_controller_target")
    if not controller_target:
        controller_target = linked_animator.get("controller_target")
    if animator_key:
        animator_key_json = json.dumps(animator_key, sort_keys=True)
        serialized_controller_target = linked_animator.get("controller_target")
        if isinstance(serialized_controller_target, list) and len(serialized_controller_target) == 2:
            override_map = override_clips_by_controller_key.get(
                json.dumps(serialized_controller_target, sort_keys=True), {})
            if override_map:
                override_clips_by_animator_key[animator_key_json] = override_map
        controller_resolution_debug_by_animator_key[animator_key_json] = {
            "serialized_controller_target": linked_animator.get("controller_target"),
            "serialized_controller_name": linked_animator.get("controller_name"),
            "base_controller_target": linked_animator.get("base_controller_target"),
            "base_controller_name": linked_animator.get("base_controller_name"),
            "base_controller_resolution": linked_animator.get("base_controller_resolution"),
        }
    if animator_key and controller_target and len(controller_target) == 2:
        controller_key_by_animator_key[json.dumps(animator_key, sort_keys=True)] = controller_target

profiles_by_key = {
    json.dumps(controller.get("key"), sort_keys=True): controller
    for controller in controllers
}
for item in unique_animators:
    animator_key = json.dumps(item.get("animator_key"), sort_keys=True)
    controller_ref = controller_key_by_animator_key.get(animator_key)
    profile = None
    if controller_ref:
        # Use the exact resolved controller key, including its asset-file name.
        profile = profiles_by_key.get(json.dumps(controller_ref, sort_keys=True))
    profiles = []
    if profile:
        profile_states = []
        for machine in profile.get("state_machines", []):
            for state in machine.get("states", []):
                profile_states.append({
                    "state": state.get("name"),
                    "is_looping": state.get("is_looping"),
                    "motions": [{
                        "clip_key": motion.get("clip_key"),
                        "clip_name": motion.get("clip_name"),
                        "resolved": motion.get("resolved"),
                        "sprite_binding_count": motion.get("sprite_binding_count"),
                        "sprite_path_match_count": motion.get("sprite_path_match_count")
                    } for motion in state.get("motions", [])],
                    "transitions": [{
                        "name": transition.get("name"),
                        "destination_state": transition.get("destination_state"),
                        "has_exit_time": transition.get("has_exit_time"),
                        "exit_time": transition.get("exit_time"),
                        "duration": transition.get("duration"),
                        "conditions": transition.get("conditions", [])
                    } for transition in state.get("transitions", [])]
                })
        any_state_transitions = []
        for machine in profile.get("state_machines", []):
            for transition in machine.get("any_state_transitions", []):
                any_state_transitions.append({
                    "state_machine_index": machine.get("index"),
                    "transition": transition
                })
        # Apply this Animator's overrides to the copied base-controller graph.
        # Keep both identities auditable. Sprite-binding counts belong to the
        # base clip, so clear them when a different override clip takes effect.
        animator_overrides = override_clips_by_animator_key.get(animator_key, {})
        applied_overrides = []
        for state in profile_states:
            for motion in state["motions"]:
                substitution = animator_overrides.get(
                    json.dumps(motion.get("clip_key"), sort_keys=True))
                if not substitution:
                    continue
                motion["base_clip_key"] = substitution["base_clip_key"]
                motion["base_clip_name"] = substitution["base_clip_name"]
                motion["clip_key"] = substitution["override_clip_key"]
                motion["clip_name"] = substitution["override_clip_name"]
                motion["override_applied"] = True
                motion["sprite_binding_count"] = None
                motion["sprite_path_match_count"] = None
                applied_overrides.append({"state": state.get("state"), **substitution})
        profiles.append({
            "controller_key": profile.get("key"),
            "controller_name": profile.get("name"),
            "animator_override_clip_count": len(applied_overrides),
            "animator_override_clips": applied_overrides,
            "parameters": [{
                "name": parameter.get("name"),
                "type": parameter.get("m_Type"),
                "id": parameter.get("m_ID")
            } for parameter in profile.get("parameters", [])],
            "states": profile_states,
            "any_state_transitions": any_state_transitions
        })
    item["controller_graph_join_debug"] = controller_resolution_debug_by_animator_key.get(animator_key, {})
    item["controller_graph_key_present_in_profile_report"] = bool(profile)
    item["animation_profiles"] = profiles
    item["animation_profile_count"] = len(profiles)
    item["controller_resolution"] = "exact_serialized_pointer" if profile else "unresolved"
    base_controller_names = sorted({
        p.get("controller_name") for p in profiles if p.get("controller_name")
    })
    item["base_controller_graph_names"] = base_controller_names
    item["has_base_controller_graph_link"] = bool(base_controller_names)
    if item["has_plant_hierarchy_type_evidence"] and not item["has_controller_name_link"] and base_controller_names:
        item["classification"] = "plant_type_evidence_with_base_controller_graph_link"

animators_with_animation_profiles = [
    item for item in unique_animators if item["animation_profiles"]
]
animators_with_trigger_parameters = [
    item for item in animators_with_animation_profiles
    if any(parameter.get("type") == 9
           for profile in item["animation_profiles"]
           for parameter in profile["parameters"])
]
animation_state_count = sum(
    len(profile["states"])
    for item in unique_animators
    for profile in item["animation_profiles"]
)
animation_transition_count = sum(
    len(state["transitions"])
    for item in unique_animators
    for profile in item["animation_profiles"]
    for state in profile["states"]
)
animation_motion_count = sum(
    len(state["motions"])
    for item in unique_animators
    for profile in item["animation_profiles"]
    for state in profile["states"]
)
animation_sprite_binding_count = sum(
    motion.get("sprite_binding_count") or 0
    for item in unique_animators
    for profile in item["animation_profiles"]
    for state in profile["states"]
    for motion in state["motions"]
)
animation_sprite_path_match_count = sum(
    motion.get("sprite_path_match_count") or 0
    for item in unique_animators
    for profile in item["animation_profiles"]
    for state in profile["states"]
    for motion in state["motions"]
)

unique_confirmed_assignments = [
    item for item in unique_animators if item["enum_hierarchy_match"]
]
unique_unconfirmed_assignments = [
    item for item in unique_animators if not item["enum_hierarchy_match"]
]
variant_or_alias_animators = [
    item for item in unique_animators
    if item["classification"] == "variant_or_alias_controller_with_plant_type_evidence"
]
unlinked_but_typed_animators = [
    item for item in unique_animators
    if item["classification"] == "plant_type_evidence_without_controller_name_link"
]
base_graph_linked_typed_animators = [
    item for item in unique_animators
    if item["classification"] == "plant_type_evidence_with_base_controller_graph_link"
]
unclassified_animators = [
    item for item in unique_animators
    if item["classification"] == "unclassified_animator"
]
runtime_animators_without_controller_name_link = [
    item for item in unique_animators if not item["has_controller_name_link"]
]
# Summarize effective override clip sprite evidence separately from base clips.
override_evidence_rows = [
    substitution
    for item in unique_animators
    for profile in item.get("animation_profiles", [])
    for substitution in profile.get("animator_override_clips", [])
]
override_timeline_comparisons = [
    {
        "animator": item.get("game_object_name"),
        "controller_names": item.get("controller_names", []),
        "state": substitution.get("state"),
        "base_clip_name": substitution.get("base_clip_name"),
        "override_clip_name": substitution.get("override_clip_name"),
        **substitution.get("base_override_sprite_timeline_comparison", {})
    }
    for item in unique_animators
    for profile in item.get("animation_profiles", [])
    for substitution in profile.get("animator_override_clips", [])
]
override_timeline_comparison_summary = {
    "total_override_count": len(override_timeline_comparisons),
    "compared_count": sum(row.get("comparison_status") == "compared" for row in override_timeline_comparisons),
    "insufficient_timeline_evidence_count": sum(
        row.get("comparison_status") != "compared" for row in override_timeline_comparisons
    ),
    "sprite_name_sequence_changed_count": sum(
        row.get("sprite_name_sequence_changed") is True for row in override_timeline_comparisons
    ),
    "sprite_object_reference_sequence_changed_count": sum(
        row.get("sprite_object_reference_sequence_changed") is True for row in override_timeline_comparisons
    ),
    "different_objects_same_sprite_names_count": sum(
        row.get("sprite_object_identity_relation") == "different_objects_same_sprite_names"
        for row in override_timeline_comparisons
    ),
    "same_object_references_count": sum(
        row.get("sprite_object_identity_relation") == "same_object_references"
        for row in override_timeline_comparisons
    ),
    "comparisons": override_timeline_comparisons
}
def override_has_sprite_evidence(row):
    pptr = row.get("override_clip_pptr_curve_evidence") or {}
    return bool(
        (row.get("override_sprite_binding_count") or 0)
        or (pptr.get("streamed_pptr_curve_count") or 0)
        or (pptr.get("resolved_sprite_mapping_count") or 0)
    )

override_sprite_evidence_summary = {
    "applied_override_clip_count": len(override_evidence_rows),
    "overrides_with_sprite_bindings_count": sum(
        (row.get("override_sprite_binding_count") or 0) > 0
        for row in override_evidence_rows
    ),
    "overrides_with_streamed_pptr_sprite_evidence_count": sum(
        (row.get("override_clip_pptr_curve_evidence") or {}).get("streamed_pptr_curve_count", 0) > 0
        for row in override_evidence_rows
    ),
    "overrides_with_any_sprite_evidence_count": sum(
        override_has_sprite_evidence(row) for row in override_evidence_rows
    ),
    "overrides_with_sprite_path_matches_count": sum(
        (row.get("override_sprite_path_match_count") or 0) > 0
        for row in override_evidence_rows
    ),
    "overrides_without_sprite_evidence_count": sum(
        not override_has_sprite_evidence(row) for row in override_evidence_rows
    ),
    "total_override_sprite_binding_count": sum(
        row.get("override_sprite_binding_count") or 0
        for row in override_evidence_rows
    ),
    "total_override_streamed_pptr_curve_count": sum(
        (row.get("override_clip_pptr_curve_evidence") or {}).get("streamed_pptr_curve_count", 0)
        for row in override_evidence_rows
    ),
    "total_override_streamed_pptr_keyframe_count": sum(
        (row.get("override_clip_pptr_curve_evidence") or {}).get("streamed_pptr_keyframe_count", 0)
        for row in override_evidence_rows
    ),
    "total_override_resolved_sprite_mapping_count": sum(
        (row.get("override_clip_pptr_curve_evidence") or {}).get("resolved_sprite_mapping_count", 0)
        for row in override_evidence_rows
    ),
    "override_sprite_mapping_status_counts": {
        status: sum(
            (row.get("override_clip_pptr_curve_evidence") or {}).get("sprite_mapping_status") == status
            for row in override_evidence_rows
        )
        for status in ("no_mapping_records", "all_resolved", "partially_unresolved", "all_unresolved")
    },
    "total_override_mappings_with_animation_binding": sum(
        (row.get("override_clip_pptr_curve_evidence") or {}).get("animation_binding_count", 0)
        for row in override_evidence_rows
    ),
    "total_override_mappings_without_animation_binding": sum(
        (row.get("override_clip_pptr_curve_evidence") or {}).get("unmatched_animation_binding_count", 0)
        for row in override_evidence_rows
    ),
    "total_override_sprite_path_match_count": sum(
        row.get("override_sprite_path_match_count") or 0
        for row in override_evidence_rows
    ),
    "overrides_without_sprite_evidence": [
        {
            "state": row.get("state"),
            "base_clip_name": row.get("base_clip_name"),
            "override_clip_name": row.get("override_clip_name"),
            "override_clip_key": row.get("override_clip_key"),
            "resolution": row.get("resolution"),
            "pptr_evidence": row.get("override_clip_pptr_curve_evidence")
        }
        for row in override_evidence_rows
        if not override_has_sprite_evidence(row)
    ]
}
report = {
    "controller_count": len(rows),
    "controllers_matching_plant_type_enum": sum(bool(r["matching_plant_type_enum"]) for r in rows),
    "controllers_with_matching_runtime_type": sum(bool(r["matching_runtime_types"]) for r in rows),
    "controllers_with_serialized_runtime_animator_assignment": sum(bool(r["serialized_runtime_animator_assignments"]) for r in rows),
    "controllers_with_plant_type_confirmed_serialized_animator": sum(bool(r["serialized_runtime_animators_matching_enum_plant_type"]) for r in rows),
    "serialized_runtime_animator_assignment_count_including_repeated_controller_names": sum(len(r["serialized_runtime_animator_assignments"]) for r in rows),
    "serialized_runtime_animators_matching_enum_plant_type_count_including_repeated_controller_names": sum(len(r["serialized_runtime_animators_matching_enum_plant_type"]) for r in rows),
    "unique_serialized_runtime_animator_assignment_count": len(unique_animators),
    "animators_with_animation_profiles_count": len(animators_with_animation_profiles),
    "animators_with_trigger_parameters_count": len(animators_with_trigger_parameters),
    "animators_with_exact_controller_resolution_count": sum(item["controller_resolution"] == "exact_serialized_pointer" for item in unique_animators),
    "animators_with_unresolved_controller_resolution_count": sum(item["controller_resolution"] != "exact_serialized_pointer" for item in unique_animators),
    "animation_state_count_across_plant_animators": animation_state_count,
    "animation_transition_count_across_plant_animators": animation_transition_count,
    "animation_motion_count_across_plant_animators": animation_motion_count,
    "animation_sprite_binding_count_across_plant_animators": animation_sprite_binding_count,
    "animation_sprite_path_match_count_across_plant_animators": animation_sprite_path_match_count,
    "sprite_texture_crop_summary": {
        "sprite_object_count": len(raw_sprite_objects_by_key),
        "geometry_classification_counts": {
            classification: sum(
                (item.get("texture_source_geometry") or {}).get("classification") == classification
                for item in raw_sprite_objects_by_key.values()
            )
            for classification in (
                "texture_matches_sprite_dimensions",
                "sprite_rect_fits_inside_larger_texture",
                "sprite_rect_outside_or_incompatible_with_texture",
                "geometry_unavailable"
            )
        },
        "crop_region_count": sum(
            bool((item.get("texture_source_geometry") or {}).get("crop_region"))
            for item in raw_sprite_objects_by_key.values()
        ),
        "valid_crop_bounds_count": sum(
            (item.get("texture_source_geometry") or {}).get("crop_region", {}).get("bounds_valid") is True
            for item in raw_sprite_objects_by_key.values()
        ),
        "invalid_crop_bounds_count": sum(
            (item.get("texture_source_geometry") or {}).get("crop_region", {}).get("bounds_valid") is False
            for item in raw_sprite_objects_by_key.values()
        ),
        "crop_region_examples": [
            {
                "sprite_object_key": item.get("object_key"),
                "sprite_name": item.get("name"),
                "geometry": item.get("texture_source_geometry")
            }
            for item in raw_sprite_objects_by_key.values()
            if (item.get("texture_source_geometry") or {}).get("crop_region")
        ][:25]
    },
    "override_sprite_evidence_summary": override_sprite_evidence_summary,
    "override_timeline_comparison_summary": override_timeline_comparison_summary,
    "animators_without_animation_profiles": [
        {"animator_key": item["animator_key"], "game_object_name": item["game_object_name"],
         "controller_name": item["controller_name"], "controller_names": item["controller_names"]}
        for item in unique_animators if not item["animation_profiles"]
    ],
    "unique_serialized_runtime_animators_matching_enum_plant_type_count": len(unique_confirmed_assignments),
    "unique_serialized_runtime_animators_without_enum_hierarchy_match_count": len(unique_unconfirmed_assignments),
    "runtime_animators_without_controller_name_link_count": len(runtime_animators_without_controller_name_link),
    "variant_or_alias_controller_animator_count": len(variant_or_alias_animators),
    "variant_or_alias_controller_animators": variant_or_alias_animators,
    "plant_type_evidence_without_controller_name_link_count": len(unlinked_but_typed_animators),
    "plant_type_evidence_without_controller_name_link": unlinked_but_typed_animators,
    "plant_type_evidence_with_base_controller_graph_link_count": len(base_graph_linked_typed_animators),
    "plant_type_evidence_with_base_controller_graph_link": base_graph_linked_typed_animators,
    "unclassified_animator_count": len(unclassified_animators),
    "unclassified_animators": unclassified_animators,
    "runtime_animators_without_controller_name_link": runtime_animators_without_controller_name_link,
    "unique_serialized_runtime_animators": unique_animators,
    "unique_serialized_runtime_animators_without_enum_hierarchy_match": unique_unconfirmed_assignments,
    "unique_serialized_runtime_animators_matching_enum_plant_type": unique_confirmed_assignments,
    "plant_type_enum_def_index": plant_enum.get("type_def_index"),
    "base_plant_type_def_index": base.get("type_def_index") if base else None,
    "controllers": rows,
    "limitations": [
        "PlantType enum matching links a controller name to a gameplay enum label; it does not prove assignment by itself.",
        "Serialized Animator assignments are corroborated against reconstructed plant hierarchies and SpriteRenderer references; they describe serialized asset evidence, not live gameplay execution.",
        "The IL2CPP catalog exposes a shared Plant base class and selected runtime types, not a distinct concrete class for every PlantType enum member.",
        "IL2CPP declarations and signatures do not include method bodies or runtime call traces.",
        "Base Plant method signatures provide architectural clues only; they do not prove which methods set Animator parameters.",
        "Controller profiles are joined by exact serialized references. AnimatorOverrideController wrappers are resolved through their underlying m_Controller PPtr before matching the base AnimatorController graph.",
        "Runtime calls such as Animator.SetTrigger/SetBool require method-body or call-site evidence not present in these reports."
    ]
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "controller_count": report["controller_count"],
    "controllers_matching_plant_type_enum": report["controllers_matching_plant_type_enum"],
    "controllers_with_matching_runtime_type": report["controllers_with_matching_runtime_type"],
    "controllers_with_serialized_runtime_animator_assignment": report["controllers_with_serialized_runtime_animator_assignment"],
    "controllers_with_plant_type_confirmed_serialized_animator": report["controllers_with_plant_type_confirmed_serialized_animator"],
    "unique_serialized_runtime_animator_assignment_count": report["unique_serialized_runtime_animator_assignment_count"],
    "unique_serialized_runtime_animators_matching_enum_plant_type_count": report["unique_serialized_runtime_animators_matching_enum_plant_type_count"],
    "runtime_animators_without_controller_name_link_count": report["runtime_animators_without_controller_name_link_count"],
    "variant_or_alias_controller_animator_count": report["variant_or_alias_controller_animator_count"],
    "plant_type_evidence_without_controller_name_link_count": report["plant_type_evidence_without_controller_name_link_count"],    "unclassified_animator_count": report["unclassified_animator_count"],
    "unique_serialized_runtime_animators_without_enum_hierarchy_match_count": report["unique_serialized_runtime_animators_without_enum_hierarchy_match_count"],
    "plant_type_enum_member_count": len(enum_values),
    "base_plant_relevant_field_count": len(base_fields),
    "base_plant_method_signature_count": len(base_methods)
}, ensure_ascii=False, indent=2))