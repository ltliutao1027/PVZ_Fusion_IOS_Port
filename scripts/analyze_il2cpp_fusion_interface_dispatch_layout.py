#!/usr/bin/env python3
"""Verify IL2CPP interface-dispatch layout against fusion native callsites."""
import ctypes
import json
from pathlib import Path

SCRIPT = Path("work/il2cpp-dump/script.json")
HEADER = Path("work/il2cpp-dump/il2cpp.h")
SHAPES = Path("il2cpp-fusion-indirect-dispatch-shapes-report.json")
OUT = Path("il2cpp-fusion-interface-dispatch-layout-report.json")


def load(path):
    if not path.is_file():
        raise SystemExit(f"Required input missing: {path}")
    if path.suffix == ".json":
        return json.loads(path.read_text(encoding="utf-8"))
    return path.read_text(encoding="utf-8", errors="replace")


class Il2CppType(ctypes.Structure):
    _fields_ = [("data", ctypes.c_void_p), ("bits", ctypes.c_uint32)]


class InterfaceOffsetPair(ctypes.Structure):
    _fields_ = [("interfaceType", ctypes.c_void_p), ("offset", ctypes.c_int32)]


class Il2CppClass1(ctypes.Structure):
    _fields_ = [
        ("image", ctypes.c_void_p), ("gc_desc", ctypes.c_void_p),
        ("name", ctypes.c_void_p), ("namespaze", ctypes.c_void_p),
        ("byval_arg", Il2CppType), ("this_arg", Il2CppType),
        ("element_class", ctypes.c_void_p), ("castClass", ctypes.c_void_p),
        ("declaringType", ctypes.c_void_p), ("parent", ctypes.c_void_p),
        ("generic_class", ctypes.c_void_p), ("typeMetadataHandle", ctypes.c_void_p),
        ("interopData", ctypes.c_void_p), ("klass", ctypes.c_void_p),
        ("fields", ctypes.c_void_p), ("events", ctypes.c_void_p),
        ("properties", ctypes.c_void_p), ("methods", ctypes.c_void_p),
        ("nestedTypes", ctypes.c_void_p), ("implementedInterfaces", ctypes.c_void_p),
        ("interfaceOffsets", ctypes.c_void_p),
    ]


class Il2CppClass2(ctypes.Structure):
    _fields_ = [
        ("typeHierarchy", ctypes.c_void_p), ("unity_user_data", ctypes.c_void_p),
        ("initializationExceptionGCHandle", ctypes.c_uint32),
        ("cctor_started", ctypes.c_uint32), ("cctor_finished", ctypes.c_uint32),
        ("cctor_thread", ctypes.c_size_t), ("genericContainerHandle", ctypes.c_void_p),
        ("instance_size", ctypes.c_uint32), ("actualSize", ctypes.c_uint32),
        ("element_size", ctypes.c_uint32), ("native_size", ctypes.c_int32),
        ("static_fields_size", ctypes.c_uint32), ("thread_static_fields_size", ctypes.c_uint32),
        ("thread_static_fields_offset", ctypes.c_int32), ("flags", ctypes.c_uint32),
        ("token", ctypes.c_uint32), ("method_count", ctypes.c_uint16),
        ("property_count", ctypes.c_uint16), ("field_count", ctypes.c_uint16),
        ("event_count", ctypes.c_uint16), ("nested_type_count", ctypes.c_uint16),
        ("vtable_count", ctypes.c_uint16), ("interfaces_count", ctypes.c_uint16),
        ("interface_offsets_count", ctypes.c_uint16), ("typeHierarchyDepth", ctypes.c_uint8),
        ("genericRecursionDepth", ctypes.c_uint8), ("rank", ctypes.c_uint8),
        ("minimumAlignment", ctypes.c_uint8), ("naturalAligment", ctypes.c_uint8),
        ("packingSize", ctypes.c_uint8), ("bitflags1", ctypes.c_uint8),
        ("bitflags2", ctypes.c_uint8),
    ]


class VirtualInvokeData(ctypes.Structure):
    _fields_ = [("methodPtr", ctypes.c_void_p), ("method", ctypes.c_void_p)]


script = load(SCRIPT)
header = load(HEADER)
shapes = load(SHAPES)
required_header_tokens = [
    "struct VirtualInvokeData", "Il2CppMethodPointer methodPtr;",
    "const MethodInfo* method;", "struct Il2CppRuntimeInterfaceOffsetPair",
    "Il2CppRuntimeInterfaceOffsetPair* interfaceOffsets;",
    "VirtualInvokeData vtable[255];",
]
header_checks = {token: token in header for token in required_header_tokens}
interface_offset = Il2CppClass1.interfaceOffsets.offset
vtable_offset = ctypes.sizeof(Il2CppClass1) + 2 * ctypes.sizeof(ctypes.c_void_p) + ctypes.sizeof(Il2CppClass2)
layout = {
    "pointer_size": ctypes.sizeof(ctypes.c_void_p),
    "il2cpp_type_size": ctypes.sizeof(Il2CppType),
    "il2cpp_class_1_size": ctypes.sizeof(Il2CppClass1),
    "il2cpp_class_1_interfaceOffsets_offset": interface_offset,
    "il2cpp_class_2_size": ctypes.sizeof(Il2CppClass2),
    "il2cpp_class_vtable_offset": vtable_offset,
    "runtime_interface_offset_pair_size": ctypes.sizeof(InterfaceOffsetPair),
    "virtual_invoke_data_size": ctypes.sizeof(VirtualInvokeData),
    "virtual_invoke_data_methodPtr_offset": VirtualInvokeData.methodPtr.offset,
    "virtual_invoke_data_method_offset": VirtualInvokeData.method.offset,
}
layout_matches_instruction_offsets = (
    interface_offset == 0xB0 and vtable_offset == 0x138
    and ctypes.sizeof(InterfaceOffsetPair) == 0x10
    and ctypes.sizeof(VirtualInvokeData) == 0x10
)

methods_by_address = {int(x["Address"]): x for x in script.get("ScriptMethod", [])}
rows = []
for item in shapes.get("indirect_call_sites", []):
    caller = item.get("caller", {})
    address = int(caller.get("rva", "0"), 16)
    method = methods_by_address.get(address)
    window = item.get("supporting_instruction_window", [])
    text = set(window)
    pattern_checks = {
        "load_interface_offsets_at_0xb0": "ldr x10, [x8, #0xb0]" in text,
        "advance_interface_offset_pair_by_0x10": "add x10, x10, #0x10" in text,
        "load_interface_slot_offset": "ldrsw x9, [x10]" in text,
        "scale_slot_by_16": "add x8, x8, x9, lsl #4" in text,
        "address_vtable_at_0x138": "add x0, x8, #0x138" in text,
        "load_method_pointer_and_methodinfo_pair": "ldp x8, x1, [x0]" in text,
        "indirect_call": item.get("indirect_instruction") == "blr x8",
    }
    structural_match = layout_matches_instruction_offsets and all(pattern_checks.values())
    rows.append({
        "caller": caller,
        "caller_native_address": hex(address),
        "script_method_mapping": method,
        "script_method_address_exact_match": bool(method and method.get("Address") == address),
        "callsite_va": item.get("callsite_va"),
        "dispatch_shape_from_prior_report": item.get("dispatch_shape"),
        "interface_dispatch_instruction_checks": pattern_checks,
        "il2cpp_layout_structural_match": structural_match,
        "evidence_interpretation": (
            "strong_static_match_to_IL2CPP_interface_offset_lookup_and_VirtualInvokeData_vtable_call"
            if structural_match else "partial_or_unmatched_static_pattern"
        ),
    })

report = {
    "title": "IL2CPP interface dispatch layout verification for fusion callsites",
    "architecture": "AArch64",
    "il2cpp_header_tokens": header_checks,
    "computed_il2cpp_layout": layout,
    "layout_matches_instruction_offsets": layout_matches_instruction_offsets,
    "callsite_count": len(rows),
    "exact_script_method_address_matches": sum(x["script_method_address_exact_match"] for x in rows),
    "strong_interface_dispatch_structural_matches": sum(x["il2cpp_layout_structural_match"] for x in rows),
    "partial_or_unmatched_sites": sum(not x["il2cpp_layout_structural_match"] for x in rows),
    "call_sites": rows,
    "limitations": [
        "The report verifies static structure and instruction-offset agreement; it does not read runtime object memory.",
        "The selected interface type, runtime interface offset value, vtable slot contents, and final method pointer are not resolved.",
        "A statically present dispatch path does not prove that gameplay executes it in a particular session.",
    ],
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({
    "output": str(OUT), "layout": layout,
    "callsite_count": len(rows),
    "exact_script_method_address_matches": report["exact_script_method_address_matches"],
    "strong_interface_dispatch_structural_matches": report["strong_interface_dispatch_structural_matches"],
    "partial_or_unmatched_sites": report["partial_or_unmatched_sites"],
}, ensure_ascii=False, indent=2))
