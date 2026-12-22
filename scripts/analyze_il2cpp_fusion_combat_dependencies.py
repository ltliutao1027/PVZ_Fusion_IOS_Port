#!/usr/bin/env python3
"""Join fusion recipe plants to static IL2CPP combat method signature evidence.

This is a declaration-level dependency map, not a runtime trace or method-body
reconstruction.
"""
import json
import re
from pathlib import Path

ROOT = Path(".")
SYSTEM = ROOT / "il2cpp-gameplay-system-map-report.json"
RECIPES = ROOT / "unity-fusion-recipes-report.json"
CATALOG = ROOT / "il2cpp-plant-runtime-catalog-report.json"
ENTRYPOINTS = ROOT / "il2cpp-fusion-gameplay-entrypoints-report.json"
ANIMATION = ROOT / "unity-fusion-animation-dependency-report.json"
OUT = ROOT / "il2cpp-fusion-combat-dependency-report.json"

def load(path):
    if not path.exists():
        raise SystemExit(f"Required report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))

system = load(SYSTEM)
recipes = load(RECIPES)
catalog = load(CATALOG)
entrypoints = load(ENTRYPOINTS)
animation = load(ANIMATION)

combat_patterns = [
    (r"shoot|fire|attack|throw|launch|projectile", "plant_attack_or_projectile", 8),
    (r"bullet|missile|pea|cob|laser", "projectile_handling", 7),
    (r"hit|damage|take.?damage|hurt|collision|impact", "hit_and_damage", 8),
    (r"target|nearest|overlap|check.?zombie|check.?plant", "targeting_and_collision", 6),
    (r"health|die|death|alive|dead|destroy", "health_and_death", 5),
    (r"anim|sprite|effect|particle", "animation_and_effect", 3),
    (r"spawn|create|instantiate|pool", "spawn_and_creation", 4),
]
owners_of_interest = {"Plant", "Bullet", "Zombie", "Shooter", "IDamageable",
                      "BulletHelper", "PlantEntity", "ZombieEntity", "PlantManager",
                      "ZombieManager", "PlantFactory", "ZombieFactory", "BoardGrid",
                      "GridSystem", "SpatialGrid2D", "GameManager", "PlantFusionRecipes"}

method_candidates = []
for typ in system.get("systems", []):
    owner = typ.get("name", "")
    if owner not in owners_of_interest and not re.search(r"Plant|Bullet|Zombie|Shooter", owner, re.I):
        continue
    for member in typ.get("members", []):
        sig = member.get("signature", "")
        if not sig:
            continue
        matched = []
        score = 0
        for pattern, label, weight in combat_patterns:
            if re.search(pattern, sig, re.I):
                matched.append(label)
                score += weight
        if score:
            method_candidates.append({
                "owner_type": owner, "line": member.get("line"),
                "signature": sig, "type_references": member.get("type_references", []),
                "score": score, "evidence_categories": matched,
            })
method_candidates.sort(key=lambda x: (-x["score"], x["owner_type"], x["line"] or 0))
# Stable deduplication by owner and signature.
dedup = {}
for item in method_candidates:
    dedup[(item["owner_type"], item["line"], item["signature"])] = item
method_candidates = list(dedup.values())

enum_names = {x.get("name") for x in catalog.get("plant_type_enum", {}).get("values", [])}
recipe_rows = []
plant_occurrences = {}
for group in recipes.get("instances", []):
    for recipe in group.get("recipes", []):
        in_name = recipe.get("incoming_plant_name") or recipe.get("incoming_name") or recipe.get("plant_a_name")
        ex_name = recipe.get("existing_plant_name") or recipe.get("existing_name") or recipe.get("plant_b_name")
        out_name = recipe.get("result_plant_name") or recipe.get("result_name") or recipe.get("fusion_plant_name")
        raw = dict(recipe)
        # Collect the recipe record as emitted by the parser; names are resolved
        # against the authoritative enum map below where available.
        for side, name in (("incoming", in_name), ("existing", ex_name), ("result", out_name)):
            if name:
                plant_occurrences.setdefault(name, []).append({"recipe": raw, "side": side})
        recipe_rows.append({"source_group": group.get("name"), "recipe": raw,
                            "incoming_plant_name": in_name, "existing_plant_name": ex_name,
                            "result_plant_name": out_name})

# Prefer exact owner matches; then identify relevant system signatures by method
# names and reference evidence. Per-plant class matching is conservative because
# dump.cs may omit or strip dedicated derived classes.
def candidates_for_plant(name):
    exact = [x for x in method_candidates if x["owner_type"] == name]
    if exact:
        return {"match_status": "exact_owner_type_match", "methods": exact[:80]}
    related = [x for x in method_candidates
               if re.search(re.escape(name), x["owner_type"], re.I)
               or any(re.search(re.escape(name), ref, re.I) for ref in x["type_references"])]
    if related:
        return {"match_status": "type_reference_or_owner_name_evidence", "methods": related[:60]}
    # Plant's general combat methods are fallback inherited/base behavior evidence.
    base = [x for x in method_candidates if x["owner_type"] in {"Plant", "Bullet", "Zombie"}]
    return {"match_status": "base_gameplay_signature_fallback", "methods": base[:80]}

plant_summary = []
for name in sorted(plant_occurrences):
    linked = candidates_for_plant(name)
    plant_summary.append({
        "plant_name": name,
        "is_authoritative_plant_enum_name": name in enum_names,
        "recipe_occurrence_count": len(plant_occurrences[name]),
        "combat_signature_match_status": linked["match_status"],
        "combat_method_candidate_count": len(linked["methods"]),
        "combat_method_candidates": linked["methods"],
    })

anim_by_recipe = {}
for item in animation.get("recipes", []):
    anim_by_recipe[item.get("recipe_index")] = item

enriched_recipes = []
for index, item in enumerate(recipe_rows, 1):
    names = {}
    for side in ("incoming", "existing", "result"):
        name = item.get(f"{side}_plant_name")
        names[side] = {"plant_name": name, "combat_evidence": candidates_for_plant(name) if name else
                       {"match_status": "plant_name_unresolved", "methods": []}}
    enriched_recipes.append({
        "recipe_index": index, "recipe": item["recipe"],
        "plant_combat_dependencies": names,
        "animation_dependency_record": anim_by_recipe.get(index),
    })

category_counts = {}
for row in method_candidates:
    for category in row["evidence_categories"]:
        category_counts[category] = category_counts.get(category, 0) + 1

report = {
    "sources": [str(SYSTEM), str(RECIPES), str(CATALOG), str(ENTRYPOINTS), str(ANIMATION)],
    "recipe_count": len(recipe_rows),
    "distinct_recipe_plant_name_count": len(plant_occurrences),
    "authoritative_enum_plant_name_count": len(enum_names),
    "plants_with_exact_owner_type_match": sum(x["combat_signature_match_status"] == "exact_owner_type_match" for x in plant_summary),
    "plants_using_base_signature_fallback": sum(x["combat_signature_match_status"] == "base_gameplay_signature_fallback" for x in plant_summary),
    "combat_method_candidate_count": len(method_candidates),
    "combat_method_category_counts": category_counts,
    "plant_summary": plant_summary,
    "recipe_dependencies": enriched_recipes,
    "global_combat_method_candidates": method_candidates[:300],
    "limitations": [
        "Evidence comes from IL2CPP dump.cs method signatures and declared type references; method bodies and runtime traces are not reconstructed.",
        "Lexical method categories and name-based class links are candidate evidence, not proof that a method is invoked for a given fusion plant.",
        "Base Plant/Bullet/Zombie signatures are fallback generic gameplay context; inherited behavior is not resolved.",
        "Recipe-to-animation associations are included as static report joins and do not verify runtime Animator assignment or parameter values.",
        "Recipe field keys are preserved from the source report; plant name extraction uses common emitted keys and can leave names unresolved if source schema changes."
    ]
}
OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Wrote {OUT}: {len(recipe_rows)} recipes, {len(plant_occurrences)} unique plants, "
      f"{len(method_candidates)} combat signature candidates")
