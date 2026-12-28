#!/usr/bin/env python3
"""Find ARM64 ADRP-based references to a selected IL2CPP image-relative data slot."""
import argparse
import re
from collections import deque
from pathlib import Path

RVA_RE = re.compile(r"^//\s*RVA:\s*(0x[0-9A-Fa-f]+)")
TYPE_RE = re.compile(r"^\s*(?:(?:public|private|protected|internal|static|abstract|sealed|partial|readonly)\s+)*(?:class|struct|enum|interface)\s+([^\s:{<]+)")
MEM_RE = re.compile(r"\[\s*(x\d+|w\d+|sp)(?:\s*,\s*#?(?:0x([0-9a-fA-F]+)|(-?\d+)))?")

def methods_from_dump(path):
    rows = []
    owner = None
    pending = None
    with Path(path).open(encoding="utf-8", errors="replace") as source:
        for line_no, line in enumerate(source, 1):
            match = TYPE_RE.match(line)
            if match:
                owner = match.group(1)
                pending = None
            match = RVA_RE.match(line.strip())
            if match:
                pending = int(match.group(1), 16)
            elif pending is not None and "(" in line and ")" in line and not line.lstrip().startswith("//"):
                rows.append((pending, owner, line.strip(), line_no))
                pending = None
    return sorted(rows)

def owner_for(address, methods):
    lo, hi = 0, len(methods)
    while lo < hi:
        mid = (lo + hi) // 2
        if methods[mid][0] <= address:
            lo = mid + 1
        else:
            hi = mid
    return methods[lo - 1] if lo else None

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", required=True)
    parser.add_argument("--dump", required=True)
    parser.add_argument("--slot", type=lambda value: int(value, 0), default=0x4E7B918)
    parser.add_argument("--output", default="static-slot-xrefs.txt")
    args = parser.parse_args()

    try:
        from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
        from elftools.elf.elffile import ELFFile
    except ImportError as exc:
        raise SystemExit("Install capstone and pyelftools") from exc

    methods = methods_from_dump(args.dump)
    lines = [
        f"IL2CPP static data-slot xrefs: {args.slot:#x}",
        "Fast ARM64 disasm_lite scan; ADRP page + base-register memory operand.",
        f"Managed method declarations parsed: {len(methods)}",
        "",
    ]
    hits = 0
    with open(args.binary, "rb") as binary_file:
        elf = ELFFile(binary_file)
        disassembler = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        disassembler.skipdata = True

        for segment in elf.iter_segments():
            if segment["p_type"] != "PT_LOAD" or not (int(segment["p_flags"]) & 1):
                continue
            segment_start = int(segment["p_vaddr"])
            binary_file.seek(int(segment["p_offset"]))
            data = binary_file.read(int(segment["p_filesz"]))
            pages = {}
            history = deque(maxlen=3)
            pending = []

            for address, size, mnemonic, op_str in disassembler.disasm_lite(data, segment_start):
                # Capture memory references before invalidating the instruction's destination.
                mem = MEM_RE.search(op_str)
                if mem:
                    base = mem.group(1)
                    displacement = int(mem.group(2), 16) if mem.group(2) else int(mem.group(3) or 0)
                    if base in pages and pages[base] + displacement == args.slot:
                        record = {
                            "address": address,
                            "register": base,
                            "page": pages[base],
                            "context": list(history) + [(address, mnemonic, op_str)],
                            "remaining": 4,
                        }
                        pending.append(record)

                for record in pending:
                    if record["remaining"] > 0 and record["address"] != address:
                        record["context"].append((address, mnemonic, op_str))
                        record["remaining"] -= 1
                completed = [record for record in pending if record["remaining"] == 0]
                for record in completed:
                    owner = owner_for(record["address"], methods)
                    lines.append(
                        f"XREF at {record['address']:#x}; ADRP {record['register']} "
                        f"page={record['page']:#x}; method="
                        f"{owner[1] + ' ' + owner[2] if owner else 'unmapped'}"
                    )
                    for item_address, item_mnemonic, item_ops in record["context"]:
                        lines.append(f"  {item_address:#010x}: {item_mnemonic} {item_ops}")
                    lines.append("")
                    hits += 1
                pending = [record for record in pending if record["remaining"] > 0]

                # Conservative destination invalidation: first register operand is written
                # by ordinary ARM64 data-processing/load instructions, but not stores/branches.
                parts = op_str.split(",", 1)
                first = parts[0].strip() if parts else ""
                writes_first = (
                    first.startswith(("x", "w"))
                    and first[1:].isdigit()
                    and not mnemonic.startswith(("str", "st", "cmp", "cmn", "tst", "tb", "b", "ret"))
                )
                if writes_first:
                    pages.pop(first, None)

                if mnemonic == "adrp":
                    adrp = re.match(r"^(x\d+|w\d+),\s*#?(0x[0-9a-fA-F]+|-?\d+)", op_str)
                    if adrp:
                        pages[adrp.group(1)] = int(adrp.group(2), 0)

                history.append((address, mnemonic, op_str))

            for record in pending:
                owner = owner_for(record["address"], methods)
                lines.append(
                    f"XREF at {record['address']:#x}; ADRP {record['register']} "
                    f"page={record['page']:#x}; method="
                    f"{owner[1] + ' ' + owner[2] if owner else 'unmapped'}"
                )
                for item_address, item_mnemonic, item_ops in record["context"]:
                    lines.append(f"  {item_address:#010x}: {item_mnemonic} {item_ops}")
                lines.append("")
                hits += 1

    lines.append(f"Total exact ADRP+memory references: {hits}")
    Path(args.output).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"hits={hits} output={args.output}")

if __name__ == "__main__":
    main()
