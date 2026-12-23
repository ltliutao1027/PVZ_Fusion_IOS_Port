#!/usr/bin/env python3
"""Recover fusion-related native references by bounded control-flow traversal."""
import json
import re
from collections import deque
from pathlib import Path

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM, CS_GRP_RET
from capstone.arm64 import ARM64_OP_IMM
from elftools.elf.elffile import ELFFile

DUMP = Path("work/il2cpp-dump/dump.cs")
BINARY = Path("work/il2cpp-input/libil2cpp.so")
OUT = Path("il2cpp-fusion-native-cross-reference-report.json")

# Include fusion UI, card factories, recipe matching, and plant/board lifecycle.
TARGETS = {
    "OnCardUsedInConveyBelt", "CreateCardOnConveyBelt", "CreateCard",
    "CreateCardInSeedChooser", "MoveCardToSeedBank", "MoveCardToSeedChooser",
    "InitUnlockedFusions", "ShowCardFusions", "RefreshFusionList",
    "ShowFusionDetails", "HideFusionDetails", "UsesMaterial", "TryUseCard",
    "OnMix", "OnCreate", "OnPlantCreate", "OnPlantDie", "RegisterPlant",
    "UnregisterPlant", "get_PreviewType", "get_PotType", "get_PumpkinType",
    ".ctor",
}
OWNER_HINTS = ("InGameUI", "Card", "PlantFusionRecipes", "Plant", "Board", "PlantEntity")
MAX_FUNCTION_SPAN = 0x20000
MAX_INSTRUCTIONS_PER_METHOD = 20000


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
            match = re.search(r"([~\w.<>]+)\s*\(", declaration)
            if match:
                methods.append({
                    "owner": owner, "name": match.group(1), "rva": pending_rva,
                    "declaration": declaration, "dump_line": line_no,
                })
            pending_rva = None
        elif declaration and not declaration.startswith("//"):
            pending_rva = None
    return methods


if not DUMP.is_file() or not BINARY.is_file():
    raise SystemExit("Required native inputs missing: dump.cs or libil2cpp.so")

methods = parse_methods(DUMP.read_text(encoding="utf-8", errors="replace"))
selected = [
    m for m in methods
    if m["name"] in TARGETS and any(h in m["owner"] for h in OWNER_HINTS)
    and (m["name"] != ".ctor" or m["owner"] == "PlantFusionRecipes")
]
selected.sort(key=lambda m: (m["rva"], m["owner"], m["name"]))
if not selected:
    raise SystemExit("No target fusion/plant methods with RVA annotations found in dump.cs")

direct, indirect, scanned = [], [], []
with BINARY.open("rb") as stream:
    elf = ELFFile(stream)
    if elf.elfclass != 64 or elf["e_machine"] != "EM_AARCH64":
        raise SystemExit(f"Expected AArch64 ELF, got class={elf.elfclass}, machine={elf['e_machine']}")
    segments = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]
    executable = [s for s in segments if s["p_flags"] & 1]
    if not executable:
        raise SystemExit("No executable PT_LOAD segment found")

    image_base = min(int(s["p_vaddr"]) for s in segments)
    for method in selected:
        method["va"] = image_base + method["rva"]
    by_va = {}
    for method in selected:
        by_va.setdefault(method["va"], []).append(method)
    known_method_starts = {image_base + m["rva"] for m in methods}

    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = True
    segment_data = {int(seg["p_vaddr"]): seg.data() for seg in executable}

    for method in selected:
        start_va = method["va"]
        segment = next((
            s for s in executable
            if int(s["p_vaddr"]) <= start_va < int(s["p_vaddr"]) + int(s["p_filesz"])
        ), None)
        if segment is None:
            scanned.append({
                "owner": method["owner"], "name": method["name"],
                "rva": hex(method["rva"]), "status": "rva_not_in_executable_segment",
            })
            continue

        seg_va = int(segment["p_vaddr"])
        seg_data = segment_data[seg_va]
        seg_end = seg_va + int(segment["p_filesz"])
        hard_end = min(seg_end, start_va + MAX_FUNCTION_SPAN)
        pending = deque([start_va])
        visited = set()
        local_direct, local_indirect = [], []
        local_instruction_trace = []
        decoded_count = 0
        max_reached = start_va

        while pending and decoded_count < MAX_INSTRUCTIONS_PER_METHOD:
            pc = pending.popleft()
            while start_va <= pc < hard_end and pc not in visited:
                # A different metadata method entry is a conservative boundary.
                if pc != start_va and pc in known_method_starts:
                    break
                offset = pc - seg_va
                insns = list(md.disasm(seg_data[offset:offset + 4], pc, count=1))
                if not insns:
                    break
                ins = insns[0]
                visited.add(pc)
                decoded_count += 1
                max_reached = max(max_reached, pc)
                next_pc = ins.address + ins.size
                mnemonic = ins.mnemonic.lower()
                local_instruction_trace.append({
                    "address": ins.address, "address_hex": hex(ins.address),
                    "mnemonic": ins.mnemonic, "operands": ins.op_str,
                })
                immediate = None
                if ins.operands and ins.operands[0].type == ARM64_OP_IMM:
                    immediate = int(ins.operands[0].imm)

                if mnemonic == "bl" and immediate is not None:
                    targets = by_va.get(immediate, [])
                    if targets:
                        local_direct.append({
                            "callsite_va": hex(ins.address), "target_va": hex(immediate),
                            "instruction": ins.mnemonic + " " + ins.op_str,
                            "target_methods": [
                                {"owner": t["owner"], "name": t["name"], "rva": hex(t["rva"]),
                                 "declaration": t["declaration"]} for t in targets
                            ],
                        })
                    pc = next_pc
                    continue

                if mnemonic == "blr":
                    local_indirect.append({
                        "callsite_va": hex(ins.address),
                        "instruction": ins.mnemonic + " " + ins.op_str,
                        "kind": "indirect_call_register_target",
                        "register": ins.op_str.strip(),
                    })
                    pc = next_pc
                    continue

                if mnemonic in ("br", "braa", "brab"):
                    local_indirect.append({
                        "callsite_va": hex(ins.address),
                        "instruction": ins.mnemonic + " " + ins.op_str,
                        "kind": "indirect_tail_branch_register_target",
                        "register": ins.op_str.strip(),
                    })
                    break

                if ins.group(CS_GRP_RET):
                    break

                # Direct unconditional B follows only its target. Conditional
                # branches follow both target and fall-through paths.
                if mnemonic == "b" and immediate is not None:
                    pending.append(immediate)
                    break
                if (mnemonic.startswith("b.") or mnemonic in
                        ("cbz", "cbnz", "tbz", "tbnz")) and immediate is not None:
                    pending.append(immediate)
                    pc = next_pc
                    continue

                pc = next_pc

        for item in local_direct:
            item["caller_method_candidate"] = {
                "owner": method["owner"], "name": method["name"],
                "rva": hex(method["rva"]), "declaration": method["declaration"],
            }
            item["caller_attribution_status"] = "bounded_control_flow_reachable_from_method_rva"
            direct.append(item)
        for item in local_indirect:
            callsite = int(item["callsite_va"], 16)
            register = item["register"].strip()
            nearby = [x for x in local_instruction_trace
                      if callsite - 0x60 <= x["address"] < callsite]
            item["preceding_instruction_context"] = [
                {k: v for k, v in x.items() if k != "address"}
                for x in nearby[-12:]
            ]
            # Find the nearest decoded instruction that writes the branch register.
            # This is a local clue only; it is not full path-sensitive dataflow.
            definition = None
            for trace_item in reversed(nearby):
                ins_obj = next((obj for obj in md.disasm(
                    seg_data[trace_item["address"] - seg_va:
                             trace_item["address"] - seg_va + 4],
                    trace_item["address"], count=1)), None)
                if ins_obj is None:
                    continue
                try:
                    _, written = ins_obj.regs_access()
                    written_names = {md.reg_name(reg) for reg in written}
                except Exception:
                    written_names = set()
                if register in written_names or register.replace("x", "w", 1) in written_names:
                    definition = {
                        "address": trace_item["address_hex"],
                        "instruction": trace_item["mnemonic"] + " " + trace_item["operands"],
                        "written_registers": sorted(written_names),
                    }
                    break
            item["nearest_register_definition_candidate"] = definition
            item["register_definition_interpretation"] = (
                "nearest decoded write to branch register; not path-sensitive and not a resolved call target"
            )
            item["caller_method_candidate"] = {
                "owner": method["owner"], "name": method["name"],
                "rva": hex(method["rva"]), "declaration": method["declaration"],
            }
            item["caller_attribution_status"] = "bounded_control_flow_reachable_from_method_rva"
            indirect.append(item)

        scanned.append({
            "owner": method["owner"], "name": method["name"],
            "rva": hex(method["rva"]), "decoded_instruction_count": decoded_count,
            "reachable_code_span_bytes": max(0, max_reached - start_va + 4),
            "direct_target_calls_found": len(local_direct),
            "indirect_call_sites_found": len(local_indirect),
            "status": "control_flow_scanned",
        })

report = {
    "title": "IL2CPP fusion native control-flow cross references",
    "binary": str(BINARY), "metadata_dump": str(DUMP), "architecture": "AArch64",
    "analysis_scope": "bounded recursive control-flow traversal from selected method RVAs; no whole-library linear disassembly",
    "selected_target_method_count": len(selected),
    "selected_target_methods": [
        {**m, "rva": hex(m["rva"]), "va": hex(m["va"])} for m in selected
    ],
    "scanned_method_windows": scanned,
    "direct_bl_between_selected_methods": direct,
    "indirect_call_sites": indirect,
    "short_scan_methods": [
        { "owner": x["owner"], "name": x["name"],
          "decoded_instruction_count": x.get("decoded_instruction_count", 0),
          "rva": x["rva"] }
        for x in scanned
        if x.get("status") == "control_flow_scanned"
        and x.get("decoded_instruction_count", 0) <= 2
    ],
    "summary": {
        "selected_target_method_count": len(selected),
        "control_flow_scanned_method_count": sum(
            x["status"] == "control_flow_scanned" for x in scanned
        ),
        "decoded_instruction_count": sum(x.get("decoded_instruction_count", 0) for x in scanned),
        "direct_bl_cross_reference_count": len(direct),
        "indirect_call_site_count": len(indirect),
        "short_scan_method_count": sum(
            x.get("status") == "control_flow_scanned"
            and x.get("decoded_instruction_count", 0) <= 2 for x in scanned
        ),
        "indirect_sites_with_nearest_register_definition": sum(
            bool(x.get("nearest_register_definition_candidate")) for x in indirect
        ),
        "unique_target_methods_reached": len({
            (t["owner"], t["name"], t["rva"])
            for x in direct for t in x["target_methods"]
        }),
    },
    "limitations": [
        "Control-flow traversal follows statically decoded direct branches and fall-through paths; indirect branch destinations are recorded but not resolved.",
        "Indirect-call context includes nearby decoded instructions and the nearest local write to the branch register; this is not path-sensitive dataflow and does not resolve the function pointer target.",
        "Methods decoded at two or fewer instructions are explicitly reported for follow-up; short scans do not establish that the method body is empty or complete.",
        "Method entry RVAs come from Il2CppDumper dump.cs and are normalized against the lowest PT_LOAD virtual address.",
        "Traversal stops at other known method entry RVAs, return instructions, unresolved indirect tail branches, segment bounds, or configured instruction/span limits.",
        "A direct BL reference is static machine-code evidence, not proof that the call executes in a particular gameplay session.",
        "The scan is limited to selected fusion/card/plant/board methods and does not enumerate every caller in the binary.",
    ],
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"output": str(OUT), "summary": report["summary"]}, ensure_ascii=False, indent=2))
