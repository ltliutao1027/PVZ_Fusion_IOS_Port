#!/usr/bin/env python3
"""Join serialized Unity fusion recipes, visual assets, animation graphs and IL2CPP signatures."""
import json
from pathlib import Path

FILES = {
    "recipes": "unity-fusion-recipes-report.json",
    "assets": "unity-fusion-asset-dependency-report.json",
    "animations": "unity-fusion-animation-dependency-report.json",
    "entrypoints": "il2cpp-fusion-gameplay-entrypoints-report.json",
    "combat": "il2cpp-fusion-combat-dependency-report.json",
    "reference_map": "il2cpp-combat-core-reference-map-report.json",
    "plant_assets": "unity-plant-asset-correlation-report.json",
    "plant_runtime": "unity-plant-animation-runtime-logic-report.json",
}
OUT = Path("unity-il2cpp-fusion-evidence-bridge-report.json")

def load(name):
    path = Path(FILES[name])
    if not path.is_file():
        raise SystemExit(f"Required evidence report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))

def index_by_recipe(data):
    rows = data.get("recipes", [])
    return {row.get("recipe_index"): row for row in rows if isinstance(row, dict)}

def plant_names(row, plant_enum):
    found = []
    for slot in ("incoming", "existing", "result"):
        value = row.get(slot)
        if isinstance(value, dict):
            pid = value.get("plant_id", value.get("id"))
            raw_name = value.get("plant_name") or value.get("name")
        else:
            pid = value
            raw_name = None
        enum_name = plant_enum.get(str(pid)) if pid is not None else None
        found.append({
            "slot": slot,
            "plant_id": pid,
            "plant_name": raw_name or enum_name,
            "enum_plant_name": enum_name,
            "name_source": "serialized_slot" if raw_name else ("plant_type_enum" if enum_name else "unresolved"),
        })
    return found

recipes = load("recipes")
plant_enum = {str(k): v for k, v in (recipes.get("plant_type_enum", {}) or {}).items()}
assets = load("assets")
animations = load("animations")
entrypoints = load("entrypoints")
combat = load("combat")
reference_map = load("reference_map")
plant_assets = load("plant_assets")
plant_runtime = load("plant_runtime")

recipe_rows = []
for instance in recipes.get("instances", []):
    recipe_rows.extend(instance.get("recipes", []) or [])
if not recipe_rows:
    for summary_row in recipes.get("recipe_summary", []):
        recipe_rows.extend(summary_row.get("normalized_recipes", []) or [])
if not recipe_rows:
    raise SystemExit("No normalized fusion recipes found in serialized recipe report")
asset_rows = index_by_recipe(assets)
animation_rows = index_by_recipe(animations)
joined = []
for recipe in recipe_rows:
    idx = recipe.get("index", recipe.get("recipe_index"))
    a = asset_rows.get(idx, {})
    anim = animation_rows.get(idx, {})
    slot_identities = {row["slot"]: row for row in plant_names(recipe, plant_enum)}
    asset_slots = {}
    for slot in ("incoming", "existing", "result"):
        obj = a.get(slot) or {}
        identity = slot_identities[slot]
        exact_candidates = obj.get("exact_preview_candidates", []) or []
        asset_slots[slot] = {
            "plant_id": identity["plant_id"],
            "plant_name": identity["plant_name"],
            "asset_match_status": obj.get("asset_match_status"),
            "exact_preview_count": len(exact_candidates),
            "exact_preview_name_match": bool(identity["plant_name"] and any(c.get("name") == identity["plant_name"] for c in exact_candidates)),
            "exact_preview_candidates": exact_candidates,
            "preferred_asset_candidates": obj.get("preferred_asset_candidates", []) or [],
        }
    animation_slots = {}
    for slot in ("incoming", "existing", "result"):
        obj = anim.get(slot) or {}
        controllers = obj.get("exact_controllers", []) or []
        identity = slot_identities[slot]
        controller_names = [c.get("name") for c in controllers]
        animation_slots[slot] = {
            "plant_id": identity["plant_id"],
            "plant_name": identity["plant_name"],
            "animation_match_status": obj.get("animation_match_status"),
            "exact_controller_count": obj.get("exact_controller_count", len(controllers)),
            "controller_names": controller_names,
            "exact_controller_name_match": bool(identity["plant_name"] and identity["plant_name"] in controller_names),
            "controllers": [{
                "name": c.get("name"),
                "parameters": c.get("parameters", []),
                "states": [{
                    "name": s.get("name"),
                    "is_default": s.get("is_default"),
                    "is_looping": s.get("is_looping"),
                    "motions": s.get("motions", []),
                    "transitions": s.get("transitions", []),
                } for s in c.get("states", [])]
            } for c in controllers],
        }
    joined.append({
        "recipe_index": idx,
        "incoming": recipe.get("incoming"),
        "existing": recipe.get("existing"),
        "result": recipe.get("result"),
        "unordered": recipe.get("unordered"),
        "plant_slots": list(slot_identities.values()),
        "asset_evidence": asset_slots,
        "animation_evidence": animation_slots,
        "evidence_level": "serialized recipe plus serialized asset/controller candidates",
    })

animators = plant_runtime.get("unique_serialized_runtime_animators", []) or []
controllers = plant_runtime.get("controllers", []) or []
slot_rows = [slot for row in joined for slot in row["plant_slots"]]
asset_slot_rows = [slot for row in joined for slot in row["asset_evidence"].values()]
animation_slot_rows = [slot for row in joined for slot in row["animation_evidence"].values()]
summary = {
    "recipe_count": len(joined),
    "recipe_slot_count": len(slot_rows),
    "recipe_slots_with_resolved_plant_name": sum(bool(slot.get("plant_name")) for slot in slot_rows),
    "recipe_slots_with_exact_preview_name_match": sum(bool(slot.get("exact_preview_name_match")) for slot in asset_slot_rows),
    "recipe_slots_with_exact_controller_name_match": sum(bool(slot.get("exact_controller_name_match")) for slot in animation_slot_rows),
    "unique_recipe_count": len({(r["incoming"], r["existing"], r["result"]) for r in joined}),
    "recipes_with_any_exact_asset_preview": sum(any(v["exact_preview_count"] for v in r["asset_evidence"].values()) for r in joined),
    "recipes_with_any_exact_animation_controller": sum(any(v["exact_controller_count"] for v in r["animation_evidence"].values()) for r in joined),
    "serialized_runtime_animator_count": len(animators),
    "serialized_controller_count": len(controllers),
    "il2cpp_candidate_method_count": len(entrypoints.get("candidate_methods", []) or []),
    "il2cpp_explicit_fusion_method_count": entrypoints.get("explicit_fusion_method_count"),
}
report = {
    "title": "Unity and IL2CPP fusion evidence bridge",
    "sources": FILES,
    "summary": summary,
    "recipe_enum": recipes.get("plant_type_enum"),
    "recipes": joined,
    "il2cpp_fusion_entrypoint_evidence": entrypoints,
    "il2cpp_fusion_method_groups": {
        "explicit_fusion": entrypoints.get("category_summary", {}).get("explicit_fusion", []),
        "plant_type_resolution": entrypoints.get("category_summary", {}).get("plant_type_resolution", []),
        "card_to_plant_flow": entrypoints.get("category_summary", {}).get("card_to_plant_flow", []),
    },
    "il2cpp_fusion_related_static_reference_edges": [
        edge for edge in reference_map.get("static_reference_edges", [])
        if edge.get("source_type") in {"InGameUI", "Card", "Plant", "PlantFusionRecipes", "PlantFusionRecipes.Recipe"}
        or edge.get("target_type") in {"InGameUI", "Card", "Plant", "PlantType", "PlantFusionRecipes", "PlantFusionRecipes.Recipe"}
    ],
    "il2cpp_combat_dependency_evidence": combat,
    "plant_asset_correlation_summary": {
        "plant_count": plant_assets.get("plant_count"),
        "asset_index_count": plant_assets.get("asset_index_count"),
    },
    "plant_animation_runtime_summary": {
        "unique_serialized_runtime_animators": len(animators),
        "unique_serialized_runtime_animators_matching_enum_plant_type": plant_runtime.get("unique_serialized_runtime_animators_matching_enum_plant_type"),
        "unique_serialized_runtime_animators_without_enum_hierarchy_match": plant_runtime.get("unique_serialized_runtime_animators_without_enum_hierarchy_match"),
    },
    "limitations": [
        "Fusion recipes are recovered from serialized Unity data; this does not by itself prove the runtime UI or fusion execution path.",
        "Asset candidates are name/correlation evidence and do not prove that a candidate is instantiated for a particular recipe.",
        "Animator/controller/state/clip/sprite links are serialized dependencies, not proof of runtime controller assignment or transition execution.",
        "IL2CPP method names and static references are candidate evidence; they do not establish runtime call order or dynamic dispatch.",
        "The bridge joins evidence by recipe index and plant identity where available; unmatched fields remain unknown rather than inferred.",
    ],
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"output": str(OUT), "summary": summary}, ensure_ascii=False, indent=2))
