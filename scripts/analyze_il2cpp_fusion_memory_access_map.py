#!/usr/bin/env python3
"""Correlate ARM64 memory operands near fusion indirect calls with IL2CPP field offsets."""
import json
import re
from collections import defaultdict
from pathlib import Path

DUMP = Path("work/il2cpp-dump/dump.cs")
NATIVE = Path("il2cpp-fusion-native-cross-reference-report.json")
OUT = Path("il2cpp-fusion-memory-access-map-report.json")

def load(path):
    if not path.is_file():
        raise SystemExit(f"Required evidence report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))

dump = load if False else None
if not DUMP.is_file():
    raise SystemExit(f"Required IL2CPP dump missing: {DUMP}")
native = json.loads(NATIVE.read_text(encoding="utf-8")) if NATIVE.is_file() else None
if native is None:
    raise SystemExit(f"Required native report missing: {NATIVE}")

lines = DUMP.read_text(encoding="utf-8", errors="replace").splitlines()
type_re = re.compile(r"^\s*(?:(?:public|private|protected|internal|static|abstract|sealed|partial|readonly|\s)+)?(?:class|struct)\s+([^\s:{<]+)")
offset_re = re.compile(r"//\s*0x([0-9a-fA-F]+)\s*$")
fields_by_offset = defaultdict(list)
owner = None
depth = 0
for lineno, raw in enumerate(lines, 1):
    match = type_re.match(raw)
    if match:
        owner = match.group(1)
        depth = raw.count("{") - raw.count("}")
        continue
    if owner is not None:
        off = offset_re.search(raw)
        if off and ";" in raw:
            declaration = re.sub(r"\s*//.*$", "", raw).strip()
            fields_by_offset[int(off.group(1), 16)].append({
                "owner": owner, "field_declaration": declaration,
                "dump_line": lineno, "offset": "0x" + off.group(1).lower(),
            })
        depth += raw.count("{") - raw.count("}")
        if depth <= 0:
            owner = None

call_reports = []
all_accesses = []
for call in native.get("indirect_call_sites", []):
    context = call.get("preceding_instruction_context", []) or []
    accesses = []
    for ins in context:
        for mem in ins.get("memory_operands", []) or []:
            displacement = int(mem.get("displacement", 0))
            row = {
                "instruction_address": ins.get("address_hex"),
                "instruction": (ins.get("mnemonic", "") + " " + ins.get("operands", "")).strip(),
                "base_register": mem.get("base_register"),
                "index_register": mem.get("index_register"),
                "index_shift": mem.get("index_shift", 0),
                "displacement": displacement,
                "displacement_hex": mem.get("displacement_hex", hex(displacement)),
                "matching_dump_fields_at_same_offset": fields_by_offset.get(displacement, []),
                "interpretation": "same numeric offset only; field ownership/object identity is not established",
            }
            accesses.append(row)
            all_accesses.append(row)
    caller = call.get("caller_method_candidate", {})
    call_reports.append({
        "caller": caller,
        "callsite_va": call.get("callsite_va"),
        "indirect_instruction": call.get("instruction"),
        "memory_access_count": len(accesses),
        "memory_accesses": accesses,
    })

offset_summary = []
for offset, matches in sorted(fields_by_offset.items()):
    if any(int(a["displacement"]) == offset for a in all_accesses):
        offset_summary.append({
            "offset": hex(offset), "field_match_count": len(matches),
            "field_candidates": matches[:80],
        })

report = {
    "title": "Fusion indirect-call memory access and IL2CPP field-offset candidates",
    "evidence_sources": [str(NATIVE), str(DUMP)],
    "callsite_count": len(call_reports),
    "memory_access_count": len(all_accesses),
    "memory_accesses_with_same_offset_field_candidates": sum(
        bool(a["matching_dump_fields_at_same_offset"]) for a in all_accesses
    ),
    "distinct_memory_displacements": sorted({a["displacement_hex"] for a in all_accesses}),
    "field_offset_candidate_groups": offset_summary,
    "indirect_call_sites": call_reports,
    "limitations": [
        "Memory operands are decoded from bounded instruction context preceding selected indirect calls.",
        "A matching numeric offset in dump.cs does not prove that the accessed base register points to an instance of that declaring type.",
        "The report does not read process memory, resolve object identities, reconstruct complete runtime layouts, or prove indirect-call targets.",
        "Displacements may be stack slots, static data, object fields, array elements, or other addressing structures.",
        "Field offsets are metadata declarations and may be ambiguous across unrelated types.",
    ],
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({
    "output": str(OUT), "callsite_count": report["callsite_count"],
    "memory_access_count": report["memory_access_count"],
    "matched_access_count": report["memory_accesses_with_same_offset_field_candidates"],
    "distinct_displacements": report["distinct_memory_displacements"],
    "matched_offset_groups": len(offset_summary),
}, ensure_ascii=False, indent=2))
