#!/usr/bin/env python3
"""Audit serialized Unity animation binding evidence without assigning runtime curves.

A row can become a reviewable candidate only when it has one hierarchy path,
one component type, a valid mapping index, and an exact Sprite identity pair.
Even then, Unity Editor/runtime confirmation is still required.
"""
from collections import Counter
from pathlib import Path
import json

INPUT = Path("unity-animation-resource-index.json")
OUT = Path("unity-animation-binding-candidate-audit.json")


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
            sprite_key = evidence.get("initial_sprite_object_key")
            mapping_index = evidence.get("mapping_index")
            valid_mapping = isinstance(mapping_index, int) and not isinstance(mapping_index, bool) and mapping_index >= 0
            valid_identity = exact_sprite_key(sprite_key)

            reasons = []
            if len(paths) != 1:
                reasons.append("hierarchy_path_not_unique")
            if len(component_types) != 1:
                reasons.append("component_type_not_unique")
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
                "mapping_index": mapping_index,
                "initial_sprite_object_key": sprite_key,
                "initial_sprite_name": evidence.get("initial_sprite_name"),
                "initial_resolution": evidence.get("initial_resolution"),
                "candidate_status": status,
                "review_reasons": reasons,
                "runtime_assignment_status": "not_assigned"
            })

    return {
        "schema_version": 1,
        "policy": "Exact Sprite identity and unique serialized path/type evidence are required for a review candidate; CRC32/path-hash matches are not proof.",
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
