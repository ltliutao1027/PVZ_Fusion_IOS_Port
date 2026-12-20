#!/usr/bin/env python3
"""Correlate serialized plant Animator parameters with IL2CPP plant method signatures.

This is a structural/signature correlation only; method bodies are not available
from the Il2CppDumper declaration output and no runtime call is inferred.
"""
from pathlib import Path
import json
import re

CATALOG = Path("il2cpp-plant-runtime-catalog-report.json")
ANIM = Path("unity-plant-animation-state-sprite-report.json")
OUT = Path("unity-plant-animation-runtime-logic-report.json")

def load(path):
    if not path.is_file():
        raise SystemExit(f"Required report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))

catalog = load(CATALOG)
anim = load(ANIM)
runtime_types = catalog.get("runtime_types", [])
controllers = anim.get("controllers", [])
pattern = re.compile(r"shoot|anim|attack|fire|bullet|projectile", re.I)

def relevant_methods(t):
    return [
        {"line": m.get("line"), "signature": m.get("signature")}
        for m in t.get("methods", [])
        if pattern.search(m.get("signature", ""))
    ]

base = next((t for t in runtime_types if t.get("name") == "Plant"), None)
base_methods = relevant_methods(base) if base else []
rows = []
for controller in controllers:
    name = controller.get("name", "")
    candidates = [
        t for t in runtime_types
        if t.get("name", "").lower() == name.lower()
    ]
    rows.append({
        "animator_controller": name,
        "controller_key": controller.get("key"),
        "parameters": controller.get("parameters", []),
        "matching_runtime_types": [{
            "name": t.get("name"),
            "type_def_index": t.get("type_def_index"),
            "declaration": t.get("declaration"),
            "relevant_fields": [
                f for f in t.get("fields", [])
                if pattern.search(f.get("name", "") + " " + f.get("type", ""))
            ],
            "relevant_method_signatures": relevant_methods(t)
        } for t in candidates],
        "base_plant_method_signatures": base_methods
    })

report = {
    "controller_count": len(rows),
    "controllers_with_matching_runtime_type": sum(bool(r["matching_runtime_types"]) for r in rows),
    "base_plant_type_def_index": base.get("type_def_index") if base else None,
    "controllers": rows,
    "limitations": [
        "IL2CPP catalog entries contain declarations and signatures, not method bodies.",
        "Matching a controller name to a runtime type is a name-based candidate correlation, not proof of assignment.",
        "Base Plant method signatures provide architectural clues only; they do not prove which methods set Animator parameters.",
        "Runtime calls such as Animator.SetTrigger/SetBool require method-body or call-site evidence not present in these reports."
    ]
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "controller_count": report["controller_count"],
    "controllers_with_matching_runtime_type": report["controllers_with_matching_runtime_type"],
    "base_plant_method_signature_count": len(base_methods)
}, ensure_ascii=False, indent=2))
