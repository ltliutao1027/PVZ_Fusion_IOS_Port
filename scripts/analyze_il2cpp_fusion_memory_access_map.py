#!/usr/bin/env python3
"""Correlate fusion indirect-call memory operands with scoped IL2CPP field candidates."""
import json
import re
from collections import defaultdict
from pathlib import Path

DUMP = Path("work/il2cpp-dump/dump.cs")
NATIVE = Path("il2cpp-fusion-native-cross-reference-report.json")
OUT = Path("il2cpp-fusion-memory-access-map-report.json")


def require_json(path):
    if not path.is_file():
        raise SystemExit(f"Required evidence report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


if not DUMP.is_file():
    raise SystemExit(f"Required IL2CPP dump missing: {DUMP}")
native = require_json(NATIVE)
lines = DUMP.read_text(encoding="utf-8", errors="replace").splitlines()

type_re = re.compile(
    r"^\s*(?:(?:public|private|protected|internal|static|abstract|sealed|partial|readonly|\s)+)?"
    r"(?:class|struct)\s+([^\s:{<]+)"
)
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
                "owner": owner,
                "field_declaration": declaration,
                "dump_line": lineno,
                "offset": "0x" + off.group(1).lower(),
            })
        depth += raw.count("{") - raw.count("}")
        if depth <= 0:
            owner = None

call_reports = []
all_accesses = []
for call in native.get("indirect_call_sites", []):
    context = call.get("preceding_instruction_context", []) or []
    caller = call.get("caller_method_candidate", {}) or {}
    caller_owner = caller.get("owner")
    accesses = []
    for ins in context:
        for mem in ins.get("memory_operands", []) or []:
            displacement = int(mem.get("displacement", 0))
            all_offset_candidates = fields_by_offset.get(displacement, [])
            # A zero displacement is usually a base dereference or stack/register
            # addressing, not a useful field-offset discriminator.
            same_owner_candidates = [
                field for field in all_offset_candidates
                if caller_owner and field["owner"] == caller_owner
                and "static " not in field["field_declaration"]
            ] if displacement != 0 else []
            row = {
                "instruction_address": ins.get("address_hex"),
                "instruction": (ins.get("mnemonic", "") + " " + ins.get("operands", "")).strip(),
                "base_register": mem.get("base_register"),
                "index_register": mem.get("index_register"),
                "index_shift": mem.get("index_shift", 0),
                "base_register_definition_slice": mem.get("base_register_definition_slice", []),
                "index_register_definition_slice": mem.get("index_register_definition_slice", []),
                "displacement": displacement,
                "displacement_hex": mem.get("displacement_hex", hex(displacement)),
                "zero_displacement": displacement == 0,
                "same_offset_field_candidate_count": len(all_offset_candidates) if displacement else 0,
                "same_offset_field_candidates": all_offset_candidates[:12] if displacement else [],
                "same_caller_owner_nonstatic_field_candidates": same_owner_candidates,
                "interpretation": (
                    "same caller owner and offset is a stronger static candidate, but base-register "
                    "object identity and runtime field access are not proven"
                    if same_owner_candidates else
                    "numeric offset only; no same-owner nonstatic field candidate established"
                ),
            }
            accesses.append(row)
            all_accesses.append(row)
    call_reports.append({
        "caller": caller,
        "callsite_va": call.get("callsite_va"),
        "indirect_instruction": call.get("instruction"),
        "memory_access_count": len(accesses),
        "memory_accesses": accesses,
    })

nonzero_access_offsets = {
    int(a["displacement"]) for a in all_accesses if int(a["displacement"]) != 0
}
offset_summary = []
for offset in sorted(nonzero_access_offsets):
    matches = fields_by_offset.get(offset, [])
    offset_summary.append({
        "offset": hex(offset),
        "field_match_count": len(matches),
        "field_candidates": matches[:40],
    })

report = {
    "title": "Fusion indirect-call memory access and scoped IL2CPP field candidates",
    "evidence_sources": [str(NATIVE), str(DUMP)],
    "callsite_count": len(call_reports),
    "memory_access_count": len(all_accesses),
    "zero_displacement_access_count": sum(a["zero_displacement"] for a in all_accesses),
    "nonzero_displacement_access_count": sum(not a["zero_displacement"] for a in all_accesses),
    "accesses_with_same_offset_candidates": sum(
        a["same_offset_field_candidate_count"] > 0 for a in all_accesses
    ),
    "accesses_with_same_caller_owner_nonstatic_candidate": sum(
        bool(a["same_caller_owner_nonstatic_field_candidates"]) for a in all_accesses
    ),
    "accesses_with_base_register_definition_slice": sum(
        bool(a["base_register_definition_slice"]) for a in all_accesses
    ),
    "accesses_with_index_register_definition_slice": sum(
        bool(a["index_register_definition_slice"]) for a in all_accesses
    ),
    "distinct_nonzero_memory_displacements": [
        hex(x) for x in sorted(nonzero_access_offsets)
    ],
    "field_offset_candidate_groups": offset_summary,
    "indirect_call_sites": call_reports,
    "limitations": [
        "Memory operands are decoded from bounded instruction context preceding selected indirect calls.",
        "Zero-displacement operands are retained as access evidence but excluded from field-offset matching because they do not discriminate a field offset.",
        "Same-caller-owner, nonstatic field candidates are stronger correlations, not proof that the base register points to that caller type's instance.",
        "Base/index register definition slices are bounded address-ordered heuristics, may mix CFG paths, and do not prove the runtime value or object identity.",
        "Different declaring types may share the same numeric field offset; broad candidates are capped in each access record.",
        "The report does not read process memory, resolve object identities, reconstruct complete runtime layouts, or prove indirect-call targets.",
        "Displacements may refer to object fields, stack slots, static data, array elements, or other addressing structures.",
    ],
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({
    "output": str(OUT),
    "callsite_count": report["callsite_count"],
    "memory_access_count": report["memory_access_count"],
    "zero_displacement_access_count": report["zero_displacement_access_count"],
    "accesses_with_same_offset_candidates": report["accesses_with_same_offset_candidates"],
    "accesses_with_same_caller_owner_nonstatic_candidate": report["accesses_with_same_caller_owner_nonstatic_candidate"],
    "distinct_nonzero_displacements": report["distinct_nonzero_memory_displacements"],
}, ensure_ascii=False, indent=2))
