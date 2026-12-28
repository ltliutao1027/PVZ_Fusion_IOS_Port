#!/usr/bin/env python3
"""Resolve IL2CPP native static data references used by health display methods.

Reads the original ARM64 libil2cpp.so from the APK. This is intentionally an
ELF virtual-address reader, not an APK/Unity asset extractor.
"""
from __future__ import annotations
import argparse
import json
import struct
from pathlib import Path

DEFAULT_FLOATS = {
    "plant_pumpkin_multiplier": 0x00CF3F98,
    "plant_world_y_offset": 0x00CF3BBC,
    "zombie_world_y_offset": 0x00CF3E58,
}
DEFAULT_STRING_SLOTS = {"zombie_sorting_layer_name": 0x04E7D828}

class ELFImage:
    def __init__(self, data: bytes):
        self.data = data
        if len(data) < 64 or data[:4] != b"\x7fELF":
            raise ValueError("input is not an ELF file")
        if data[4] != 2 or data[5] != 1:
            raise ValueError("expected ELF64 little-endian image")
        self.machine = struct.unpack_from("<H", data, 18)[0]
        if self.machine != 183:
            raise ValueError(f"expected AArch64 ELF machine 183, got {self.machine}")
        phoff = struct.unpack_from("<Q", data, 32)[0]
        phentsize, phnum = struct.unpack_from("<HH", data, 54)
        if phentsize < 56 or phoff + phentsize * phnum > len(data):
            raise ValueError("invalid ELF program-header table")
        self.loads = []
        for i in range(phnum):
            off = phoff + i * phentsize
            p_type, p_flags = struct.unpack_from("<II", data, off)
            p_offset, p_vaddr, _p_paddr, p_filesz, p_memsz = struct.unpack_from("<QQQQQ", data, off + 8)
            if p_type == 1 and p_filesz:
                self.loads.append((p_vaddr, p_offset, p_filesz, p_memsz))
        if not self.loads:
            raise ValueError("ELF has no file-backed PT_LOAD segments")

    def read_va(self, address: int, size: int) -> bytes:
        for vaddr, offset, filesz, _memsz in self.loads:
            if vaddr <= address and address + size <= vaddr + filesz:
                start = offset + address - vaddr
                return self.data[start:start + size]
        raise ValueError(f"VA 0x{address:X} is not in a file-backed PT_LOAD segment")

    def read_pointer(self, address: int) -> int:
        return struct.unpack("<Q", self.read_va(address, 8))[0]

    def read_float(self, address: int) -> dict:
        raw = self.read_va(address, 4)
        value = struct.unpack("<f", raw)[0]
        return {"va": f"0x{address:X}", "file_bytes_hex": raw.hex(), "value": value}

    def read_il2cpp_string(self, address: int) -> dict:
        # IL2CPP object header (16 bytes), int32 length, then UTF-16LE chars.
        length = struct.unpack("<i", self.read_va(address + 0x10, 4))[0]
        if length < 0 or length > 4096:
            raise ValueError(f"implausible Il2CppString length {length} at 0x{address:X}")
        raw = self.read_va(address + 0x14, length * 2)
        value = raw.decode("utf-16le", errors="strict")
        return {"object_va": f"0x{address:X}", "length": length, "value": value}

def inspect(path: Path) -> dict:
    elf = ELFImage(path.read_bytes())
    floats = {}
    for name, va in DEFAULT_FLOATS.items():
        try:
            floats[name] = elf.read_float(va)
        except Exception as exc:
            floats[name] = {"va": f"0x{va:X}", "status": "unresolved", "error": str(exc)}
    strings = {}
    for name, slot in DEFAULT_STRING_SLOTS.items():
        row = {"slot_va": f"0x{slot:X}"}
        try:
            first = elf.read_pointer(slot)
            row["first_pointer"] = f"0x{first:X}"
            try:
                row["string"] = elf.read_il2cpp_string(first)
            except Exception as first_error:
                second = elf.read_pointer(first)
                row["second_pointer"] = f"0x{second:X}"
                row["string"] = elf.read_il2cpp_string(second)
                row["indirection"] = 2
            else:
                row["indirection"] = 1
            row["status"] = "resolved"
        except Exception as exc:
            row["status"] = "unresolved"
            row["error"] = str(exc)
        strings[name] = row
    return {
        "input": str(path),
        "elf_machine": elf.machine,
        "load_segment_count": len(elf.loads),
        "float_constants": floats,
        "managed_string_references": strings,
        "limitations": [
            "Addresses are interpreted as ELF virtual addresses and mapped only through file-backed PT_LOAD segments.",
            "Il2CppString decoding assumes the standard 16-byte object header and UTF-16LE payload.",
            "A resolved string is a native static reference candidate; verify its semantic use against the call site.",
        ],
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("libil2cpp", nargs="?", default="work/il2cpp-input/libil2cpp.so")
    parser.add_argument("--output", default="il2cpp-health-display-static-data-report.json")
    args = parser.parse_args()
    report = inspect(Path(args.libil2cpp))
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
