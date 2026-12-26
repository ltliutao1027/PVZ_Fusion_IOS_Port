#!/usr/bin/env python3
"""Join fusion recipe plants to serialized Animator state graphs and sprite bindings."""
import json
from pathlib import Path

fusion = json.loads(Path("unity-fusion-asset-dependency-report.json").read_text(encoding="utf-8"))
state_report = json.loads(Path("unity-plant-animation-state-sprite-report.json").read_text(encoding="utf-8"))
runtime_report = json.loads(Path("unity-plant-animation-runtime-logic-report.json").read_text(encoding="utf-8"))

controllers = state_report.get("controllers", [])
controller_by_name = {}
for controller in controllers:
    controller_by_name.setdefault(controller.get("name", ""), []).append(controller)

runtime_animators = runtime_report.get("unique_serialized_runtime_animators", [])
runtime_by_plant = {}
for animator in runtime_animators:
    for plant_name in animator.get("matched_plant_types", []):
        runtime_by_plant.setdefault(plant_name, []).append(animator)

def summarize_controller(controller):
    states_out = []
    for machine in controller.get("state_machines", []):
        for state in machine.get("states", []):
            motions = []
            for motion in state.get("motions", []):
                motions.append({
                    "clip_name": motion.get("clip_name"),
                    "resolved": motion.get("resolved"),
                    "sprite_binding_count": motion.get("sprite_binding_count", 0),
                    "sprite_path_match_count": motion.get("sprite_path_match_count", 0),
                    "sprite_bindings": [
                        {
                            "path": b.get("path"),
                            "sprite": b.get("sprite"),
                            "atlas_entries": [
                                {
                                    "atlas": a.get("atlas"),
                                    "atlas_file": a.get("atlas_file"),
                                    "crop_status": a.get("crop_status"),
                                    "crop_file": a.get("crop_file"),
                                    "link_confidence": a.get("link_confidence"),
                                } for a in b.get("atlas_entries", [])
                            ],
                        } for b in motion.get("sprite_bindings", [])
                    ],
                })
            states_out.append({
                "name": state.get("name"),
                "is_looping": state.get("is_looping"),
                "is_default": state.get("is_default"),
                "transitions": state.get("transitions", []),
                "motions": motions,
            })
    return {
        "name": controller.get("name"),
        "key": controller.get("key"),
        "parameters": controller.get("parameters", []),
        "states": states_out,
        "state_count": len(states_out),
        "transition_count": sum(len(s.get("transitions", [])) for s in states_out),
        "motion_count": sum(len(s.get("motions", [])) for s in states_out),
        "sprite_binding_count": sum(m.get("sprite_binding_count", 0) for s in states_out for m in s.get("motions", [])),
        "sprite_path_match_count": sum(m.get("sprite_path_match_count", 0) for s in states_out for m in s.get("motions", [])),
    }

def resolve_plant(plant):
    name = plant.get("name")
    exact = controller_by_name.get(name, [])
    related_runtime = runtime_by_plant.get(name, [])
    exact_summaries = [summarize_controller(c) for c in exact]
    runtime_summaries = [{
        "game_object_name": a.get("game_object_name"),
        "controller_name": a.get("controller_name"),
        "classification": a.get("classification"),
        "controller_resolution": a.get("controller_resolution"),
        "sprite_renderer_count": a.get("sprite_renderer_count"),
        "resolved_sprite_link_count": a.get("resolved_sprite_link_count"),
        "base_controller_graph_names": a.get("base_controller_graph_names", []),
    } for a in related_runtime[:20]]
    if exact_summaries:
        status = "exact_named_animator_controller"
    elif runtime_summaries:
        status = "runtime_animator_hierarchy_evidence_only"
    else:
        status = "no_animator_link_found"
    return {
        "plant_id": plant.get("id"),
        "plant_name": name,
        "animation_match_status": status,
        "exact_controller_count": len(exact_summaries),
        "exact_controllers": exact_summaries,
        "runtime_animator_evidence_count": len(related_runtime),
        "runtime_animator_evidence": runtime_summaries,
    }

recipe_rows = []
for recipe in fusion.get("recipes", []):
    recipe_rows.append({
        "recipe_index": recipe.get("recipe_index"),
        "incoming": resolve_plant(recipe.get("incoming", {})),
        "existing": resolve_plant(recipe.get("existing", {})),
        "result": resolve_plant(recipe.get("result", {})),
        "unordered": recipe.get("unordered"),
    })

all_plants = {}
for recipe in recipe_rows:
    for role in ("incoming", "existing", "result"):
        plant = recipe[role]
        all_plants.setdefault(str(plant.get("plant_id")), plant)

coverage = {}
for plant in all_plants.values():
    status = plant.get("animation_match_status", "unknown")
    coverage[status] = coverage.get(status, 0) + 1

report = {
    "source": {
        "fusion_dependency_report": "unity-fusion-asset-dependency-report.json",
        "animation_state_sprite_report": "unity-plant-animation-state-sprite-report.json",
        "animation_runtime_logic_report": "unity-plant-animation-runtime-logic-report.json",
    },
    "recipe_count": len(recipe_rows),
    "unique_plants_in_recipes": len(all_plants),
    "unique_plant_animation_coverage": coverage,
    "recipes": recipe_rows,
    "limitations": [
        "Exact controller-name matches establish serialized animation resources, not proof that a particular controller is selected at runtime for every fusion instance.",
        "Runtime animator hierarchy evidence is reported separately and is not promoted to an exact controller match.",
        "Animation state graphs and Sprite bindings are serialized static data; runtime parameter values and transitions are not simulated.",
    ],
}
Path("unity-fusion-animation-dependency-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(json.dumps({
    "recipe_count": report["recipe_count"],
    "unique_plants_in_recipes": report["unique_plants_in_recipes"],
    "unique_plant_animation_coverage": coverage,
    "report": "unity-fusion-animation-dependency-report.json",
}, ensure_ascii=False, indent=2))
