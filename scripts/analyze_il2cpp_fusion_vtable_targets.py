#!/usr/bin/env python3
"""Resolve fusion-related indirect calls against Il2CppDumper class vtable slots."""
import json
import re
from pathlib import Path

DUMP = Path("work/il2cpp-dump/dump.cs")
CFG = Path("il2cpp-fusion-cfg-dataflow-report.json")
MEM = Path("il2cpp-fusion-memory-access-map-report.json")
OUT = Path("il2cpp-fusion-vtable-target-map-report.json")


def read_json(path):
    if not path.is_file():
        raise SystemExit(f"Missing required input: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


lines = DUMP.read_text(encoding="utf-8", errors="replace").splitlines()
types = {}
for i, line in enumerate(lines):
    if "TypeDefIndex:" not in line or not re.search(r"\\b(class|interface|struct)\\s+", line):
        continue
    match = re.search(
        r"\\b(class|interface|struct)\\s+([^ :<{]+)(?:<[^>]*>)?\\s*(?::\\s*(.*?))?\\s*// TypeDefIndex: (\\d+)",
        line,
    )
    if not match:
        continue
    kind, name, bases, type_index = match.groups()
    start = i
    while start < len(lines) and "{" not in lines[start]:
        start += 1
    if start >= len(lines):
        continue
    depth = 0
    end = start
    for end in range(start, len(lines)):
        depth += lines[end].count("{") - lines[end].count("}")
        if depth == 0:
            break
    block = lines[start:end + 1]
    fields, methods = [], []
    for j, item in enumerate(block):
        field_match = re.search(
            r"^\\s*(?:public|private|protected|internal)\\s+(?:static\\s+)?(.+?)\\s+(\\w+)\\s*;\\s*//\\s*(0x[0-9A-Fa-f]+)",
            item,
        )
        if field_match:
            fields.append({
                "type": field_match.group(1).strip(),
                "name": field_match.group(2),
                "offset": field_match.group(3).lower(),
            })
        method_match = re.search(r"// RVA: (0x[0-9A-Fa-f]+).*?Slot: (\\d+)", item)
        if method_match and j + 1 < len(block):
            methods.append({
                "rva": method_match.group(1).lower(),
                "slot": int(method_match.group(2)),
                "declaration": block[j + 1].strip(),
            })
    types[int(type_index)] = {
        "typedef_index": int(type_index), "name": name, "kind": kind,
        "bases": (bases or "").strip(), "fields": fields, "methods": methods,
    }

by_name = {}
for item in types.values():
    by_name.setdefault(item["name"], []).append(item)


def get_type(name, prefer_index=None):
    if prefer_index is not None and prefer_index in types:
        return types[prefer_index]
    matches = by_name.get(name, [])
    return matches[0] if len(matches) == 1 else None


def resolve_slot(type_name, slot):
    current = get_type(type_name)
    seen, chain = set(), []
    while current and current["typedef_index"] not in seen:
        seen.add(current["typedef_index"])
        chain.append(current)
        matches = [method for method in current["methods"] if method["slot"] == slot]
        if matches:
            return {
                "declaring_type": current["name"],
                "typedef_index": current["typedef_index"],
                "method": matches[0],
                "inheritance_chain": [entry["name"] for entry in chain],
            }
        base = current["bases"].split(",")[0].strip().split("<")[0].strip()
        current = get_type(base.split(".")[-1]) if base else None
    return {"declaring_type": None, "method": None,
            "inheritance_chain": [entry["name"] for entry in chain]}


cfg = read_json(CFG)
memory = read_json(MEM)
memory_by_site = {item.get("callsite_va"): item
                  for item in memory.get("indirect_call_sites", [])}
target_sites = {"0x22f1f40", "0x3f30188", "0x3f3020c", "0x3f30228"}
rows = []
for call in cfg.get("indirect_call_sites", []):
    site = call.get("callsite_va")
    if site not in target_sites:
        continue
    caller = call.get("caller", {})
    definition = call.get("reaching_target_definitions", [{}])[0].get("instruction", "")
    match = re.search(r"\\[x\\d+,\\s*#(0x[0-9a-fA-F]+)\\]", definition)
    displacement = int(match.group(1), 16) if match else None
    slot = ((displacement - 0x138) // 0x10
            if displacement is not None and displacement >= 0x138
            and (displacement - 0x138) % 0x10 == 0 else None)

    receiver_type, receiver_field, field_offset = None, None, None
    if site == "0x22f1f40":
        receiver_type = "Plantwalker"
    else:
        owner = get_type("InGameUI", 14359)
        wanted_offset = "0x190" if site == "0x3f30188" else "0x198"
        field = next((item for item in owner["fields"]
                      if item["offset"] == wanted_offset), None) if owner else None
        if field:
            receiver_type = field["type"].split(".")[-1].split("<")[0]
            receiver_field, field_offset = field["name"], field["offset"]

    resolution = resolve_slot(receiver_type, slot) if receiver_type and slot is not None else None
    rows.append({
        "caller": caller, "callsite_va": site,
        "indirect_instruction": call.get("indirect_instruction"),
        "target_load_instruction": definition,
        "class_vtable_slot_offset": hex(displacement) if displacement is not None else None,
        "class_vtable_slot_index": slot,
        "receiver_type_candidate": receiver_type,
        "receiver_field_candidate": receiver_field,
        "receiver_field_offset": field_offset,
        "slot_method_resolution": resolution,
        "resolution_status": (
            "slot_and_receiver_type_match_to_dump_method"
            if resolution and resolution["method"] else "unresolved_or_partial"
        ),
        "interpretation": (
            "Static vtable slot/type mapping; actual runtime receiver class and method pointer are not read."
        ),
    })

interface_context = []
for type_index in [1040, 1590, 14359, 14368, 781, 14345, 13783]:
    item = types.get(type_index)
    if not item:
        continue
    bases = [part.strip() for part in item["bases"].split(",") if part.strip()]
    interface_context.append({
        "typedef_index": type_index, "type": item["name"],
        "declared_bases_or_interfaces": bases,
        "interface_like_bases": [part for part in bases if part.startswith("I")],
    })

report = {
    "title": "Fusion indirect-call vtable slot and receiver-type mapping",
    "source": "Il2CppDumper dump.cs plus CFG indirect-call and memory-access reports",
    "class_vtable_layout": {
        "vtable_offset": "0x138",
        "virtual_invoke_data_stride": "0x10",
        "slot_offset_formula": "0x138 + slot_index * 0x10",
    },
    "parsed_type_count": len(types),
    "resolved_non_interface_callsite_count": len(rows),
    "slot_and_receiver_type_matches": sum(
        item["resolution_status"] == "slot_and_receiver_type_match_to_dump_method"
        for item in rows
    ),
    "call_sites": rows,
    "relevant_type_interface_context": interface_context,
    "limitations": [
        "Method resolution uses static dump.cs Slot metadata and declared field types.",
        "The actual runtime receiver class, vtable contents, and loaded methodPtr are not observed.",
        "For inherited methods, the report follows the parsed base chain; generic or namespaced ambiguities remain unresolved.",
        "The 14 interface-offset dispatch sites are not assigned interface identities or final targets by this report.",
    ],
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
print(json.dumps({
    "output": str(OUT), "parsed_type_count": len(types),
    "resolved_non_interface_callsite_count": len(rows),
    "slot_and_receiver_type_matches": report["slot_and_receiver_type_matches"],
    "call_sites": rows,
}, ensure_ascii=False, indent=2))
