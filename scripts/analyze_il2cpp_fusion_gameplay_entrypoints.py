#!/usr/bin/env python3
"""Rank IL2CPP method-signature evidence relevant to plant fusion behavior.

This analyzes dumped signatures and type references only; it does not infer
method bodies or runtime execution order.
"""
import json
import re
from pathlib import Path

ROOT = Path(".")
SYSTEM_MAP = ROOT / "il2cpp-gameplay-system-map-report.json"
RECIPES = ROOT / "unity-fusion-recipes-report.json"
ANIMATION = ROOT / "unity-fusion-animation-dependency-report.json"
OUTPUT = ROOT / "il2cpp-fusion-gameplay-entrypoints-report.json"

def load(path):
    if not path.exists():
        raise SystemExit(f"Required report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))

system_map = load(SYSTEM_MAP)
recipes = load(RECIPES)
animation = load(ANIMATION)

# Evidence terms, deliberately weighted toward explicit fusion/UI behavior and
# plant lifecycle methods rather than generic gameplay names.
patterns = [
    (r"fusion", 10, "explicit_fusion"),
    (r"previewtype|pottype|pumpkintype", 9, "plant_type_resolution"),
    (r"tryusecard|usecard|plantcard|showcardfusions", 9, "card_to_plant_flow"),
    (r"plantfactory|plantmanager|plantentity|plantdevelopdata", 7, "plant_creation_or_management"),
    (r"planttype", 5, "plant_type_reference"),
    (r"plant", 2, "plant_related"),
]
rows = []
for system in system_map.get("systems", []):
    type_name = system.get("name", "")
    for member in system.get("members", []):
        signature = member.get("signature", "")
        if not signature:
            continue
        lower = (type_name + " " + signature).lower()
        matched = []
        score = 0
        for pattern, weight, label in patterns:
            if re.search(pattern, lower):
                score += weight
                matched.append(label)
        # Preserve only methods with a direct fusion/plant/card/type signal.
        if score < 5:
            continue
        rows.append({
            "type_name": type_name,
            "line": member.get("line"),
            "signature": signature,
            "type_references": member.get("type_references", []),
            "relevance_score": score,
            "evidence_labels": matched,
        })

# Deduplicate by owner/signature/line and rank highest-evidence first.
unique = {}
for row in rows:
    key = (row["type_name"], row["line"], row["signature"])
    unique[key] = row
ranked = sorted(unique.values(), key=lambda x: (-x["relevance_score"], x["type_name"], x["line"] or 0))

recipe_instances = recipes.get("instances", [])
recipe_count = sum(len(x.get("recipes", [])) for x in recipe_instances)
enum_names = set(recipes.get("plant_type_enum", {}).values())
animation_names = set()
for recipe in animation.get("recipes", []):
    for side in ("incoming", "existing", "result"):
        plant = recipe.get(side, {})
        if plant.get("animation_match_status") == "exact_named_animator_controller":
            animation_names.add(plant.get("plant_name"))

explicit_fusion = [r for r in ranked if "explicit_fusion" in r["evidence_labels"]]
plant_resolution = [r for r in ranked if "plant_type_resolution" in r["evidence_labels"]]
card_flow = [r for r in ranked if "card_to_plant_flow" in r["evidence_labels"]]

report = {
    "source": str(SYSTEM_MAP),
    "recipe_source": str(RECIPES),
    "animation_source": str(ANIMATION),
    "recipe_count": recipe_count,
    "plant_type_enum_name_count": len(enum_names),
    "recipe_plant_names_with_exact_animation_controller": len(animation_names),
    "ranked_candidate_method_count": len(ranked),
    "explicit_fusion_method_count": len(explicit_fusion),
    "plant_type_resolution_method_count": len(plant_resolution),
    "card_to_plant_flow_method_count": len(card_flow),
    "candidate_methods": ranked,
    "category_summary": {
        "explicit_fusion": explicit_fusion,
        "plant_type_resolution": plant_resolution,
        "card_to_plant_flow": card_flow,
    },
    "limitations": [
        "IL2CPP dump.cs method signatures and type-reference lists are metadata evidence; method bodies are not reconstructed here.",
        "Relevance scores rank lexical evidence and are not proof of actual runtime call paths.",
        "No runtime event order, fusion decision execution, or animation parameter values are simulated.",
    ],
}
OUTPUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Wrote {OUTPUT}: {recipe_count} recipes, {len(ranked)} ranked method candidates, "
      f"{len(explicit_fusion)} explicit fusion signatures, {len(plant_resolution)} plant-type resolution signatures")
