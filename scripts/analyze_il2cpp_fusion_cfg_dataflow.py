#!/usr/bin/env python3
"""CFG-aware reaching-definition analysis for fusion-related ARM64 indirect calls."""
import json
from collections import defaultdict, deque
from pathlib import Path

NATIVE = Path("il2cpp-fusion-native-cross-reference-report.json")
MEMORY = Path("il2cpp-fusion-memory-access-map-report.json")
OUT = Path("il2cpp-fusion-cfg-dataflow-report.json")


def load(path):
    if not path.is_file():
        raise SystemExit(f"Required evidence report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def aliases(reg):
    if reg.startswith("x") and reg[1:].isdigit():
        return {reg, "w" + reg[1:]}
    if reg.startswith("w") and reg[1:].isdigit():
        return {reg, "x" + reg[1:]}
    return {reg}


def build_cfg(instructions):
    ordered = sorted(instructions, key=lambda x: int(x["address"]))
    by_addr = {int(x["address"]): x for x in ordered}
    succ = {a: set() for a in by_addr}
    for i, row in enumerate(ordered):
        a = int(row["address"])
        nxt = int(ordered[i + 1]["address"]) if i + 1 < len(ordered) else None
        kind = row.get("flow_kind", "normal")
        target = row.get("branch_target")
        if kind == "conditional_branch":
            if target in by_addr:
                succ[a].add(target)
            if nxt in by_addr:
                succ[a].add(nxt)
        elif kind == "direct_branch":
            if target in by_addr:
                succ[a].add(target)
        elif kind in ("return", "indirect_branch"):
            pass
        else:
            if nxt in by_addr:
                succ[a].add(nxt)
    pred = defaultdict(set)
    for src, targets in succ.items():
        for dst in targets:
            pred[dst].add(src)
    return ordered, by_addr, succ, pred


def reaching_definitions(ordered, by_addr, pred):
    addresses = [int(x["address"]) for x in ordered]
    gen = {}
    kill_regs = {}
    for row in ordered:
        a = int(row["address"])
        written = set(row.get("registers_written", []))
        gen[a] = written
        kill_regs[a] = set().union(*(aliases(r) for r in written)) if written else set()
    in_defs = {a: set() for a in addresses}
    out_defs = {a: set() for a in addresses}
    changed = True
    rounds = 0
    while changed and rounds < max(8, len(addresses) * 2):
        changed = False
        rounds += 1
        for a in addresses:
            incoming = set().union(*(out_defs[p] for p in pred.get(a, ()))) if pred.get(a) else set()
            killed = kill_regs[a]
            outgoing = {d for d in incoming if not (aliases(d[1]) & killed)}
            outgoing |= {(a, reg) for reg in gen[a]}
            if incoming != in_defs[a] or outgoing != out_defs[a]:
                in_defs[a], out_defs[a] = incoming, outgoing
                changed = True
    return in_defs, rounds, changed


def definitions_for(reg, address, in_defs, by_addr):
    wanted = aliases(reg)
    defs = []
    for def_addr, def_reg in sorted(in_defs.get(address, set())):
        if aliases(def_reg) & wanted:
            row = by_addr.get(def_addr, {})
            defs.append({
                "address": row.get("address_hex", hex(def_addr)),
                "instruction": (row.get("mnemonic", "") + " " + row.get("operands", "")).strip(),
                "register_written": def_reg,
                "registers_read": row.get("registers_read", []),
            })
    return defs


def provenance_slice(reg, address, in_defs, by_addr, limit=24):
    queue = deque([(reg, address, 0)])
    seen = set()
    result = []
    while queue and len(result) < limit:
        wanted, at, depth = queue.popleft()
        key = (wanted, at)
        if key in seen:
            continue
        seen.add(key)
        defs = definitions_for(wanted, at, in_defs, by_addr)
        for definition in defs:
            item = dict(definition)
            item["depth"] = depth
            result.append(item)
            def_addr = int(definition["address"], 16)
            for source_reg in definition["registers_read"]:
                if source_reg.startswith(("x", "w")) and source_reg[1:].isdigit():
                    queue.append((source_reg, def_addr, depth + 1))
    return result


native = load(NATIVE)
memory = load(MEMORY)
trace_by_method = {
    (x.get("owner"), x.get("name"), x.get("rva")): x.get("instructions", [])
    for x in native.get("method_instruction_traces", [])
}
memory_by_call = {str(x.get("callsite_va")): x for x in memory.get("indirect_call_sites", [])}
method_cache = {}
rows = []
for call in native.get("indirect_call_sites", []):
    caller = call.get("caller_method_candidate", {}) or {}
    key = (caller.get("owner"), caller.get("name"), caller.get("rva"))
    if key not in method_cache:
        instructions = trace_by_method.get(key, [])
        ordered, by_addr, succ, pred = build_cfg(instructions)
        in_defs, rounds, capped = reaching_definitions(ordered, by_addr, pred)
        method_cache[key] = (by_addr, succ, pred, in_defs, rounds, capped)
    by_addr, succ, pred, in_defs, rounds, capped = method_cache[key]
    call_addr = int(call["callsite_va"], 16)
    target_reg = str(call.get("register", "")).strip()
    target_defs = definitions_for(target_reg, call_addr, in_defs, by_addr)
    target_slice = provenance_slice(target_reg, call_addr, in_defs, by_addr)
    mapped = memory_by_call.get(str(call.get("callsite_va")), {})
    memory_rows = []
    for access in mapped.get("memory_accesses", []):
        ins_addr_text = access.get("instruction_address")
        if not ins_addr_text:
            continue
        ins_addr = int(ins_addr_text, 16)
        base_reg = str(access.get("base_register") or "")
        base_defs = definitions_for(base_reg, ins_addr, in_defs, by_addr)
        memory_rows.append({
            "instruction_address": ins_addr_text,
            "instruction": access.get("instruction"),
            "base_register": base_reg,
            "displacement_hex": access.get("displacement_hex"),
            "reaching_base_definitions": base_defs,
            "base_provenance_slice": provenance_slice(base_reg, ins_addr, in_defs, by_addr, 16),
            "same_caller_owner_nonstatic_field_candidates": access.get("same_caller_owner_nonstatic_field_candidates", []),
            "definition_status": "unique_reaching_definition" if len(base_defs) == 1 else
                "multiple_reaching_definitions" if len(base_defs) > 1 else "no_reaching_definition_or_entry_value",
        })
    target_load_rows = []
    for definition in target_defs:
        matching_accesses = [
            access for access in mapped.get("memory_accesses", [])
            if access.get("instruction_address") == definition.get("address")
        ]
        instruction_text = definition.get("instruction", "")
        if instruction_text.startswith("ldp "):
            load_kind = "paired_memory_load_candidate"
        elif instruction_text.startswith("ldr "):
            load_kind = "single_memory_load_candidate"
        elif instruction_text.startswith(("mov ", "adrp ", "add ")):
            load_kind = "register_or_address_computation"
        else:
            load_kind = "other_register_definition"
        target_load_rows.append({
            "definition_address": definition.get("address"),
            "definition_instruction": instruction_text,
            "load_kind": load_kind,
            "matching_memory_operand_records": matching_accesses,
            "interpretation": (
                "The unique reaching definition is a load instruction; its loaded runtime value and final branch destination remain unresolved."
                if load_kind in ("paired_memory_load_candidate", "single_memory_load_candidate")
                else "This is a register definition, not proof of the final indirect-call destination."
            ),
        })
    rows.append({
        "caller": caller,
        "callsite_va": call.get("callsite_va"),
        "indirect_instruction": call.get("instruction"),
        "target_register": target_reg,
        "reaching_target_definitions": target_defs,
        "target_load_analysis": target_load_rows,
        "target_provenance_slice": target_slice,
        "target_definition_status": "unique_reaching_definition" if len(target_defs) == 1 else
            "multiple_reaching_definitions" if len(target_defs) > 1 else "no_reaching_definition_or_entry_value",
        "memory_accesses": memory_rows,
        "cfg_metrics": {
            "decoded_instruction_count": len(by_addr),
            "cfg_edge_count": sum(len(x) for x in succ.values()),
            "cfg_node_count_with_predecessors": sum(bool(x) for x in pred.values()),
            "dataflow_iterations": rounds,
            "iteration_limit_reached": capped,
        },
        "evidence_status": "static_cfg_reaching_definitions_not_runtime_resolution",
    })

report = {
    "title": "Fusion ARM64 CFG-aware reaching definitions and provenance candidates",
    "evidence_sources": [str(NATIVE), str(MEMORY)],
    "callsite_count": len(rows),
    "methods_with_instruction_trace": len(method_cache),
    "calls_with_unique_target_definition": sum(x["target_definition_status"] == "unique_reaching_definition" for x in rows),
    "calls_with_multiple_target_definitions": sum(x["target_definition_status"] == "multiple_reaching_definitions" for x in rows),
    "calls_without_recovered_target_definition": sum(x["target_definition_status"] == "no_reaching_definition_or_entry_value" for x in rows),
    "calls_whose_unique_definition_is_memory_load": sum(
        x["target_definition_status"] == "unique_reaching_definition" and
        bool(x.get("target_load_analysis")) and
        x["target_load_analysis"][0]["load_kind"] in ("paired_memory_load_candidate", "single_memory_load_candidate")
        for x in rows
    ),
    "calls_with_target_load_memory_operand_context": sum(
        any(x.get("matching_memory_operand_records") for x in row.get("target_load_analysis", []))
        for row in rows
    ),
    "indirect_call_sites": rows,
    "limitations": [
        "The CFG is reconstructed from decoded instructions reachable in the existing bounded method traversal; missing or unresolved edges can make the graph incomplete.",
        "Register reaching definitions use a conservative union at merge points and do not model register value constants or memory contents.",
        "AArch64 register aliases are approximated as xN/wN pairs; SIMD, flags, stack memory, and implicit architectural state are not tracked.",
        "The method traversal may omit paths beyond indirect branches and configured span/instruction limits.",
        "Reaching definitions identify candidate machine instructions, not runtime object identities, vtable slots, function pointers, or final indirect-call destinations.",
        "No dynamic execution or device instrumentation is performed."
    ],
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({
    "output": str(OUT),
    "callsite_count": report["callsite_count"],
    "methods_with_instruction_trace": report["methods_with_instruction_trace"],
    "calls_with_unique_target_definition": report["calls_with_unique_target_definition"],
    "calls_with_multiple_target_definitions": report["calls_with_multiple_target_definitions"],
    "calls_without_recovered_target_definition": report["calls_without_recovered_target_definition"],
}, ensure_ascii=False, indent=2))
