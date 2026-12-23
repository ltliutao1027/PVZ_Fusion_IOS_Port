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
    "GetGrid", "get_plants", "GetUnlockedRecipes", "GetRecipes",
    "GetRecipeRoutes", "IsRecipeUnlocked", ".ctor",
}
OWNER_HINTS = ("InGameUI", "Card", "PlantFusionRecipes", "Plant", "Board", "PlantEntity",\n               "DaytimeProgress", "GridSystem", "BoardGrid", "FusionRecipeDisplay", "PlantMixTreeManager")
MAX_FUNCTION_SPAN = 0x20000
MAX_INSTRUCTIONS_PER_METHOD = 20000


def register_aliases(name):
    if name.startswith("x") and name[1:].isdigit():
        return {name, "w" + name[1:]}
    if name.startswith("w") and name[1:].isdigit():
        return {name, "x" + name[1:]}
    return {name}


def backward_register_slice(trace, callsite, initial_register, md, seg_data, seg_va, max_nodes=16):
    """Build a bounded, address-ordered register-definition slice (not path-sensitive)."""
    pending = [(initial_register, callsite, 0)]
    visited = set()
    result = []
    while pending and len(result) < max_nodes:
        wanted, before, depth = pending.pop(0)
        aliases = register_aliases(wanted)
        key = (wanted, before)
        if key in visited:
            continue
        visited.add(key)
        candidates = [item for item in trace if item["address"] < before]
        for item in reversed(candidates):
            off = item["address"] - seg_va
            ins = next(iter(md.disasm(seg_data[off:off + 4], item["address"], count=1)), None)
            if ins is None:
                continue
            try:
                read_ids, write_ids = ins.regs_access()
                reads = sorted({md.reg_name(reg) for reg in read_ids})
                writes = sorted({md.reg_name(reg) for reg in write_ids})
            except Exception:
                reads, writes = [], []
            if aliases.intersection(writes):
                node = {
                    "register": wanted,
                    "depth": depth,
                    "address": item["address_hex"],
                    "instruction": ins.mnemonic + " " + ins.op_str,
                    "registers_read": reads,
                    "registers_written": writes,
                }
                result.append(node)
                for reg in reads:
                    if reg.startswith(("x", "w")) and reg[1:].isdigit():
                        pending.append((reg, item["address"], depth + 1))
                break
    return result


def memory_operands(ins, md):
    """Describe explicit ARM64 memory operands without dereferencing runtime memory."""
    result = []
    for index, operand in enumerate(ins.operands):
        if operand.type != 3:  # ARM64_OP_MEM
            continue
        mem = operand.mem
        result.append({
            "operand_index": index,
            "base_register": md.reg_name(mem.base) if mem.base else None,
            "index_register": md.reg_name(mem.index) if mem.index else None,
            "index_shift": int(getattr(mem, "lshift", 0)),
            "extend": str(getattr(mem, "extend", "")),
            "displacement": int(mem.disp),
            "displacement_hex": hex(int(mem.disp)),
            "operand_access": int(getattr(operand, "access", 0)),
        })
    return result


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

direct, indirect, scanned, method_traces = [], [], [], []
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
                branch_target = None
                if ins.operands and ins.operands[0].type == ARM64_OP_IMM:
                    branch_target = int(ins.operands[0].imm)
                flow_kind = (
                    "conditional_branch" if mnemonic.startswith("b.") or mnemonic in ("cbz", "cbnz", "tbz", "tbnz")
                    else "direct_branch" if mnemonic == "b"
                    else "return" if ins.group(CS_GRP_RET)
                    else "indirect_branch" if mnemonic in ("br", "braa", "brab")
                    else "call" if mnemonic in ("bl", "blr")
                    else "normal"
                )
                try:
                    read_ids, write_ids = ins.regs_access()
                    registers_read = sorted({md.reg_name(reg) for reg in read_ids})
                    registers_written = sorted({md.reg_name(reg) for reg in write_ids})
                except Exception:
                    registers_read, registers_written = [], []
                local_instruction_trace.append({
                    "address": ins.address, "address_hex": hex(ins.address),
                    "mnemonic": ins.mnemonic, "operands": ins.op_str,
                    "branch_target": branch_target, "flow_kind": flow_kind,
                    "registers_read": registers_read, "registers_written": registers_written,
                    "memory_operands": memory_operands(ins, md),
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
            context_rows = []
            for trace_item in nearby[-12:]:
                row = {k: v for k, v in trace_item.items() if k != "address"}
                enriched_memory = []
                for mem in trace_item.get("memory_operands", []):
                    enriched = dict(mem)
                    base_reg = mem.get("base_register")
                    if base_reg:
                        enriched["base_register_definition_slice"] = backward_register_slice(
                            local_instruction_trace, trace_item["address"],
                            base_reg, md, seg_data, seg_va, max_nodes=10
                        )
                    index_reg = mem.get("index_register")
                    if index_reg:
                        enriched["index_register_definition_slice"] = backward_register_slice(
                            local_instruction_trace, trace_item["address"],
                            index_reg, md, seg_data, seg_va, max_nodes=8
                        )
                    enriched_memory.append(enriched)
                row["memory_operands"] = enriched_memory
                context_rows.append(row)
            item["preceding_instruction_context"] = context_rows
            item["memory_operand_provenance_interpretation"] = (
                "bounded address-ordered definitions for memory base/index registers; "
                "may mix CFG paths and does not prove object identity or dereference runtime memory"
            )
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
            item["backward_register_definition_slice"] = backward_register_slice(
                local_instruction_trace, callsite, register, md, seg_data, seg_va
            )
            item["backward_slice_interpretation"] = (
                "bounded address-ordered register-definition candidates; may mix CFG paths and "
                "does not resolve memory contents, virtual slots, or runtime targets"
            )
            item["register_definition_interpretation"] = (
                "nearest decoded write to branch register; not path-sensitive and not a resolved call target"
            )
            item["caller_method_candidate"] = {
                "owner": method["owner"], "name": method["name"],
                "rva": hex(method["rva"]), "declaration": method["declaration"],
            }
            item["caller_attribution_status"] = "bounded_control_flow_reachable_from_method_rva"
            indirect.append(item)

        method_traces.append({
            "owner": method["owner"], "name": method["name"],
            "rva": hex(method["rva"]), "instructions": local_instruction_trace,
        })
        first_instruction = local_instruction_trace[0] if local_instruction_trace else None
        short_scan_kind = "not_short_scan"
        if decoded_count <= 2 and first_instruction:
            short_scan_kind = (
                "direct_branch_thunk_candidate" if first_instruction["mnemonic"].lower() == "b"
                else "return_or_terminal_stub_candidate" if first_instruction["mnemonic"].lower() in ("ret", "br")
                else "short_body_or_boundary_unresolved"
            )
        scanned.append({
            "owner": method["owner"], "name": method["name"],
            "rva": hex(method["rva"]), "decoded_instruction_count": decoded_count,
            "reachable_code_span_bytes": max(0, max_reached - start_va + 4),
            "first_instruction": first_instruction,
            "short_scan_interpretation": short_scan_kind,
            "direct_target_calls_found": len(local_direct),
            "indirect_call_sites_found": len(local_indirect),
            "status": "control_flow_scanned",
        })

report = {
    "title": "IL2CPP fusion native control-flow cross references",
    "binary": str(BINARY), "metadata_dump": str(DUMP), "architecture": "AArch64",
    "analysis_scope": "bounded recursive control-flow traversal from selected fusion UI, card, plant/board lifecycle, grid access, and recipe-provider method RVAs; no whole-library linear disassembly",
    "selected_target_method_count": len(selected),
    "selected_target_methods": [
        {**m, "rva": hex(m["rva"]), "va": hex(m["va"])} for m in selected
    ],
    "scanned_method_windows": scanned,
    "method_instruction_traces": method_traces,
    "direct_bl_between_selected_methods": direct,
    "indirect_call_sites": indirect,
    "short_scan_methods": [
        { "owner": x["owner"], "name": x["name"],
          "decoded_instruction_count": x.get("decoded_instruction_count", 0),
          "first_instruction": x.get("first_instruction"),
          "short_scan_interpretation": x.get("short_scan_interpretation"),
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
        "indirect_sites_with_backward_slice": sum(
            bool(x.get("backward_register_definition_slice")) for x in indirect
        ),
        "backward_slice_definition_node_count": sum(
            len(x.get("backward_register_definition_slice", [])) for x in indirect
        ),
        "unique_target_methods_reached": len({
            (t["owner"], t["name"], t["rva"])
            for x in direct for t in x["target_methods"]
        }),
    },
    "limitations": [
        "Control-flow traversal follows statically decoded direct branches and fall-through paths; indirect branch destinations are recorded but not resolved.",
        "Indirect-call context includes nearby decoded instructions and the nearest local write to the branch register; this is not path-sensitive dataflow and does not resolve the function pointer target.",
        "Backward register slices recursively follow registers read by nearby definitions in address order; they are bounded heuristics, may mix control-flow paths, and do not dereference runtime memory or resolve indirect targets.",
        "Methods decoded at two or fewer instructions are explicitly reported for follow-up; short scans do not establish that the method body is empty or complete.",
        "Method entry RVAs come from Il2CppDumper dump.cs and are normalized against the lowest PT_LOAD virtual address.",
        "Traversal stops at other known method entry RVAs, return instructions, unresolved indirect tail branches, segment bounds, or configured instruction/span limits.",
        "A direct BL reference is static machine-code evidence, not proof that the call executes in a particular gameplay session.",
        "The scan is limited to selected fusion UI/card/plant/board/grid/recipe-provider methods and does not enumerate every caller in the binary.",
    ],
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"output": str(OUT), "summary": report["summary"]}, ensure_ascii=False, indent=2))
