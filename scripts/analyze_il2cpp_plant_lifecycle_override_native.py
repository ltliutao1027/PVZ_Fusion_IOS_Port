#!/usr/bin/env python3
"""Disassemble Plant lifecycle overrides to distinguish empty stubs from native implementations."""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM, CS_GRP_RET
from elftools.elf.elffile import ELFFile

DUMP = Path("work/il2cpp-dump/dump.cs")
SCRIPT = Path("work/il2cpp-dump/script.json")
BINARY = Path("work/il2cpp-input/libil2cpp.so")
OUT = Path("il2cpp-plant-lifecycle-override-native-report.json")
MAX_BYTES = 0x1000
MAX_INSNS = 160


def parse_override_declarations(lines):
    current_type = None
    found = []
    for i, line in enumerate(lines):
        type_match = re.search(r"\bclass\s+([A-Za-z_][A-Za-z0-9_<>.,]*)", line)
        if type_match:
            current_type = type_match.group(1)
        for method in ("OnCreate", "OnMix"):
            if re.search(r"\boverride\s+void\s+" + method + r"\s*\(", line):
                rva = None
                for prior in reversed(lines[max(0, i - 3):i]):
                    m = re.search(r"//\s*RVA:\s*(0x[0-9A-Fa-f]+)", prior)
                    if m:
                        rva = int(m.group(1), 16)
                        break
                found.append({"type": current_type, "method": method,
                              "declaration": line.strip(), "rva_from_dump": rva})
    return found


def main():
    dump_lines = DUMP.read_text(encoding="utf-8", errors="replace").splitlines()
    declarations = parse_override_declarations(dump_lines)
    script = json.loads(SCRIPT.read_text(encoding="utf-8"))
    method_rows = script.get("ScriptMethod", [])
    by_name = {m.get("Name"): m for m in method_rows if m.get("Name")}
    starts = sorted({int(m["Address"]) for m in method_rows if isinstance(m.get("Address"), int)})

    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = True
    elf = ELFFile(open(BINARY, "rb"))
    load_segments = [seg for seg in elf.iter_segments() if seg["p_type"] == "PT_LOAD"]

    def va_to_offset(va):
        for seg in load_segments:
            start, end = int(seg["p_vaddr"]), int(seg["p_vaddr"] + seg["p_memsz"])
            if start <= va < end:
                delta = va - start
                if delta >= int(seg["p_filesz"]):
                    return None
                return int(seg["p_offset"] + delta)
        return None

    results = []
    for item in declarations:
        name = item["type"] + "$$" + item["method"] if item["type"] else None
        row = by_name.get(name)
        if not row:
            results.append({**item, "script_method_name": name, "status": "script_method_not_found"})
            continue
        va = int(row["Address"])
        offset = va_to_offset(va)
        if offset is None:
            results.append({**item, "script_method_name": name, "address": hex(va),
                            "status": "address_not_in_file_backed_load_segment"})
            continue
        next_start = next((x for x in starts if x > va), None)
        span = min(MAX_BYTES, next_start - va if next_start else MAX_BYTES)
        with BINARY.open("rb") as f:
            f.seek(offset)
            code = f.read(span)
        instructions = []
        stop = "instruction_limit_or_span_end"
        for ins in md.disasm(code, va, count=MAX_INSNS):
            instructions.append({"address": hex(ins.address), "mnemonic": ins.mnemonic,
                                 "operands": ins.op_str})
            if ins.group(CS_GRP_RET):
                stop = "return_instruction"
                break
        if len(instructions) == 1 and instructions[0]["mnemonic"] == "ret":
            classification = "empty_ret_stub"
        elif instructions and stop == "return_instruction":
            classification = "nonempty_native_body"
        else:
            classification = "body_boundary_unresolved"
        results.append({
            **item, "script_method_name": name, "address": hex(va),
            "address_matches_dump_rva": item["rva_from_dump"] == va if item["rva_from_dump"] is not None else None,
            "classification": classification, "stop_reason": stop,
            "instruction_count_to_first_return": len(instructions),
            "instructions": instructions[:40]
        })

    grouped = defaultdict(list)
    for row in results:
        if row.get("classification"):
            key = (row["method"], row["classification"])
            grouped[key].append(row["type"])
    summary = {
        "override_declaration_count": len(declarations),
        "resolved_script_method_count": sum(bool(x.get("classification")) for x in results),
        "empty_ret_stub_count": sum(x.get("classification") == "empty_ret_stub" for x in results),
        "nonempty_native_body_count": sum(x.get("classification") == "nonempty_native_body" for x in results),
        "unresolved_count": sum(bool(x.get("classification") == "body_boundary_unresolved" or x.get("status")) for x in results),
        "method_classification_counts": {
            method: dict(Counter(x.get("classification", x.get("status", "unknown"))
                                 for x in results if x["method"] == method))
            for method in ("OnCreate", "OnMix")
        }
    }
    report = {
        "title": "Plant lifecycle override native implementation inventory",
        "summary": summary,
        "overrides": results,
        "interpretation": [
            "An empty_ret_stub is a one-instruction RET body in the ARM64 image.",
            "A nonempty_native_body is decoded through its first return; this does not by itself establish the gameplay meaning.",
            "The analysis distinguishes base virtual declarations from concrete override machine-code bodies."
        ],
        "limitations": [
            "Static ARM64 disassembly only; no live Unity execution or runtime dispatch was observed.",
            "A body may contain multiple control-flow exits; this bounded scan follows linear instruction order to the first RET.",
            "Only dump.cs declarations explicitly marked override are included."
        ]
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(OUT), "summary": summary}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
