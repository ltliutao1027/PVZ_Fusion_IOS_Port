#!/usr/bin/env python3
"""Classify native instruction shapes feeding fusion-related indirect calls."""
import json
from pathlib import Path

NATIVE = Path("il2cpp-fusion-native-cross-reference-report.json")
CFG = Path("il2cpp-fusion-cfg-dataflow-report.json")
OUT = Path("il2cpp-fusion-indirect-dispatch-shapes-report.json")


def load(path):
    if not path.is_file():
        raise SystemExit(f"Required evidence report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


native = load(NATIVE)
cfg = load(CFG)
traces = {
    (m.get("owner"), m.get("name"), m.get("rva")): m.get("instructions", [])
    for m in native.get("method_instruction_traces", [])
}
rows = []
for call in cfg.get("indirect_call_sites", []):
    caller = call.get("caller", {}) or {}
    key = (caller.get("owner"), caller.get("name"), caller.get("rva"))
    ins = traces.get(key, [])
    by_addr = {int(x["address"]): x for x in ins}
    site = int(call["callsite_va"], 16)
    ordered = sorted((a, x) for a, x in by_addr.items() if a <= site)
    window = [x for _, x in ordered[-20:]]
    texts = [(x.get("mnemonic", "") + " " + x.get("operands", "")).strip() for x in window]
    target_defs = call.get("reaching_target_definitions", [])
    def_text = target_defs[0].get("instruction", "") if len(target_defs) == 1 else ""
    has_class_vtable_shape = (
        def_text.startswith("ldp ") and
        any(t.startswith("add x0, x8, #0x138") for t in texts) and
        any(t.startswith("ldr x10, [x8, #0xb0]") for t in texts)
    )
    if has_class_vtable_shape:
        shape = "il2cpp_class_vtable_or_interface_dispatch_candidate"
        confidence = "pattern_candidate_not_resolved"
    elif def_text.startswith("ldr ") and "[x8, #" in def_text:
        shape = "object_field_loaded_indirect_target_candidate"
        confidence = "field_and_target_value_unresolved"
    elif def_text.startswith("ldp "):
        shape = "paired_pointer_load_indirect_target_candidate"
        confidence = "dispatch_structure_unresolved"
    else:
        shape = "other_or_unclassified_indirect_target"
        confidence = "unresolved"
    rows.append({
        "caller": caller,
        "callsite_va": call.get("callsite_va"),
        "indirect_instruction": call.get("indirect_instruction"),
        "target_register": call.get("target_register"),
        "target_definition_instruction": def_text,
        "dispatch_shape": shape,
        "confidence": confidence,
        "supporting_instruction_window": texts,
        "limitations": [
            "Instruction-shape classification is heuristic and does not resolve runtime pointers.",
            "A vtable/interface-dispatch-like sequence is not proof of the exact IL2CPP dispatch mechanism or destination.",
            "The bounded instruction trace may omit predecessor paths and does not model memory contents."
        ]
    })

report = {
    "title": "Fusion indirect-call dispatch shape candidates",
    "callsite_count": len(rows),
    "il2cpp_class_vtable_or_interface_dispatch_candidates": sum(
        x["dispatch_shape"] == "il2cpp_class_vtable_or_interface_dispatch_candidate" for x in rows
    ),
    "object_field_loaded_target_candidates": sum(
        x["dispatch_shape"] == "object_field_loaded_indirect_target_candidate" for x in rows
    ),
    "paired_pointer_load_candidates": sum(
        x["dispatch_shape"] == "paired_pointer_load_indirect_target_candidate" for x in rows
    ),
    "unclassified_candidates": sum(x["dispatch_shape"] == "other_or_unclassified_indirect_target" for x in rows),
    "indirect_call_sites": rows,
    "evidence_status": "static_instruction_shape_candidates_not_runtime_dispatch_resolution"
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({
    "output": str(OUT),
    "callsite_count": report["callsite_count"],
    "il2cpp_class_vtable_or_interface_dispatch_candidates": report["il2cpp_class_vtable_or_interface_dispatch_candidates"],
    "object_field_loaded_target_candidates": report["object_field_loaded_target_candidates"],
    "paired_pointer_load_candidates": report["paired_pointer_load_candidates"],
    "unclassified_candidates": report["unclassified_candidates"]
}, ensure_ascii=False, indent=2))
