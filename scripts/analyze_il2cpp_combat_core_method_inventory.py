#!/usr/bin/env python3
"""Extract a focused method inventory for core gameplay types from the IL2CPP system map."""
import json
from pathlib import Path

SOURCE = Path("il2cpp-gameplay-system-map-report.json")
OUT = Path("il2cpp-combat-core-method-inventory-report.json")
if not SOURCE.exists():
    raise SystemExit(f"Required report missing: {SOURCE}")
data = json.loads(SOURCE.read_text(encoding="utf-8"))
CORE = [
    "Board", "BoardSpawner", "Plant", "PlantEntity", "PlantData", "PlantFactory",
    "PlantManager", "Shooter", "ShootComponent", "Bullet", "BulletHelper", "Zombie", "ZombieEntity",
    "ZombieData", "ZombieFactory", "ZombieManager", "IDamageable", "Damageable",
    "DamageData", "InGameUI", "Card", "PlantFusionRecipes",
]
systems = {row.get("name"): row for row in data.get("systems", [])}
inventory = []
for name in CORE:
    row = systems.get(name)
    if not row:
        inventory.append({"type_name": name, "present_in_source": False, "method_count": 0, "methods": []})
        continue
    methods = []
    seen = set()
    groups = row.get("method_groups", {})
    group_by_sig = {}
    for group, members in groups.items():
        for member in members:
            group_by_sig.setdefault(member.get("signature", ""), []).append(group)
    for member in row.get("members", []):
        sig = member.get("signature", "")
        if not sig or sig in seen or not sig.endswith("{ }"):
            continue
        seen.add(sig)
        methods.append({
            "line": member.get("line"),
            "signature": sig,
            "type_references": member.get("type_references", []),
            "method_groups": sorted(group_by_sig.get(sig, [])),
        })
    inventory.append({
        "type_name": name,
        "present_in_source": True,
        "declaration": row.get("declaration"),
        "method_count": len(methods),
        "methods": methods,
    })
# Summarize classifier groups and build conservative signature-reference edges.
from collections import Counter
all_group_counts = Counter()
for type_row in inventory:
    type_group_counts = Counter(
        group for method in type_row.get("methods", []) for group in method.get("method_groups", [])
    )
    type_row["method_group_counts"] = dict(sorted(type_group_counts.items()))
    all_group_counts.update(type_group_counts)
core_names = set(CORE)
reference_edges = []
for type_row in inventory:
    source_name = type_row["type_name"]
    for method in type_row.get("methods", []):
        for referenced_type in method.get("type_references", []):
            if referenced_type in core_names and referenced_type != source_name:
                reference_edges.append({
                    "source_type": source_name,
                    "method_signature": method["signature"],
                    "referenced_core_type": referenced_type,
                    "method_groups": method.get("method_groups", []),
                    "evidence_kind": "signature_type_reference_not_runtime_call",
                })
reference_pair_counts = Counter((edge["source_type"], edge["referenced_core_type"]) for edge in reference_edges)
reference_pairs = [
    {"source_type": source, "referenced_core_type": target, "reference_count": count}
    for (source, target), count in sorted(reference_pair_counts.items())
]
out = {
    "source_report": str(SOURCE),
    "requested_core_type_count": len(CORE),
    "found_core_type_count": sum(x["present_in_source"] for x in inventory),
    "total_core_method_count": sum(x["method_count"] for x in inventory),
    "method_group_counts": dict(sorted(all_group_counts.items())),
    "core_type_reference_edge_count": len(reference_edges),
    "core_type_reference_pairs": reference_pairs,
    "core_type_reference_edges": reference_edges,
    "core_types": inventory,
    "limitations": [
        "The inventory is based on IL2CPP dump declarations and method signatures.",
        "Signatures do not reveal method bodies or establish runtime invocation order.",
        "Core-type reference edges are extracted from signature type references only; they are not method-call edges or runtime call traces.",
        "Types absent from the gameplay system map are marked absent from this input report only."
    ],
}
OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Wrote {OUT}: {out['found_core_type_count']}/{len(CORE)} types, {out['total_core_method_count']} methods")
