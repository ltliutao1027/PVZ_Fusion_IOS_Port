#!/usr/bin/env python3
"""Find ARM64 ADRP-based references to a selected IL2CPP image-relative data slot."""
import argparse
import re
from collections import deque
from pathlib import Path

RVA_RE = re.compile(r"^//\\s*RVA:\\s*(0x[0-9A-Fa-f]+)")
TYPE_RE = re.compile(r"^\\s*(?:(?:public|private|protected|internal|static|abstract|sealed|partial|readonly)\\s+)*(?:class|struct|enum|interface)\\s+([^\\s:{<]+)")

def methods_from_dump(path):
    rows = []
    owner = None
    pending = None
    for line_no, line in enumerate(Path(path).read_text(encoding="utf-8", errors="replace").splitlines(), 1):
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
    # Binary search avoids repeatedly scanning the complete method table.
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
        from capstone.arm64 import ARM64_OP_REG, ARM64_OP_MEM, ARM64_OP_IMM
        from elftools.elf.elffile import ELFFile
    except ImportError as exc:
        raise SystemExit("Install capstone and pyelftools") from exc

    methods = methods_from_dump(args.dump)
    lines = [
        f"IL2CPP static data-slot xrefs: {args.slot:#x}",
        "Only decoded ARM64 executable PT_LOAD segments are scanned.",
        f"Managed method declarations parsed: {len(methods)}",
        "",
    ]
    hits = 0
    with open(args.binary, "rb") as binary_file:
        elf = ELFFile(binary_file)
        disassembler = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        disassembler.detail = True

        for segment in elf.iter_segments():
            if segment["p_type"] != "PT_LOAD" or not (int(segment["p_flags"]) & 1):
                continue
            segment_start = int(segment["p_vaddr"])
            binary_file.seek(int(segment["p_offset"]))
            data = binary_file.read(int(segment["p_filesz"]))
            pages = {}
            history = deque(maxlen=3)
            pending = []

            for instruction in disassembler.disasm(data, segment_start):
                # Extend hit context with up to four instructions following the reference.
                for record in pending:
                    if record["remaining"] > 0:
                        record["context"].append(instruction)
                        record["remaining"] -= 1
                completed = [record for record in pending if record["remaining"] == 0]
                for record in completed:
                    owner = owner_for(record["address"], methods)
                    lines.append(
                        f"XREF at {record['address']:#x}; ADRP {record['register']} "
                        f"page={record['page']:#x}; method="
                        f"{owner[1] + ' ' + owner[2] if owner else 'unmapped'}"
                    )
                    for item in record["context"]:
                        lines.append(f"  {item.address:#010x}: {item.mnemonic} {item.op_str}")
                    lines.append("")
                    hits += 1
                pending = [record for record in pending if record["remaining"] > 0]

                # Resolve memory operands against ADRP page values established earlier.
                for operand in instruction.operands:
                    if operand.type != ARM64_OP_MEM or not operand.mem.base:
                        continue
                    base = instruction.reg_name(operand.mem.base)
                    if base in pages and pages[base] + operand.mem.disp == args.slot:
                        pending.append({
                            "address": instruction.address,
                            "register": base,
                            "page": pages[base],
                            "context": list(history) + [instruction],
                            "remaining": 4,
                        })

                # Invalidate all registers written by this instruction.
                try:
                    _, written = instruction.regs_access()
                    for register_id in written:
                        pages.pop(instruction.reg_name(register_id), None)
                except Exception:
                    pass

                # ADRP establishes a new page value after its destination is invalidated.
                if (
                    instruction.mnemonic == "adrp"
                    and len(instruction.operands) >= 2
                    and instruction.operands[0].type == ARM64_OP_REG
                    and instruction.operands[1].type == ARM64_OP_IMM
                ):
                    pages[instruction.reg_name(instruction.operands[0].reg)] = int(instruction.operands[1].imm)

                history.append(instruction)

            # Flush any references at the end of a segment.
            for record in pending:
                owner = owner_for(record["address"], methods)
                lines.append(
                    f"XREF at {record['address']:#x}; ADRP {record['register']} "
                    f"page={record['page']:#x}; method="
                    f"{owner[1] + ' ' + owner[2] if owner else 'unmapped'}"
                )
                for item in record["context"]:
                    lines.append(f"  {item.address:#010x}: {item.mnemonic} {item.op_str}")
                lines.append("")
                hits += 1

    lines.append(f"Total exact ADRP+memory references: {hits}")
    Path(args.output).write_text("\\n".join(lines) + "\\n", encoding="utf-8")
    print(f"hits={hits} output={args.output}")

if __name__ == "__main__":
    main()
