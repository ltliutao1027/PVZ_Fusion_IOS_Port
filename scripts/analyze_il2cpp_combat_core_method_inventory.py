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
    "PlantManager", "Shooter", "Bullet", "BulletHelper", "Zombie", "ZombieEntity",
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
out = {
    "source_report": str(SOURCE),
    "requested_core_type_count": len(CORE),
    "found_core_type_count": sum(x["present_in_source"] for x in inventory),
    "total_core_method_count": sum(x["method_count"] for x in inventory),
    "core_types": inventory,
    "limitations": [
        "The inventory is based on IL2CPP dump declarations and method signatures.",
        "Signatures do not reveal method bodies or establish runtime invocation order.",
        "Types absent from the gameplay system map are marked absent from this input report only."
    ],
}
OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Wrote {OUT}: {out['found_core_type_count']}/{len(CORE)} types, {out['total_core_method_count']} methods")
