#!/usr/bin/env python3
"""Build plant animation state -> clip -> SpriteRenderer binding summaries."""
from pathlib import Path
from collections import defaultdict
import json

STATE_REPORT = Path("unity-plant-animation-state-graph-report.json")
SPRITE_REPORT = Path("unity-animation-sprite-binding-report.json")
ATLAS_REPORT = Path("unity-plant-sprite-atlas-correlation-report.json")
CROP_REPORT = Path("unity-sprite-crop-report.json")
OUT = Path("unity-plant-animation-state-sprite-report.json")

def load(path):
    if not path.is_file():
        raise SystemExit(f"Required report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))

states = load(STATE_REPORT)
sprites = load(SPRITE_REPORT)
atlas_report = load(ATLAS_REPORT)
crop_report = load(CROP_REPORT)
atlas_by_sprite = defaultdict(list)
for plant in atlas_report.get("plants", []):
    for entry in plant.get("atlas_linked_sprites", []):
        packed = entry.get("packed_sprite_ref") or {}
        key = (str(packed.get("m_Collection") or "").replace("\\", "/").lower(), str(packed.get("m_PathID")))
        if key[1] not in ("None", "0"):
            atlas_by_sprite[key].append(entry)
crops_by_atlas_index = {
    (str(row.get("atlas_file") or "").replace("\\", "/").lower(), str(row.get("sprite_index"))): row
    for row in crop_report.get("sprite_records", [])
}
sprite_rows = defaultdict(list)
for row in sprites.get("rows", []):
    key = (row.get("controller_name"), tuple(row.get("clip_key", [])))
    sprite_rows[key].append(row)

controllers = []
for controller in states.get("controllers", []):
    cname = controller.get("name")
    parameters = controller.get("parameters", [])
    parameter_names = {p.get("m_ID"): p.get("name") for p in parameters}
    def summarize_transition(tr):
        conditions = []
        for condition in tr.get("conditions", []):
            event_id = condition.get("m_EventID")
            conditions.append({
                "parameter": parameter_names.get(event_id) or condition.get("m_EventID_name"),
                "mode": condition.get("m_ConditionMode"),
                "threshold": condition.get("m_EventThreshold")
            })
        return {
            "name": tr.get("m_ID_name") or tr.get("m_FullPathID_name"),
            "destination_state": tr.get("destination_state_name"),
            "has_exit_time": tr.get("m_HasExitTime"),
            "exit_time": tr.get("m_ExitTime"),
            "duration": tr.get("m_TransitionDuration"),
            "conditions": conditions
        }
    machines = []
    for machine in controller.get("state_machines", []):
        state_rows = []
        for state in machine.get("states", []):
            motions = []
            for ref in state.get("resolved_motion_clip_references", []):
                clip_key = tuple(ref.get("clip_key", []))
                bindings = sprite_rows.get((cname, clip_key), [])
                paths = [row for row in bindings if row.get("candidate_relative_paths")]
                enriched_bindings = []
                for row in bindings:
                    object_key = row.get("initial_sprite_object_key") or []
                    sprite_key = (
                        str(object_key[0]).replace("\\", "/").lower(), str(object_key[1])
                    ) if len(object_key) == 2 else None
                    atlas_entries = atlas_by_sprite.get(sprite_key, []) if sprite_key else []
                    atlas_evidence = []
                    for entry in atlas_entries:
                        crop_key = (
                            str(entry.get("atlas_file") or "").replace("\\", "/").lower(),
                            str(entry.get("atlas_index"))
                        )
                        crop = crops_by_atlas_index.get(crop_key)
                        atlas_evidence.append({
                            "atlas": entry.get("atlas_name"),
                            "atlas_file": entry.get("atlas_file"),
                            "atlas_index": entry.get("atlas_index"),
                            "link_confidence": entry.get("confidence"),
                            "link_basis": entry.get("link_basis"),
                            "texture_ref": entry.get("texture_ref"),
                            "texture_rect": entry.get("texture_rect"),
                            "crop_status": crop.get("status") if crop else "crop_record_missing",
                            "crop_file": crop.get("output_file") if crop else None
                        })
                    enriched_bindings.append({
                        "path": row.get("candidate_relative_paths", []),
                        "sprite": row.get("initial_sprite_name"),
                        "sprite_object_key": object_key,
                        "generic_binding_index": row.get("generic_binding_index"),
                        "atlas_entry_count": len(atlas_evidence),
                        "atlas_entries": atlas_evidence
                    })
                motions.append({
                    "clip_key": list(clip_key),
                    "clip_name": ref.get("clip_name"),
                    "resolved": ref.get("resolved"),
                    "sprite_binding_count": len(bindings),
                    "sprite_path_match_count": len(paths),
                    "sprite_bindings": enriched_bindings
                })
            transitions = [summarize_transition(tr) for tr in state.get("transitions", [])]
            state_rows.append({
                "name": state.get("m_FullPathID_name") or state.get("m_NameID_name"),
                "is_looping": state.get("m_Loop"),
                "speed": state.get("m_Speed"),
                "is_default": state.get("index") == machine.get("default_state_index"),
                "transitions": transitions,
                "motions": motions
            })
        machines.append({
            "index": machine.get("index"),
            "default_state": machine.get("default_state_name"),
            "states": state_rows,
            "any_state_transitions": [summarize_transition(tr) for tr in machine.get("any_state_transitions", [])]
        })
    if machines:
        controllers.append({
            "name": cname,
            "key": controller.get("key"),
            "layers": controller.get("layers", []),
            "parameters": controller.get("parameters", []),
            "state_machines": machines
        })

all_bindings = [
    binding
    for controller in controllers
    for machine in controller["state_machines"]
    for state in machine["states"]
    for motion in state["motions"]
    for binding in motion["sprite_bindings"]
]
report = {
    "controller_count": len(controllers),
    "state_machine_count": sum(len(c["state_machines"]) for c in controllers),
    "state_count": sum(len(m["states"]) for c in controllers for m in c["state_machines"]),
    "motion_clip_count": sum(len(s["motions"]) for c in controllers for m in c["state_machines"] for s in m["states"]),
    "motions_with_sprite_bindings": sum(
        1 for c in controllers for m in c["state_machines"] for s in m["states"]
        for motion in s["motions"] if motion["sprite_binding_count"]
    ),
    "sprite_binding_count": len(all_bindings),
    "sprite_bindings_with_exact_atlas_entry": sum(
        1 for binding in all_bindings
        if any(entry.get("link_confidence") == "high" for entry in binding["atlas_entries"])
    ),
    "sprite_bindings_with_crop": sum(
        1 for binding in all_bindings
        if any(entry.get("crop_status") in ("cropped", "cropped_tight_mesh") for entry in binding["atlas_entries"])
    ),
    "sprite_bindings_without_atlas_entry": sum(
        1 for binding in all_bindings if not binding["atlas_entries"]
    ),
    "controllers": controllers,
    "limitations": [
        "State-to-motion references come from serialized AnimatorController data.",
        "Sprite bindings are included only where exact controller, clip and reconstructed hierarchy correlations exist.",
        "Atlas links retain exact packed Sprite PPtr evidence and extracted crop paths; lower-confidence name/atlas references remain explicitly labeled.",
        "Serialized transition conditions do not establish when gameplay code sets the corresponding parameters at runtime."
    ]
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: report[k] for k in (
    "controller_count", "state_machine_count", "state_count",
    "motion_clip_count", "motions_with_sprite_bindings", "sprite_binding_count",
    "sprite_bindings_with_exact_atlas_entry", "sprite_bindings_with_crop",
    "sprite_bindings_without_atlas_entry"
)}, ensure_ascii=False, indent=2))
