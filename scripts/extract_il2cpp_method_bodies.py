#!/usr/bin/env python3
"""Extract complete ARM64 native bodies for selected IL2CPP method RVAs."""
import argparse
import re
from pathlib import Path

RVA_RE = re.compile(r"^//\\s*RVA:\\s*(0x[0-9A-Fa-f]+)")
TYPE_RE = re.compile(r"^\\s*(?:(?:public|private|protected|internal|static|abstract|sealed|partial|readonly)\\s+)*(?:class|struct|enum|interface)\\s+([^\\s:{<]+)")

def methods_from_dump(path):
    rows, owner, pending = [], None, None
    with Path(path).open(encoding="utf-8", errors="replace") as source:
        for line_no, line in enumerate(source, 1):
            match = TYPE_RE.match(line)
            if match:
                owner = match.group(1)
            match = RVA_RE.match(line.strip())
            if match:
                pending = int(match.group(1), 16)
            elif pending is not None and "(" in line and ")" in line and not line.lstrip().startswith("//"):
                rows.append((pending, owner, line.strip(), line_no))
                pending = None
    return sorted(rows)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--binary", required=True)
    ap.add_argument("--dump", required=True)
    ap.add_argument("--rva", action="append", required=True, help="Method RVA; repeat for each method")
    ap.add_argument("--output", default="static-slot-method-bodies.txt")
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
            for ins in md.disasm(code, start):
                output.append(f"  {ins.address:#010x}: {ins.mnemonic} {ins.op_str}")
            output.append("")
    Path(args.output).write_text("\\n".join(output) + "\\n", encoding="utf-8")

if __name__ == "__main__":
    main()
