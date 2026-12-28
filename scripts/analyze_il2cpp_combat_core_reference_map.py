#!/usr/bin/env python3
"""Build a declaration-level static reference map around PVZ combat core types."""
import json
import re
from pathlib import Path

ROOT = Path(".")
SYSTEM = ROOT / "il2cpp-gameplay-system-map-report.json"
ENTRYPOINTS = ROOT / "il2cpp-fusion-gameplay-entrypoints-report.json"
COMBAT = ROOT / "il2cpp-fusion-combat-dependency-report.json"
OUT = ROOT / "il2cpp-combat-core-reference-map-report.json"

def load(path):
    if not path.exists():
        raise SystemExit(f"Required report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))

system = load(SYSTEM)
entrypoints = load(ENTRYPOINTS)
combat = load(COMBAT)

core_types = {
    "Plant", "Bullet", "Zombie", "Shooter", "ShootComponent", "IDamageable", "PlantEntity",
    "ZombieEntity", "PlantManager", "ZombieManager", "PlantFactory",
    "ZombieFactory", "Board", "BoardSpawner", "GridSystem", "PlantFusionRecipes",
    "InGameUI", "Card", "EffectManager", "BulletHelper", "PlantDevelopData",
    "CustomizedPlant"
}
patterns = [
    (r"shoot|fire|attack|throw|launch|projectile", "attack_or_projectile"),
    (r"hit|damage|hurt|collision|impact", "damage_or_collision"),
    (r"health|die|death|alive|dead|destroy", "health_or_death"),
    (r"spawn|create|instantiate|pool|factory", "spawn_or_factory"),
    (r"fusion|recipe|card|planttype", "fusion_or_plant_resolution"),
    (r"anim|sprite|effect|particle", "animation_or_effect"),
]

systems = {x.get("name", ""): x for x in system.get("systems", [])}
edges = []
for edge in system.get("type_reference_edges", []):
    source, target = edge.get("from", ""), edge.get("to", "")
    if source not in core_types and target not in core_types:
        continue
    signature = edge.get("member", "")
    categories = [label for pattern, label in patterns if re.search(pattern, signature, re.I)]
    edges.append({
        "source_type": source, "target_type": target,
        "member_signature": signature, "line": edge.get("line"),
        "combat_or_fusion_categories": categories,
        "source_is_core_type": source in core_types,
        "target_is_core_type": target in core_types,
    })
edges.sort(key=lambda x: (not bool(x["combat_or_fusion_categories"]), x["source_type"],
                          x["target_type"], x["line"] or 0, x["member_signature"]))

outbound, inbound = {}, {}
for edge in edges:
    outbound.setdefault(edge["source_type"], []).append(edge)
    inbound.setdefault(edge["target_type"], []).append(edge)

type_summary = []
for name in sorted(core_types):
    type_summary.append({
        "type_name": name,
        "present_in_system_map": name in systems,
        "outbound_core_reference_count": sum(1 for e in outbound.get(name, []) if e["target_type"] in core_types),
        "inbound_core_reference_count": sum(1 for e in inbound.get(name, []) if e["source_type"] in core_types),
        "outbound_reference_count": len(outbound.get(name, [])),
        "inbound_reference_count": len(inbound.get(name, [])),
        "outbound_combat_fusion_signature_candidates": [
            e for e in outbound.get(name, []) if e["combat_or_fusion_categories"]][:40],
        "inbound_combat_fusion_signature_candidates": [
            e for e in inbound.get(name, []) if e["combat_or_fusion_categories"]][:40],
    })

report = {
    "source_reports": [str(SYSTEM), str(ENTRYPOINTS), str(COMBAT)],
    "core_type_count": len(core_types),
    "filtered_static_reference_edge_count": len(edges),
    "combat_or_fusion_categorized_edge_count": sum(bool(e["combat_or_fusion_categories"]) for e in edges),
    "fusion_entrypoint_candidate_count": entrypoints.get("ranked_candidate_method_count", 0),
    "combat_method_signature_candidate_count": combat.get("combat_method_candidate_count", 0),
    "core_types": type_summary,
    "static_reference_edges": edges,
    "limitations": [
        "Edges are derived from IL2CPP declared type references and method signatures, not executable method-body calls.",
        "A reference direction indicates signature ownership and referenced type, not invocation order or runtime causality.",
        "Lexical category tags are search aids; method names and parameter types do not prove actual behavior.",
        "This report does not reconstruct inheritance dispatch, object instantiation, runtime values, or call stacks."
    ]
}
OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Wrote {OUT}: {len(edges)} static reference edges across {len(core_types)} core types")
