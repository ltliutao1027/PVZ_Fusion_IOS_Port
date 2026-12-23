#!/usr/bin/env python3
"""Scan bounded ARM64 method windows for direct BL references between fusion methods."""
import json
import re
from pathlib import Path

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64 import ARM64_OP_IMM
from elftools.elf.elffile import ELFFile

DUMP = Path("work/il2cpp-dump/dump.cs")
BINARY = Path("work/il2cpp-input/libil2cpp.so")
OUT = Path("il2cpp-fusion-native-cross-reference-report.json")
TARGETS = {
    "ShowCardFusions", "RefreshFusionList", "ShowFusionDetails",
    "UsesMaterial", "TryUseCard", "OnMix", "OnCreate",
    "OnPlantCreate", "OnPlantDie", "RegisterPlant", "UnregisterPlant",
}
OWNER_HINTS = ("InGameUI", "Card", "PlantFusionRecipes", "Plant", "Board", "PlantEntity")
MAX_METHOD_WINDOW = 0x10000

def parse_methods(text):
    methods, owner, pending_rva = [], "", None
    for line_no, line in enumerate(text.splitlines(), 1):
        cls = re.search(r"\b(?:class|struct)\s+(\w+)", line)
        if cls:
            owner = cls.group(1)
        rva = re.search(r"//\s*RVA:\s*0x([0-9a-fA-F]+)", line)
        if rva:
            pending_rva = int(rva.group(1), 16)
            continue
        if pending_rva is None:
            continue
        declaration = line.strip()
        if "(" in declaration and ")" in declaration and not declaration.startswith("//"):
            match = re.search(r"([~\w]+)\s*\(", declaration)
            if match:
                methods.append({"owner": owner, "name": match.group(1), "rva": pending_rva,
                                "declaration": declaration, "dump_line": line_no})
            pending_rva = None
        elif declaration and not declaration.startswith("//"):
            pending_rva = None
    return methods

if not DUMP.is_file() or not BINARY.is_file():
    raise SystemExit("Required native inputs missing: dump.cs or libil2cpp.so")
methods = parse_methods(DUMP.read_text(encoding="utf-8", errors="replace"))
selected = [m for m in methods if m["name"] in TARGETS and any(h in m["owner"] for h in OWNER_HINTS)]
selected.sort(key=lambda m: m["rva"])
if not selected:
    raise SystemExit("No target fusion/plant methods with RVA annotations found in dump.cs")

direct, scanned = [], []
with BINARY.open("rb") as stream:
    elf = ELFFile(stream)
    if elf.elfclass != 64 or elf["e_machine"] != "EM_AARCH64":
        raise SystemExit(f"Expected AArch64 ELF, got class={elf.elfclass}, machine={elf['e_machine']}")
    segments = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]
    executable = [s for s in segments if s["p_flags"] & 1]
    if not executable:
        raise SystemExit("No executable PT_LOAD segment found")
    image_base = min(int(s["p_vaddr"]) for s in segments)
    all_starts = sorted(set(image_base + m["rva"] for m in methods))
    by_va = {}
    for m in selected:
        m["va"] = image_base + m["rva"]
        by_va.setdefault(m["va"], []).append(m)
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = True
    segment_data = {int(seg["p_vaddr"]): seg.data() for seg in executable}

    # Only inspect the small windows belonging to selected fusion/plant methods.
    # This avoids linear disassembly of the entire 85 MB native library.
    for method in selected:
        va = method["va"]
        segment = next((s for s in executable
                        if int(s["p_vaddr"]) <= va < int(s["p_vaddr"]) + int(s["p_filesz"])), None)
        if segment is None:
            scanned.append({"owner": method["owner"], "name": method["name"],
                            "rva": hex(method["rva"]), "status": "rva_not_in_executable_segment"})
            continue
        seg_va = int(segment["p_vaddr"])
        offset = va - seg_va
        next_starts = [x for x in all_starts if x > va and x < va + MAX_METHOD_WINDOW]
        window = min(next_starts) - va if next_starts else MAX_METHOD_WINDOW
        window = max(4, min(window, MAX_METHOD_WINDOW, int(segment["p_filesz"]) - offset))
        data = segment_data[seg_va][offset:offset + window]
        found = 0
        for ins in md.disasm(data, va):
            if ins.mnemonic == "bl" and ins.operands and ins.operands[0].type == ARM64_OP_IMM:
                target_va = int(ins.operands[0].imm)
                targets = by_va.get(target_va, [])
                if targets:
                    found += 1
                    direct.append({
                        "callsite_va": hex(ins.address), "target_va": hex(target_va),
                        "instruction": ins.mnemonic + " " + ins.op_str,
                        "caller_method_candidate": {
                            "owner": method["owner"], "name": method["name"],
                            "rva": hex(method["rva"]), "declaration": method["declaration"],
                        },
                        "target_methods": [
                            {"owner": x["owner"], "name": x["name"], "rva": hex(x["rva"]),
                             "declaration": x["declaration"]} for x in targets
                        ],
                        "caller_attribution_status": "bounded_dump_rva_method_window",
                    })
        scanned.append({"owner": method["owner"], "name": method["name"],
                        "rva": hex(method["rva"]), "window_bytes": window,
                        "direct_target_calls_found": found, "status": "scanned"})

report = {
    "title": "IL2CPP fusion native direct-branch cross references",
    "binary": str(BINARY), "metadata_dump": str(DUMP), "architecture": "AArch64",
    "analysis_scope": "bounded windows of selected fusion/plant method RVAs; no whole-library linear disassembly",
    "selected_target_method_count": len(selected),
    "selected_target_methods": [{**m, "rva": hex(m["rva"]), "va": hex(m["va"])} for m in selected],
    "scanned_method_windows": scanned,
    "direct_bl_between_selected_methods": direct,
    "summary": {
        "selected_target_method_count": len(selected),
        "scanned_method_window_count": sum(x["status"] == "scanned" for x in scanned),
        "direct_bl_cross_reference_count": len(direct),
        "unique_target_methods_reached": len({(t["owner"], t["name"], t["rva"]) for x in direct for t in x["target_methods"]}),
        "total_scanned_bytes": sum(x.get("window_bytes", 0) for x in scanned),
    },
    "limitations": [
        "Only statically encoded AArch64 BL immediate branches inside selected method windows are resolved; BLR, vtable dispatch, delegates, reflection and runtime-generated targets are not resolved.",
        "Method windows use the next dump.cs RVA as an approximate boundary and are capped at 64 KiB; overlapping or incomplete method metadata can affect attribution.",
        "A direct BL to a selected method RVA is machine-code cross-reference evidence, but does not establish that the path executes in a particular gameplay session.",
        "RVA normalization assumes Il2CppDumper RVAs are relative to the lowest PT_LOAD virtual address.",
        "The scan is intentionally scoped to selected fusion/plant methods and does not claim to enumerate every caller in the binary.",
    ],
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"output": str(OUT), "summary": report["summary"]}, ensure_ascii=False, indent=2))
