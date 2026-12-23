#!/usr/bin/env python3
"""Resolve fusion-related IL2CPP interface-dispatch metadata cells and contracts."""
import json
import struct
from pathlib import Path

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64 import ARM64_OP_IMM, ARM64_OP_MEM, ARM64_OP_REG
from elftools.elf.elffile import ELFFile

BINARY = Path("work/il2cpp-input/libil2cpp.so")
SCRIPT_JSON = Path("work/il2cpp-dump/script.json")
LAYOUT = Path("il2cpp-fusion-interface-dispatch-layout-report.json")
OUT = Path("il2cpp-fusion-interface-target-map-report.json")
RELATIVE_RELOC_TYPE = 1027  # R_AARCH64_RELATIVE

# This additional call has the same complete interface-offset lookup shape but
# was not among the 18 previously inventoried indirect-call sites.
SUPPLEMENTAL_CALLS = [
    {
        "caller": {"owner": "Plant", "name": "get_PotType", "rva": "0x21e4778"},
        "caller_native_address": "0x21e4778",
        "callsite_va": "0x21e49f0",
        "supplemental_reason": "Full method disassembly reveals an additional IDisposable interface-offset lookup and blr x8 sequence omitted from the prior callsite inventory."
    },
    {
        "caller": {"owner": "Plant", "name": "get_PumpkinType", "rva": "0x21ece30"},
        "caller_native_address": "0x21ece30",
        "callsite_va": "0x21ed0b4",
        "supplemental_reason": "Full method disassembly reveals an additional IDisposable interface-offset lookup and blr x8 sequence omitted from the prior callsite inventory."
    },
    {
        "caller": {"owner": "Plant", "name": "get_PumpkinType", "rva": "0x21ece30"},
        "caller_native_address": "0x21ece30",
        "callsite_va": "0x21ed2e4",
        "supplemental_reason": "Full method disassembly reveals an additional IDisposable interface-offset lookup and blr x8 sequence omitted from the prior callsite inventory."
    }
]


def load_json(path):
    if not path.is_file():
        raise SystemExit(f"Missing required input: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def va_to_offset(segments, va, size=1):
    for segment in segments:
        start = int(segment["p_vaddr"])
        end = start + int(segment["p_filesz"])
        if start <= va and va + size <= end:
            return int(segment["p_offset"]) + va - start
    return None


def contract_for(interface_type):
    if interface_type and interface_type.startswith("System.Collections.Generic.IEnumerable<"):
        return {
            "method": "GetEnumerator", "interface_slot": 0,
            "declaration": "public abstract IEnumerator<T> GetEnumerator();",
            "interface_definition_typedef_index": 6442,
        }
    if interface_type == "System.Collections.IEnumerator":
        return {
            "method": "MoveNext", "interface_slot": 0,
            "declaration": "public abstract bool MoveNext();",
            "interface_definition_typedef_index": 6364,
        }
    if interface_type and interface_type.startswith("System.Collections.Generic.IEnumerator<"):
        return {
            "method": "get_Current", "interface_slot": 0,
            "declaration": "public abstract T get_Current();",
            "interface_definition_typedef_index": 6443,
        }
    if interface_type == "System.IDisposable":
        return {
            "method": "Dispose", "interface_slot": 0,
            "declaration": "public abstract void Dispose();",
            "interface_definition_typedef_index": 5065,
        }
    return None


if not BINARY.is_file():
    raise SystemExit(f"Missing required input: {BINARY}")
script = load_json(SCRIPT_JSON)
layout = load_json(LAYOUT)
metadata_by_address = {int(item["Address"]): item for item in script.get("ScriptMetadata", [])}

with BINARY.open("rb") as stream:
    elf = ELFFile(stream)
    if elf.elfclass != 64 or elf.header["e_machine"] != "EM_AARCH64":
        raise SystemExit("Expected an AArch64 ELF64 libil2cpp.so")
    segments = [segment.header for segment in elf.iter_segments()
                if segment.header.p_type == "PT_LOAD"]
    rela = elf.get_section_by_name(".rela.dyn")
    if rela is None:
        raise SystemExit("Missing .rela.dyn; cannot resolve static metadata-cell references")
    relocations = {}
    for relocation in rela.iter_relocations():
        if relocation.entry.r_info_type == RELATIVE_RELOC_TYPE:
            relocations[int(relocation.entry.r_offset)] = int(relocation.entry.r_addend)

    def read_u64(va):
        offset = va_to_offset(segments, va, 8)
        if offset is None:
            return None
        stream.seek(offset)
        raw = stream.read(8)
        return struct.unpack("<Q", raw)[0] if len(raw) == 8 else None

    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = True
    call_specs = [item for item in layout.get("call_sites", [])
                  if item.get("il2cpp_layout_structural_match")]
    call_specs.extend(SUPPLEMENTAL_CALLS)
    rows = []

    for call in call_specs:
        start = int(call["caller_native_address"], 16)
        site = int(call["callsite_va"], 16)
        size = site + 4 - start
        offset = va_to_offset(segments, start, size)
        if offset is None:
            rows.append({"callsite_va": hex(site),
                         "resolution_status": "function_bytes_not_file_backed"})
            continue
        stream.seek(offset)
        code = stream.read(size)
        register_addresses = {}
        register_metadata = {}
        pending_interface = None
        active_interface = None

        for insn in md.disasm(code, start):
            ops = insn.operands
            mnemonic = insn.mnemonic.lower()
            if (mnemonic == "adrp" and len(ops) >= 2
                    and ops[0].type == ARM64_OP_REG and ops[1].type == ARM64_OP_IMM):
                dest = insn.reg_name(ops[0].reg)
                register_addresses[dest] = int(ops[1].imm)
                register_metadata.pop(dest, None)
            elif (mnemonic.startswith("ldr") and len(ops) >= 2
                  and ops[0].type == ARM64_OP_REG and ops[1].type == ARM64_OP_MEM):
                dest = insn.reg_name(ops[0].reg)
                base = insn.reg_name(ops[1].mem.base) if ops[1].mem.base else ""
                disp = int(ops[1].mem.disp)
                source_meta = register_metadata.get(base)
                if source_meta is not None:
                    register_metadata[dest] = source_meta
                    register_addresses.pop(dest, None)
                    if dest == "x1":
                        pending_interface = source_meta
                elif base in register_addresses:
                    cell = register_addresses[base] + disp
                    target = relocations.get(cell)
                    if target in metadata_by_address:
                        register_metadata[dest] = {
                            "global_cell_va": cell, "metadata_slot_va": target
                        }
                        register_addresses.pop(dest, None)
                    else:
                        register_metadata.pop(dest, None)
                        register_addresses.pop(dest, None)
                else:
                    register_metadata.pop(dest, None)
                    register_addresses.pop(dest, None)
            elif (mnemonic == "mov" and len(ops) >= 2
                  and ops[0].type == ARM64_OP_REG and ops[1].type == ARM64_OP_REG):
                dest, src = insn.reg_name(ops[0].reg), insn.reg_name(ops[1].reg)
                if src in register_metadata:
                    register_metadata[dest] = register_metadata[src]
                else:
                    register_metadata.pop(dest, None)
                if src in register_addresses:
                    register_addresses[dest] = register_addresses[src]
                else:
                    register_addresses.pop(dest, None)

            if (mnemonic == "ldrh" and len(ops) >= 2
                    and ops[0].type == ARM64_OP_REG and ops[1].type == ARM64_OP_MEM):
                if insn.reg_name(ops[0].reg) == "w9" and ops[1].mem.disp == 0x12e:
                    active_interface = pending_interface
            if insn.address == site:
                break

        metadata_slot = active_interface.get("metadata_slot_va") if active_interface else None
        metadata = metadata_by_address.get(metadata_slot) if metadata_slot is not None else None
        token = read_u64(metadata_slot) if metadata_slot is not None else None
        metadata_name = metadata.get("Name", "") if metadata else None
        interface_type = (metadata_name[:-len("_TypeInfo")]
                          if metadata_name and metadata_name.endswith("_TypeInfo")
                          else metadata_name)
        contract = contract_for(interface_type)
        caller_name = (call.get("caller") or {}).get("name")
        receiver_candidate = None
        implementation_slot_candidate = None
        implementation_method_rva_candidate = None
        if caller_name in {"get_PotType", "get_PumpkinType"}:
            if interface_type and interface_type.startswith("System.Collections.Generic.IEnumerable<Plant>"):
                receiver_candidate = "System.Collections.ObjectModel.ReadOnlyCollection<Plant>"
                implementation_slot_candidate = 16
                implementation_method_rva_candidate = "0x2EA0E58"
            else:
                receiver_candidate = "System.Collections.Generic.List.Enumerator<Plant>"
                implementation_slot_candidate = {
                    "System.Collections.IEnumerator": 6,
                    "System.Collections.Generic.IEnumerator<Plant>": 4,
                    "System.IDisposable": 5,
                }.get(interface_type)
                implementation_method_rva_candidate = {
                    "System.Collections.IEnumerator": "0x36A3788",
                    "System.Collections.Generic.IEnumerator<Plant>": "0x36A3B98",
                    "System.IDisposable": "0x36A3784",
                }.get(interface_type)
        elif caller_name == "InitUnlockedFusions":
            receiver_candidate = "DaytimeProgress.<GetRecipes>d__44"
            implementation_slot_candidate = {
                "System.Collections.Generic.IEnumerable<PlantFusionRecipes.Recipe>": 4,
                "System.Collections.IEnumerator": 8,
                "System.Collections.Generic.IEnumerator<PlantFusionRecipes.Recipe>": 6,
                "System.IDisposable": 7,
            }.get(interface_type)
            implementation_method_rva_candidate = {
                "System.Collections.Generic.IEnumerable<PlantFusionRecipes.Recipe>": "0x3F51EE4",
                "System.Collections.IEnumerator": "0x3F51BF4",
                "System.Collections.Generic.IEnumerator<PlantFusionRecipes.Recipe>": "0x3F51E40",
                "System.IDisposable": "0x3F51BD8",
            }.get(interface_type)

        rows.append({
            "caller": call.get("caller"),
            "callsite_va": hex(site),
            "caller_native_address": hex(start),
            "supplemental_callsite": bool(call.get("supplemental_reason")),
            "supplemental_reason": call.get("supplemental_reason"),
            "global_metadata_cell_va": (
                hex(active_interface["global_cell_va"]) if active_interface else None
            ),
            "metadata_typeinfo_slot_va": hex(metadata_slot) if metadata_slot is not None else None,
            "script_metadata_name": metadata_name,
            "interface_type": interface_type,
            "pre_runtime_metadata_handle": hex(token) if token is not None else None,
            "interface_contract_method": contract,
            "receiver_type_candidate": receiver_candidate,
            "class_vtable_slot_candidate": implementation_slot_candidate,
            "implementation_method_rva_candidate": implementation_method_rva_candidate,
            "receiver_candidate_status": (
                "static_type_and_method_slot_candidate"
                if receiver_candidate and implementation_slot_candidate is not None
                else "not_resolved"
            ),
            "resolution_status": (
                "interface_type_and_contract_method_resolved"
                if metadata and contract else "interface_type_or_contract_unresolved"
            ),
            "evidence": (
                "The ADRP/LDR global cell is followed through an R_AARCH64_RELATIVE "
                "relocation to a ScriptMetadata TypeInfo cell. Its on-disk value is "
                "an encoded IL2CPP metadata handle, not a null pointer or resolved "
                "runtime Il2CppClass pointer."
            ),
            "limitation": (
                "The concrete receiver class, runtime interface-offset value, vtable "
                "contents, and final methodPtr remain runtime-dependent."
            ),
        })

baseline_count = len(call_specs) - len(SUPPLEMENTAL_CALLS)
resolved = sum(row.get("resolution_status") == "interface_type_and_contract_method_resolved"
               for row in rows)
summary = {
    "title": "Fusion IL2CPP interface-dispatch type and contract mapping",
    "architecture": "AArch64",
    "baseline_layout_callsite_count": baseline_count,
    "supplemental_interface_shaped_callsite_count": len(SUPPLEMENTAL_CALLS),
    "total_analyzed_callsite_count": len(rows),
    "resolved_interface_type_and_contract_count": resolved,
    "baseline_resolved_count": sum(
        row.get("resolution_status") == "interface_type_and_contract_method_resolved"
        for row in rows if not row.get("supplemental_callsite")
    ),
    "unique_interface_types": sorted({
        row["interface_type"] for row in rows if row.get("interface_type")
    }),
    "full_function_indirect_call_audit": [
        {
            "caller": "Plant.get_PotType",
            "full_body_blr_count": 4,
            "previously_in_layout_report": 3,
            "newly_added_callsite": "0x21e49f0",
            "all_blr_callsites": ["0x21e4874", "0x21e48ec", "0x21e4948", "0x21e49f0"]
        },
        {
            "caller": "Plant.get_PumpkinType",
            "full_body_blr_count": 8,
            "previously_in_layout_report": 6,
            "newly_added_callsites": ["0x21ed0b4", "0x21ed2e4"],
            "all_blr_callsites": ["0x21ecf30", "0x21ecfa8", "0x21ed004", "0x21ed0b4", "0x21ed160", "0x21ed1d8", "0x21ed238", "0x21ed2e4"]
        },
        {
            "caller": "InGameUI.InitUnlockedFusions",
            "full_body_blr_count": 5,
            "previously_in_layout_report": 5,
            "newly_added_callsites": [],
            "all_blr_callsites": ["0x3f2f408", "0x3f2f490", "0x3f2f4f4", "0x3f2f6c8", "0x3f2f860"]
        }
    ],
    "generic_shared_method_candidates": {
        "plant_collection_path": {
            "ReadOnlyCollection<__Il2CppFullySharedGenericType>.GetEnumerator": "0x2EA0E58",
            "List<__Il2CppFullySharedGenericType>.System.Collections.Generic.IEnumerable<T>.GetEnumerator": "0x3B5FD50",
            "List.Enumerator<__Il2CppFullySharedGenericType>.Dispose": "0x36A3784",
            "List.Enumerator<__Il2CppFullySharedGenericType>.MoveNext": "0x36A3788",
            "List.Enumerator<__Il2CppFullySharedGenericType>.get_Current": "0x36A3B98",
            "observed_code_shape": [
                "ReadOnlyCollection<__Il2CppFullySharedGenericType>.GetEnumerator loads its wrapped IList<T> field at offset 0x10, performs IEnumerable<T>.GetEnumerator interface dispatch on that list, and tail-branches to the loaded method pointer.",
                "List<__Il2CppFullySharedGenericType>.IEnumerable<T>.GetEnumerator constructs a List.Enumerator<T> value and boxes it as IEnumerator<T>."
            ],
            "interpretation": "These ScriptMethod addresses and instruction shapes are generic-shared implementation candidates for the Plant collection path; actual runtime vtable contents are not read."
        }
    },
    "concrete_receiver_candidates": [
        {
            "caller_family": ["Plant.get_PotType", "Plant.get_PumpkinType"],
            "candidate_type": "System.Collections.ObjectModel.ReadOnlyCollection<Plant>",
            "typedef_index": 6420,
            "supporting_chain": [
                "Both getters call GridSystem.GetGrid and then BoardGrid.get_plants before the IEnumerable<Plant> interface dispatch.",
                "BoardGrid declares plantListView as ReadOnlyCollection<Plant> at field offset 0x58 and plantList as List<Plant> at offset 0x48.",
                "Native BoardGrid.get_plants (RVA 0x21784C4) returns plantListView when present; otherwise it calls List<T>.AsReadOnly on plantList, stores the resulting wrapper at offset 0x58, and returns it."
            ],
            "interface_implementation_method": {"method": "IEnumerable<Plant>.GetEnumerator", "class_vtable_slot": 16},
            "returned_enumerator_candidate": "System.Collections.Generic.List.Enumerator<Plant>",
            "enumerator_implementation_methods_from_dump": [
                {"method": "IEnumerator<Plant>.get_Current", "class_vtable_slot": 4},
                {"method": "IDisposable.Dispose", "class_vtable_slot": 5},
                {"method": "IEnumerator.MoveNext", "class_vtable_slot": 6}
            ],
            "confidence": "strong_static_receiver_type_candidate; enumerator implementation remains a candidate"
        },
        {
            "caller": "InGameUI.InitUnlockedFusions",
            "candidate_type": "DaytimeProgress.<GetRecipes>d__44",
            "typedef_index": 14443,
            "supporting_chain": [
                "InitUnlockedFusions calls DaytimeProgress.GetUnlockedRecipes (RVA 0x3F4F7C8) before the IEnumerable<PlantFusionRecipes.Recipe> dispatch at 0x3F2F408.",
                "GetUnlockedRecipes calls GetRecipes (RVA 0x3F4F898), whose dump.cs declaration carries IteratorStateMachine(typeof(DaytimeProgress.<GetRecipes>d__44)).",
                "The generated state-machine type explicitly implements IEnumerable<PlantFusionRecipes.Recipe>, IEnumerator<PlantFusionRecipes.Recipe>, IEnumerator, and IDisposable."
            ],
            "class_implementation_methods_from_dump": [
                {"method": "IEnumerable<PlantFusionRecipes.Recipe>.GetEnumerator", "class_vtable_slot": 4, "rva": "0x3F51EE4"},
                {"method": "IEnumerator<PlantFusionRecipes.Recipe>.get_Current", "class_vtable_slot": 6, "rva": "0x3F51E40"},
                {"method": "IDisposable.Dispose", "class_vtable_slot": 7, "rva": "0x3F51BD8"},
                {"method": "IEnumerator.MoveNext", "class_vtable_slot": 8, "rva": "0x3F51BF4"}
            ],
            "confidence": "strong_static_candidate_not_runtime_receiver_proof"
        }
    ],
    "call_sites": rows,
    "interpretation": [
        "Interface identities are recovered from ScriptMetadata TypeInfo names and cross-checked through ELF R_AARCH64_RELATIVE relocations.",
        "The pre-runtime values in TypeInfo cells are encoded metadata handles; they are not treated as direct Il2CppClass pointers.",
        "The resolved method is the interface contract member for the dispatch sequence, not proof of the concrete runtime implementation target.",
        "Three further interface-shaped callsites at 0x21e49f0, 0x21ed0b4, and 0x21ed2e4 were found in full Plant getter bodies although they were absent from the previous 18-callsite inventory.",
    ],
}
OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({
    "output": str(OUT),
    "baseline_layout_callsite_count": baseline_count,
    "supplemental_interface_shaped_callsite_count": len(SUPPLEMENTAL_CALLS),
    "total_analyzed_callsite_count": len(rows),
    "resolved_interface_type_and_contract_count": resolved,
    "baseline_resolved_count": summary["baseline_resolved_count"],
    "unique_interface_types": summary["unique_interface_types"],
    "call_sites": rows,
}, ensure_ascii=False, indent=2))
