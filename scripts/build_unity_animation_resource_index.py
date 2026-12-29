#!/usr/bin/env python3
"""Build an exact-identity index joining Unity animation clips to Sprite crops."""
import json
from collections import Counter, defaultdict
from pathlib import Path

DIRECT = Path("unity-animation-direct-sprite-crop-report.json")
ATLAS = Path("unity-sprite-atlas-map-report.json")
ATLAS_CROPS = Path("unity-sprite-crop-report.json")
PPTR = Path("unity-animation-pptr-curve-report.json")
BINDINGS = Path("unity-animation-sprite-binding-report.json")
STATES = Path("unity-plant-animation-state-sprite-report.json")
OUT = Path("unity-animation-resource-index.json")


def load(path):
    if not path.is_file():
        raise SystemExit(f"Required report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def key(value):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return None
    collection, path_id = value
    if not collection or path_id in (None, 0, "0", ""):
        return None
    return (str(collection).replace("\\", "/").casefold(), str(path_id))


def ref_key(value):
    if not isinstance(value, dict):
        return None
    return key((value.get("m_Collection", value.get("assets_file")),
                value.get("m_PathID", value.get("path_id"))))


def atlas_crop_is_usable(crop):
    """Both rectangle and tight-mesh atlas crops produce usable PNG files."""
    return bool(
        isinstance(crop, dict)
        and crop.get("status") in ("cropped", "cropped_tight_mesh")
        and crop.get("output_file")
    )


def classify_animated_sprite_crop_status(sprite_ids, direct_by_sprite, atlas_by_sprite):
    """Count each animated Sprite identity exactly once by its crop outcome."""
    counts = Counter()
    for sprite_id in sprite_ids:
        linked_assets = list(direct_by_sprite.get(sprite_id, []))
        linked_assets.extend(atlas_by_sprite.get(sprite_id, []))
        if not linked_assets:
            counts["no_crop_link"] += 1
            continue
        statuses = set()
        has_crop = False
        for asset in linked_assets:
            if "atlas_file" in asset:
                status = asset.get("crop_status")
                crop_file = asset.get("crop_file")
            else:
                status = asset.get("status")
                crop_file = asset.get("output_file") if status == "cropped_direct_texture" else None
            if crop_file:
                has_crop = True
            else:
                statuses.add(str(status or "crop_status_missing"))
        if has_crop:
            counts["has_crop"] += 1
        else:
            # A Sprite may have several failed crop routes. Keep the distinct
            # reasons together so each Sprite contributes to exactly one bucket.
            counts["crop_unavailable:" + "|".join(sorted(statuses))] += 1
    return dict(sorted(counts.items()))


def build_index():
    direct = load(DIRECT)
    atlas = load(ATLAS)
    crops = load(ATLAS_CROPS)
    pptr = load(PPTR)
    bindings = load(BINDINGS)
    states = load(STATES)

    direct_by_sprite = {}
    for row in direct.get("direct_sprite_records", []):
        sid = ref_key(row.get("sprite_object"))
        if sid:
            direct_by_sprite.setdefault(sid, []).append(row)

    crop_by_atlas_index = {}
    for row in crops.get("sprite_records", []):
        crop_by_atlas_index[(row.get("atlas_file"), row.get("sprite_index"))] = row

    atlas_by_sprite = defaultdict(list)
    for atlas_row in atlas.get("atlas_reports", []):
        for entry in atlas_row.get("sprite_entries", []):
            sid = ref_key(entry.get("packed_sprite_entry"))
            if not sid:
                continue
            crop = crop_by_atlas_index.get((atlas_row.get("file"), entry.get("index")))
            atlas_by_sprite[sid].append({
                "atlas": atlas_row.get("name"),
                "atlas_file": atlas_row.get("file"),
                "atlas_index": entry.get("index"),
                "sprite_name": entry.get("sprite_name"),
                "link_confidence": "exact",
                "link_basis": "packed Sprite PPtr collection + PathID",
                "crop_file": crop.get("output_file") if atlas_crop_is_usable(crop) else None,
                "crop_status": crop.get("status") if crop else "crop_record_missing",
            })

    clip_rows = {}
    sprite_key_counts = Counter()
    unresolved = Counter()
    for clip in pptr.get("clips", []):
        ck = key(clip.get("clip_key"))
        if not ck:
            continue
        c = clip_rows.setdefault(ck, {
            "clip_key": list(ck), "clip_name": clip.get("clip_name"),
            "pptr_curve_count": 0, "keyframes": [], "sprite_objects": {},
        })
        for curve in clip.get("streamed_pptr_curves", []):
            c["pptr_curve_count"] += 1
            for frame in curve.get("keyframes", []):
                sk = key(frame.get("sprite_key"))
                if sk:
                    sprite_key_counts[sk] += 1
                    assets = []
                    assets.extend({"kind": "direct", "crop_file": x.get("output_file"),
                                   "crop_status": x.get("status")} for x in direct_by_sprite.get(sk, []))
                    assets.extend({"kind": "atlas", **x} for x in atlas_by_sprite.get(sk, []))
                    c["sprite_objects"][str(sk)] = {
                        "sprite_key": list(sk), "sprite_name": frame.get("sprite_name"),
                        "assets": assets,
                    }
                else:
                    unresolved[frame.get("resolution", "missing_sprite_key")] += 1
                c["keyframes"].append({
                    "time": frame.get("time"), "mapping_index": frame.get("mapping_index"),
                    "sprite_key": list(sk) if sk else None,
                    "sprite_name": frame.get("sprite_name"),
                    "resolution": frame.get("resolution"),
                })

    binding_rows = bindings.get("rows", [])
    for row in binding_rows:
        ck = key(row.get("clip_key"))
        if ck in clip_rows:
            initial_sprite_key = key(row.get("initial_sprite_object_key"))
            clip_rows[ck].setdefault("binding_evidence", []).append({
                "controller": row.get("controller_name"),
                "state": row.get("state_name"),
                "animator_path_id": row.get("animator_path_id"),
                "animator_game_object_name": row.get("animator_game_object_name"),
                "hierarchy_coverage": row.get("hierarchy_coverage"),
                "generic_binding_index": row.get("generic_binding_index"),
                "path_hash": row.get("path_hash"),
                "candidate_relative_paths": row.get("candidate_relative_paths", []),
                "candidate_component_types": row.get("candidate_component_types", []),
                "mapping_index": row.get("mapping_index"),
                "initial_sprite_name": row.get("initial_sprite_name"),
                "initial_sprite_object_key": list(initial_sprite_key) if initial_sprite_key else None,
                "initial_frame_indices": row.get("initial_frame_indices", {}),
                "initial_frame_indices_json": json.dumps(row.get("initial_frame_indices", {}), ensure_ascii=False, sort_keys=True),
                "initial_resolution": row.get("initial_resolution"),
            })

    for clip in clip_rows.values():
        clip["keyframes"].sort(key=lambda x: (x["time"] is None, x["time"] or 0))
        clip["sprite_objects"] = list(clip["sprite_objects"].values())

    state_refs = []
    for controller in states.get("controllers", []):
        for machine in controller.get("state_machines", []):
            for state in machine.get("states", []):
                for motion in state.get("motions", []):
                    ck = key(motion.get("clip_key"))
                    if ck in clip_rows:
                        state_refs.append({
                            "controller": controller.get("name"), "state": state.get("name"),
                            "clip_key": list(ck), "clip_name": motion.get("clip_name"),
                        })

    direct_count = sum(len(v) for v in direct_by_sprite.values())
    atlas_count = sum(len(v) for v in atlas_by_sprite.values())
    all_keys = set(direct_by_sprite) | set(atlas_by_sprite)
    matched = sum(1 for k in sprite_key_counts if k in all_keys)
    # Each unique animated Sprite identity contributes to exactly one bucket.
    crop_status_counts = classify_animated_sprite_crop_status(
        sprite_key_counts, direct_by_sprite, atlas_by_sprite
    )
    report = {
        "schema_version": 1,
        "identity_policy": "Exact serialized Sprite object identity (normalized collection + PathID); no name-only joins.",
        "summary": {
            "animation_clip_count": len(clip_rows),
            "streamed_sprite_keyframe_count": sum(len(c["keyframes"]) for c in clip_rows.values()),
            "unique_animated_sprite_object_count": len(sprite_key_counts),
            "animated_sprite_objects_with_crop": matched,
            "animated_sprite_objects_without_crop": len(sprite_key_counts) - matched,
            "animated_sprite_crop_status_counts": crop_status_counts,
            "direct_sprite_crop_records": direct_count,
            "exact_atlas_sprite_crop_records": atlas_count,
            "binding_evidence_rows": len(binding_rows),
            "state_motion_links": len(state_refs),
            "unresolved_keyframe_resolution_counts": dict(unresolved),
        },
        "clips": sorted(clip_rows.values(), key=lambda x: (x["clip_name"] or "", x["clip_key"])),
        "state_motion_links": state_refs,
        "limitations": [
            "Atlas crop links are exact only where the atlas packed Sprite PPtr is available.",
            "Direct crop links use exact Sprite object PPtr identity.",
            "Unmatched sprites remain unresolved; sprite names are descriptive only and never used as join keys.",
            "This is serialized asset evidence, not proof of runtime visual output.",
        ],
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    return report


if __name__ == "__main__":
    build_index()
