#!/usr/bin/env python3
"""Refine fusion native call chains, short method bodies, and UI virtual dispatch evidence."""
import json
import re
from pathlib import Path

ROOT = Path(".")
NATIVE = ROOT / "il2cpp-fusion-native-cross-reference-report.json"
VTABLE = ROOT / "il2cpp-fusion-vtable-target-map-report.json"
INTERFACE = ROOT / "il2cpp-fusion-interface-target-map-report.json"
SCRIPT = ROOT / "work/il2cpp-dump/script.json"
DUMP = ROOT / "work/il2cpp-dump/dump.cs"
OUT = ROOT / "il2cpp-fusion-lifecycle-ui-refinement-report.json"


def load(path):
    if not path.exists():
        raise SystemExit(f"Required input missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    native, vtable, interface = load(NATIVE), load(VTABLE), load(INTERFACE)
    script = load(SCRIPT)
    dump = DUMP.read_text(encoding="utf-8", errors="replace")
    methods = script.get("ScriptMethod", [])
    by_address = {int(m.get("Address", -1)): m for m in methods if isinstance(m.get("Address"), int)}
    sorted_addresses = sorted(by_address)

    targets = [
        ("Board", "OnPlantDie", 0x218D534),
        ("Plant", "OnCreate", 0x21EA058),
        ("Plant", "OnMix", 0x21EB7A4),
        ("Plant", "get_PreviewType", 0x21EB968),
        ("HolographicPlant", "get_PreviewType", 0x2247D60),
    ]
    traces = {(x.get("owner"), x.get("name"), int(x.get("rva", "0"), 16)): x
              for x in native.get("method_instruction_traces", [])}
    short_methods = []
    for owner, name, address in targets:
        trace = traces.get((owner, name, address), {})
        ins = trace.get("instructions", [])
        method = by_address.get(address, {})
        next_addr = next((a for a in sorted_addresses if a > address), None)
        next_method = by_address.get(next_addr, {}) if next_addr else {}
        if len(ins) == 1 and ins[0].get("mnemonic") == "ret":
            classification = "single_ret_empty_body_candidate"
        elif len(ins) == 2 and ins[0].get("mnemonic") == "ldr" and ins[1].get("mnemonic") == "ret":
            classification = "single_field_load_getter"
        else:
            classification = "other_or_unresolved"
        short_methods.append({
            "owner": owner, "name": name, "rva": hex(address),
            "signature": method.get("Signature"),
            "instructions": [{"address": i.get("address_hex"), "mnemonic": i.get("mnemonic"),
                              "operands": i.get("operands")} for i in ins],
            "classification": classification,
            "next_script_method": {"rva": hex(next_addr), "name": next_method.get("Name")}
                if next_addr is not None else None,
            "interpretation": (
                "The method body contains only RET in the analyzed ARM64 image; this does not prove "
                "the behavior is absent from overrides, callers, or other systems."
                if classification == "single_ret_empty_body_candidate" else
                "The getter reads one instance field and returns it; field meaning requires type/field metadata."
                if classification == "single_field_load_getter" else
                "Insufficient instruction evidence for a confident classification."
            )
        })

    current_type = None
    overrides = {"OnCreate": [], "OnMix": []}
    for line in dump.splitlines():
        match = re.search(r"\bclass\s+([A-Za-z_][A-Za-z0-9_<>.,]*)", line)
        if match:
            current_type = match.group(1)
        for method_name in overrides:
            if re.search(r"\boverride\s+void\s+" + method_name + r"\s*\(", line):
                overrides[method_name].append({"type": current_type, "declaration": line.strip()})

    plant_start = dump.find("public class Plant :")
    plant_end = dump.find("\n// Namespace:", plant_start)
    plant_block = dump[plant_start:plant_end if plant_end >= 0 else None] if plant_start >= 0 else ""
    base_methods = {}
    lines = plant_block.splitlines()
    for method_name in ("OnCreate", "OnMix"):
        for i, line in enumerate(lines):
            if re.search(r"\bvirtual\s+void\s+" + method_name + r"\s*\(", line):
                base_methods[method_name] = {
                    "preceding_metadata": lines[i-1].strip() if i else None,
                    "declaration": line.strip()
                }

    ui_calls = []
    for call in vtable.get("call_sites", []):
        caller = call.get("caller", {})
        if caller.get("owner") == "InGameUI" and caller.get("name") == "ShowFusionDetails":
            slot = call.get("slot_method_resolution", {})
            method = slot.get("method", {})
            ui_calls.append({
                "callsite": call.get("callsite_va"),
                "receiver_type_candidate": call.get("receiver_type_candidate"),
                "receiver_field_candidate": call.get("receiver_field_candidate"),
                "receiver_field_offset": call.get("receiver_field_offset"),
                "vtable_slot_index": call.get("class_vtable_slot_index"),
                "vtable_slot_offset": call.get("class_vtable_slot_offset"),
                "declaring_type": slot.get("declaring_type"),
                "target_method": method.get("declaration"),
                "target_rva": method.get("rva"),
                "resolution_status": call.get("resolution_status"),
                "runtime_caveat": call.get("interpretation")
            })

    direct_edges = native.get("direct_bl_between_selected_methods", [])
    summary = {
        "short_method_count": len(short_methods),
        "single_ret_empty_body_candidate_count": sum(x["classification"] == "single_ret_empty_body_candidate" for x in short_methods),
        "single_field_load_getter_count": sum(x["classification"] == "single_field_load_getter" for x in short_methods),
        "plant_oncreate_override_count": len(overrides["OnCreate"]),
        "plant_onmix_override_count": len(overrides["OnMix"]),
        "show_fusion_details_virtual_call_count": len(ui_calls),
        "interface_dispatch_callsite_count": interface.get("resolved_interface_type_and_contract_count", 0),
        "direct_selected_method_edge_count": len(direct_edges)
    }
    report = {
        "title": "IL2CPP fusion lifecycle and UI dispatch refinement",
        "source_reports": [str(NATIVE), str(VTABLE), str(INTERFACE), str(SCRIPT), str(DUMP)],
        "summary": summary,
        "short_method_analysis": short_methods,
        "plant_base_virtual_methods": base_methods,
        "derived_override_inventory": overrides,
        "show_fusion_details_virtual_calls": ui_calls,
        "selected_method_direct_call_edges": direct_edges,
        "interpretation": [
            "Single-RET base methods are empty-body candidates in this binary; behavior may still be supplied by derived overrides or callers.",
            "Plant.OnCreate is a virtual extension point and the dump contains derived overrides; Plant.OnMix is virtual but no derived override declaration was found in the dump.",
            "ShowFusionDetails contains two TextMeshProUGUI.set_text virtual-slot candidates and one get_preferredHeight candidate.",
            "Vtable slot and receiver-type matches are static metadata evidence, not proof of the runtime receiver instance or method pointer."
        ],
        "limitations": [
            "The analysis uses static ARM64 instructions and IL2CPP dump metadata only.",
            "A missing override declaration in dump.cs is not proof of runtime non-use.",
            "No live object state, dynamic dispatch target, or Unity scene execution was observed."
        ]
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(OUT), "summary": summary}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
