#!/usr/bin/env python3
"""Join serialized PPtr Sprite assignments to Animator-relative hierarchy paths."""
from pathlib import Path
import json

PPTR = Path("unity-animation-pptr-curve-report.json")
HIERARCHY = Path("unity-animation-relative-path-report.json")
OUT = Path("unity-animation-sprite-binding-report.json")

def load(path):
    if not path.is_file():
        raise SystemExit(f"Required report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))

pptr = load(PPTR)
hierarchy = load(HIERARCHY)
hierarchy_by_clip = {
    tuple(row.get("clip_key", [])): row
    for row in hierarchy.get("plant_state_clip_binding_candidates", [])
}
rows = []
for clip in pptr.get("clips", []):
    clip_key = tuple(clip.get("clip_key", []))
    hrow = hierarchy_by_clip.get(clip_key)
    if not hrow:
        continue
    initial_by_binding = {
        item.get("generic_binding_index"): item
        for item in clip.get("streamed_pptr_diagnostics", {}).get("pptr_slot_initial_values", [])
    }
    bindings = clip.get("pptr_generic_bindings", [])
    for state_ref in clip.get("state_references", []):
        controller = state_ref.get("controller_name")
        candidates = [
            candidate for candidate in hrow.get("top_candidates", [])
            if candidate.get("controller_name") == controller
            and candidate.get("controller_matches_state_reference")
        ]
        for candidate in candidates[:3]:
            matched = {
                item.get("generic_binding_index"): item
                for item in candidate.get("binding_matches", [])
            }
            for binding in bindings:
                index = binding.get("generic_binding_index")
                path_match = matched.get(index, {})
                initial = initial_by_binding.get(index, {})
                rows.append({
                    "clip_key": list(clip_key),
                    "clip_name": clip.get("clip_name"),
                    "controller_name": controller,
                    "state_name": state_ref.get("state_name"),
                    "animator_path_id": candidate.get("animator_path_id"),
                    "animator_game_object_name": candidate.get("animator_game_object_name"),
                    "hierarchy_coverage": candidate.get("coverage_ratio"),
                    "generic_binding_index": index,
                    "path_hash": binding.get("path_hash"),
                    "candidate_relative_paths": path_match.get("candidate_relative_paths", []),
                    "candidate_component_types": path_match.get("candidate_component_types", []),
                    "mapping_index": initial.get("mapping_index"),
                    "initial_sprite_name": initial.get("resolved_sprite_name"),
                    "initial_sprite_object_key": initial.get("resolved_object_key"),
                    "initial_frame_indices": initial.get("frame_indices", {}),
                    "initial_resolution": initial.get("resolution")
                })

report = {
    "source_reports": [str(PPTR), str(HIERARCHY)],
    "clip_count": len({tuple(row["clip_key"]) for row in rows}),
    "binding_row_count": len(rows),
    "rows_with_hierarchy_path": sum(bool(row["candidate_relative_paths"]) for row in rows),
    "rows_with_initial_sprite": sum(bool(row["initial_sprite_name"]) for row in rows),
    "rows": rows,
    "limitations": [
        "This is a serialized-data correlation, not proof that runtime code never changes a SpriteRenderer.",
        "Animator-relative path candidates are based on reconstructed Transform hierarchies and CRC32 path hashes.",
        "Only exact controller-to-state references are included."
    ]
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({key: report[key] for key in (
    "clip_count", "binding_row_count", "rows_with_hierarchy_path", "rows_with_initial_sprite"
)}, ensure_ascii=False, indent=2))
