#!/usr/bin/env python3
"""Summarize indirect-call target and memory-base register provenance candidates."""
import json
import re
from collections import Counter
from pathlib import Path

NATIVE = Path("il2cpp-fusion-native-cross-reference-report.json")
MEMORY = Path("il2cpp-fusion-memory-access-map-report.json")
OUT = Path("il2cpp-fusion-register-provenance-report.json")


def load(path):
    if not path.is_file():
        raise SystemExit(f"Required evidence report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def classify_slice(nodes, register):
    instructions = [str(n.get("instruction", "")) for n in nodes]
    joined = " ; ".join(instructions)
    if re.search(r"\b(?:mov|orr)\s+x\d+,\s*x0\b", joined):
        kind = "possible_this_register_copy_from_x0"
    elif re.search(r"\b(?:ldr|ldur)\s+x\d+,\s*\[", joined):
        kind = "loaded_from_memory_candidate"
    elif re.search(r"\b(?:adrp|adr)\b", joined):
        kind = "address_materialization_candidate"
    elif re.search(r"\b(?:add|sub)\s+x\d+,\s*x\d+", joined):
        kind = "register_arithmetic_candidate"
    elif nodes:
        kind = "other_register_definition_chain"
    else:
        kind = "no_definition_recovered"
    return {
        "register": register,
        "classification": kind,
        "definition_node_count": len(nodes),
        "instructions": instructions,
        "interpretation": (
            "heuristic register provenance only; address-ordered slice may mix CFG paths "
            "and does not establish runtime object identity or call destination"
        ),
    }


native = load(NATIVE)
memory = load(MEMORY)
memory_by_callsite = {
    str(c.get("callsite_va")): c
    for c in memory.get("indirect_call_sites", [])
}
rows = []
target_classes = Counter()
base_classes = Counter()
for call in native.get("indirect_call_sites", []):
    callsite = str(call.get("callsite_va"))
    caller = call.get("caller_method_candidate", {}) or {}
    target_reg = str(call.get("register", "")).strip()
    target = classify_slice(call.get("backward_register_definition_slice", []) or [], target_reg)
    target_classes[target["classification"]] += 1
    mapped = memory_by_callsite.get(callsite, {})
    base_rows = []
    for access in mapped.get("memory_accesses", []) or []:
        base = classify_slice(
            access.get("base_register_definition_slice", []) or [],
            str(access.get("base_register") or "")
        )
        base_rows.append({
            "instruction_address": access.get("instruction_address"),
            "instruction": access.get("instruction"),
            "base_register": access.get("base_register"),
            "displacement_hex": access.get("displacement_hex"),
            "field_candidates": access.get("same_caller_owner_nonstatic_field_candidates", []),
            "base_provenance": base,
        })
        base_classes[base["classification"]] += 1
    rows.append({
        "caller": caller,
        "callsite_va": callsite,
        "indirect_instruction": call.get("instruction"),
        "target_register_provenance": target,
        "memory_base_provenance": base_rows,
        "evidence_status": "static_provenance_candidate_not_runtime_resolution",
    })

report = {
    "title": "Fusion indirect-call target and memory-base register provenance",
    "evidence_sources": [str(NATIVE), str(MEMORY)],
    "callsite_count": len(rows),
    "call_sites_with_target_definition_slice": sum(
        x["target_register_provenance"]["definition_node_count"] > 0 for x in rows
    ),
    "memory_access_count": sum(len(x["memory_base_provenance"]) for x in rows),
    "target_register_classification_counts": dict(target_classes),
    "memory_base_classification_counts": dict(base_classes),
    "indirect_call_sites": rows,
    "limitations": [
        "Register slices are bounded address-ordered heuristics and may mix control-flow paths.",
        "A copy from x0 is only a possible instance-argument provenance clue under the AArch64 calling convention.",
        "Memory loads are not dereferenced and their runtime values are unknown.",
        "No virtual dispatch table, function pointer, or final indirect-call destination is resolved by this report.",
        "Field candidates remain numeric-offset correlations and do not prove object identity.",
    ],
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({
    "output": str(OUT),
    "callsite_count": report["callsite_count"],
    "call_sites_with_target_definition_slice": report["call_sites_with_target_definition_slice"],
    "memory_access_count": report["memory_access_count"],
    "target_register_classification_counts": report["target_register_classification_counts"],
    "memory_base_classification_counts": report["memory_base_classification_counts"],
}, ensure_ascii=False, indent=2))
