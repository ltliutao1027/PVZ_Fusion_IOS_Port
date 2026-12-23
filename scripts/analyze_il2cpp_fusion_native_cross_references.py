#!/usr/bin/env python3
"""Recover direct ARM64 BL cross-references between selected IL2CPP methods.

Evidence is derived from Il2CppDumper dump.cs RVA annotations and executable
instructions in the matching libil2cpp.so. Only immediate BL targets are
reported as direct calls; BLR/virtual dispatch is intentionally not inferred.
"""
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

def parse_methods(text):
    methods = []
    owner = ""
    pending_rva = None
    for line_no, line in enumerate(text.splitlines(), 1):
        cls = re.search(r"\b(?:class|struct)\s+(\w+)", line)
        if cls:
            owner = cls.group(1)
        rva = re.search(r"//\s*RVA:\s*0x([0-9a-fA-F]+)", line)
        if rva:
            pending_rva = int(rva.group(1), 16)
            continue
        if pending_rva is not None:
            # Il2CppDumper emits the method declaration immediately after RVA metadata.
            declaration = line.strip()
            if "(" in declaration and ")" in declaration and not declaration.startswith("//"):
                name_match = re.search(r"([~\w]+)\s*\(", declaration)
                if name_match:
                    name = name_match.group(1)
                    methods.append({
                        "owner": owner, "name": name, "rva": pending_rva,
                        "declaration": declaration, "dump_line": line_no,
                    })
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

with BINARY.open("rb") as stream:
    elf = ELFFile(stream)
    if elf.elfclass != 64 or elf["e_machine"] != "EM_AARCH64":
        raise SystemExit(f"Expected AArch64 ELF, got class={elf.elfclass}, machine={elf['e_machine']}")
    loads = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD" and (s["p_flags"] & 1)]
    if not loads:
        raise SystemExit("No executable PT_LOAD segment found")
    image_base = min(int(s["p_vaddr"]) for s in elf.iter_segments() if s["p_type"] == "PT_LOAD")
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = True
    calls = []
    for seg in loads:
        start = int(seg["p_vaddr"])
        data = seg.data()
        for ins in md.disasm(data, start):
            if ins.mnemonic != "bl" or not ins.operands or ins.operands[0].type != ARM64_OP_IMM:
                continue
            calls.append({"callsite_va": ins.address, "target_va": int(ins.operands[0].imm),
                          "instruction": ins.mnemonic + " " + ins.op_str})

# Il2CppDumper RVAs are relative to the ELF image base. Normalize once.
for m in methods:
    m["va"] = image_base + m["rva"]
by_va = {}
for m in selected:
    by_va.setdefault(m["va"], []).append(m)
all_method_starts = sorted(((m["va"], m) for m in methods if m.get("rva") is not None), key=lambda item: item[0])
direct = []
for call in calls:
    targets = by_va.get(call["target_va"], [])
    if not targets:
        continue
    prior = [x for x in all_method_starts if x[0] <= call["callsite_va"]]
    caller = prior[-1][1] if prior else None
    # Caller attribution is bounded; dump ordering does not prove function extent.
    distance = call["callsite_va"] - (caller.get("rva", 0) + image_base) if caller else None
    direct.append({
        **call,
        "target_methods": [{"owner": x["owner"], "name": x["name"], "rva": hex(x["rva"]),
                            "declaration": x["declaration"]} for x in targets],
        "nearest_preceding_dump_method_candidate": (
            {"owner": caller["owner"], "name": caller["name"], "rva": hex(caller["rva"]),
             "declaration": caller["declaration"], "distance_from_start_bytes": distance}
            if caller and distance is not None and distance <= 0x4000 else None
        ),
        "caller_attribution_status": "nearest_preceding_method_heuristic" if caller and distance is not None and distance <= 0x4000 else "unresolved",
    })

report = {
    "title": "IL2CPP fusion native direct-branch cross references",
    "binary": str(BINARY), "metadata_dump": str(DUMP), "architecture": "AArch64",
    "selected_target_method_count": len(selected),
    "selected_target_methods": [{**m, "rva": hex(m["rva"]), "va": hex(m["va"])} for m in selected],
    "direct_bl_to_selected_targets": direct,
    "summary": {
        "selected_target_method_count": len(selected),
        "direct_bl_cross_reference_count": len(direct),
        "cross_references_with_nearest_caller_candidate": sum(x["nearest_preceding_dump_method_candidate"] is not None for x in direct),
        "unique_target_methods_reached": len({(t["owner"], t["name"], t["rva"]) for x in direct for t in x["target_methods"]}),
    },
    "limitations": [
        "Only statically encoded AArch64 BL immediate branches are resolved; BLR, vtable dispatch, delegates, reflection and runtime-generated targets are not resolved.",
        "Nearest preceding dump.cs method RVA is a heuristic caller label, not a verified function boundary or proof that the callsite belongs to that method.",
        "A direct BL to a target RVA is machine-code cross-reference evidence, but does not establish that the path executes in a particular gameplay session.",
        "RVA normalization assumes Il2CppDumper RVAs are relative to the lowest PT_LOAD virtual address; validate against binary layout before interpreting addresses.",
    ],
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"output": str(OUT), "summary": report["summary"]}, ensure_ascii=False, indent=2))
