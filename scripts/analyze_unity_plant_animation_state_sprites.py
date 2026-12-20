#!/usr/bin/env python3
"""Build plant animation state -> clip -> SpriteRenderer binding summaries."""
from pathlib import Path
from collections import defaultdict
import json

STATE_REPORT = Path("unity-plant-animation-state-graph-report.json")
SPRITE_REPORT = Path("unity-animation-sprite-binding-report.json")
OUT = Path("unity-plant-animation-state-sprite-report.json")

def load(path):
    if not path.is_file():
        raise SystemExit(f"Required report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))

states = load(STATE_REPORT)
sprites = load(SPRITE_REPORT)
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
                motions.append({
                    "clip_key": list(clip_key),
                    "clip_name": ref.get("clip_name"),
                    "resolved": ref.get("resolved"),
                    "sprite_binding_count": len(bindings),
                    "sprite_path_match_count": len(paths),
                    "sprite_bindings": [{
                        "path": row.get("candidate_relative_paths", []),
                        "sprite": row.get("initial_sprite_name"),
                        "generic_binding_index": row.get("generic_binding_index")
                    } for row in bindings]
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

report = {
    "controller_count": len(controllers),
    "state_machine_count": sum(len(c["state_machines"]) for c in controllers),
    "state_count": sum(len(m["states"]) for c in controllers for m in c["state_machines"]),
    "motion_clip_count": sum(len(s["motions"]) for c in controllers for m in c["state_machines"] for s in m["states"]),
    "motions_with_sprite_bindings": sum(
        1 for c in controllers for m in c["state_machines"] for s in m["states"]
        for motion in s["motions"] if motion["sprite_binding_count"]
    ),
    "controllers": controllers,
    "limitations": [
        "State-to-motion references come from serialized AnimatorController data.",
        "Sprite bindings are included only where exact controller, clip and reconstructed hierarchy correlations exist.",
        "Serialized transition conditions do not establish when gameplay code sets the corresponding parameters at runtime."
    ]
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: report[k] for k in (
    "controller_count", "state_machine_count", "state_count",
    "motion_clip_count", "motions_with_sprite_bindings"
)}, ensure_ascii=False, indent=2))
