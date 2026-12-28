#!/usr/bin/env python3
"""Extract ARM64 bodies for ordinary and generic-instantiated IL2CPP methods."""
import argparse
import re
from pathlib import Path

RVA_RE = re.compile(r"^//\\s*RVA:\\s*(0x[0-9A-Fa-f]+)")
GENERIC_RVA_RE = re.compile(r"^\\s*\\|-RVA:\\s*(0x[0-9A-Fa-f]+)")
TYPE_RE = re.compile(r"^\\s*(?:(?:public|private|protected|internal|static|abstract|sealed|partial|readonly)\\s+)*(?:class|struct|enum|interface)\\s+([^\\s:{<]+)")

def methods_from_dump(path):
    rows, owner, pending, last_method = [], None, None, None
    in_generic_instantiation = False
    with Path(path).open(encoding="utf-8", errors="replace") as source:
        for line_no, line in enumerate(source, 1):
            match = TYPE_RE.match(line)
            if match:
                owner = match.group(1)
                last_method = None
            stripped = line.strip()
            if stripped.startswith("/* GenericInstMethod"):
                in_generic_instantiation = True
                continue
            if in_generic_instantiation:
                generic_match = GENERIC_RVA_RE.match(line)
                if generic_match and last_method:
                    rows.append((int(generic_match.group(1), 16), last_method[0],
                                 last_method[1], last_method[2]))
                if "*/" in line:
                    in_generic_instantiation = False
                continue
            match = RVA_RE.match(stripped)
            if match:
                pending = int(match.group(1), 16)
                continue
            if "(" in line and ")" in line and not stripped.startswith("//") and not stripped.startswith("/*"):
                signature = stripped
                last_method = (owner, signature, line_no)
                if pending is not None:
                    rows.append((pending, owner, signature, line_no))
                    pending = None
    return sorted(rows, key=lambda row: (row[0], row[1] or "", row[2]))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--binary", required=True)
    ap.add_argument("--dump", required=True)
    ap.add_argument("--rva", action="append", required=True, help="Method RVA; repeat for each method")
    ap.add_argument("--output", default="native-method-bodies.txt")
    args = ap.parse_args()
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
    from elftools.elf.elffile import ELFFile

    methods = methods_from_dump(args.dump)
    requested = [int(x, 0) for x in args.rva]
    output = []
    with open(args.binary, "rb") as binary:
        elf = ELFFile(binary)
        executable = [s for s in elf.iter_segments()
                      if s["p_type"] == "PT_LOAD" and (int(s["p_flags"]) & 1)]
        md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        for start in requested:
            owner = next((m for m in methods if m[0] == start), None)
            if owner is None:
                output.append(f"METHOD {start:#x}: no exact dump.cs declaration found")
                continue
            later = [m[0] for m in methods if m[0] > start]
            end = min(later) if later else start + 0x1000
            segment = next((s for s in executable
                            if int(s["p_vaddr"]) <= start < int(s["p_vaddr"]) + int(s["p_filesz"])), None)
            if segment is None:
                output.append(f"METHOD {start:#x}: no executable PT_LOAD segment")
                continue
            seg_start = int(segment["p_vaddr"])
            seg_end = int(segment["p_vaddr"]) + int(segment["p_filesz"])
            end = min(end, seg_end)
            file_offset = int(segment["p_offset"]) + (start - seg_start)
            size = end - start
            binary.seek(file_offset)
            code = binary.read(size)
            output.append(f"METHOD {start:#x}..{end:#x}: {owner[1]} {owner[2]} (dump.cs line {owner[3]})")
            instructions = list(md.disasm(code, start))
            for ins in instructions:
                output.append(f"  {ins.address:#010x}: {ins.mnemonic} {ins.op_str}")
            if not instructions:
                output.append("  NO ARM64 INSTRUCTIONS DECODED")
            output.append("")
    Path(args.output).write_text("\n".join(output) + "\n", encoding="utf-8")
    missing = [rva for rva in requested if not any(m[0] == rva for m in methods)]
    if missing:
        raise SystemExit("Missing requested dump.cs RVAs: " + ", ".join(hex(x) for x in missing))

if __name__ == "__main__":
    main()
