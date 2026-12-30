#!/usr/bin/env python3
"""Audit serialized Unity animation binding evidence without assigning runtime curves.

A review candidate needs one hierarchy path, exactly one render-target component
(SpriteRenderer or UnityEngine.UI.Image), a valid mapping index, and an exact
Sprite identity pair. Transform may coexist with the render component; it is
not itself a Sprite rendering target. Unity Editor confirmation is still needed.
"""
from collections import Counter
from pathlib import Path
import json

INPUT = Path("unity-animation-resource-index.json")
OUT = Path("unity-animation-binding-candidate-audit.json")
RENDER_TARGET_TYPES = {"SpriteRenderer", "UnityEngine.UI.Image", "Image"}


def string_values(value):
    if not isinstance(value, list):
        return []
    return sorted({x.strip() for x in value if isinstance(x, str) and x.strip()})


def exact_sprite_key(value):
    if not isinstance(value, list) or len(value) != 2:
        return False
    collection, path_id = value
    if not isinstance(collection, str) or not collection.strip():
        return False
    try:
        return int(path_id) != 0
    except (TypeError, ValueError):
        return False


def audit_binding_evidence(document):
    if not isinstance(document, dict) or not isinstance(document.get("clips"), list):
        raise ValueError("animation resource index must contain a clips array")

    rows = []
    status_counts = Counter()
    for clip in document["clips"]:
        if not isinstance(clip, dict):
            continue
        clip_key = clip.get("clip_key")
        for evidence in clip.get("binding_evidence", []) or []:
            if not isinstance(evidence, dict):
                continue
            paths = string_values(evidence.get("candidate_relative_paths"))
            component_types = string_values(evidence.get("candidate_component_types"))
            render_targets = [t for t in component_types if t in RENDER_TARGET_TYPES]
            sprite_key = evidence.get("initial_sprite_object_key")
            mapping_index = evidence.get("mapping_index")
            valid_mapping = isinstance(mapping_index, int) and not isinstance(mapping_index, bool) and mapping_index >= 0
            valid_identity = exact_sprite_key(sprite_key)

            reasons = []
            if len(paths) != 1:
                reasons.append("hierarchy_path_not_unique")
            if len(render_targets) != 1:
                reasons.append("render_target_component_not_unique_or_missing")
            if not valid_mapping:
                reasons.append("mapping_index_invalid")
            if not valid_identity:
                reasons.append("initial_sprite_identity_not_exact")

            status = "candidate_requires_unity_confirmation" if not reasons else "insufficient_or_ambiguous_evidence"
            status_counts[status] += 1
            rows.append({
                "clip_key": clip_key,
                "clip_name": clip.get("clip_name"),
                "controller": evidence.get("controller"),
                "state": evidence.get("state"),
                "animator_path_id": evidence.get("animator_path_id"),
                "generic_binding_index": evidence.get("generic_binding_index"),
                "path_hash": evidence.get("path_hash"),
                "candidate_relative_paths": paths,
                "candidate_component_types": component_types,
                "candidate_render_target_types": render_targets,
                "mapping_index": mapping_index,
                "initial_sprite_object_key": sprite_key,
                "initial_sprite_name": evidence.get("initial_sprite_name"),
                "initial_resolution": evidence.get("initial_resolution"),
                "candidate_status": status,
                "review_reasons": reasons,
                "runtime_assignment_status": "not_assigned"
            })

    return {
        "schema_version": 2,
        "policy": "Exact Sprite identity, one hierarchy path, and exactly one SpriteRenderer or UI Image render target are required; Transform may coexist but is not a render target; CRC32/path-hash matches are not proof.",
        "summary": {
            "binding_evidence_rows": len(rows),
            "candidate_status_counts": dict(sorted(status_counts.items()))
        },
        "rows": rows,
        "limitations": [
            "This report audits serialized evidence only.",
            "A candidate still requires confirmation against the actual Unity hierarchy and component instance.",
            "No Animator, SpriteRenderer, Image, or AnimationClip runtime assignment is performed."
        ]
    }


def main():
    if not INPUT.is_file():
        raise SystemExit(f"Missing animation resource index: {INPUT}")
    try:
        report = audit_binding_evidence(json.loads(INPUT.read_text(encoding="utf-8")))
    except (json.JSONDecodeError, ValueError) as exc:
        raise SystemExit(str(exc))
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
