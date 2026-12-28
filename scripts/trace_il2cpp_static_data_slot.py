#!/usr/bin/env python3
"""Find ARM64 ADRP-based references to a selected IL2CPP image-relative data slot."""
import argparse, re
from pathlib import Path

RVA_RE = re.compile(r"^//\\s*RVA:\\s*(0x[0-9A-Fa-f]+)")
TYPE_RE = re.compile(r"^\\s*(?:(?:public|private|protected|internal|static|abstract|sealed|partial|readonly)\\s+)*(?:class|struct|enum|interface)\\s+([^\\s:{<]+)")

def methods_from_dump(path):
    rows=[]; owner=None; pending=None
    for line_no,line in enumerate(Path(path).read_text(encoding="utf-8",errors="replace").splitlines(),1):
        m=TYPE_RE.match(line)
        if m: owner=m.group(1); pending=None
        r=RVA_RE.match(line.strip())
        if r: pending=int(r.group(1),16)
        elif pending is not None and "(" in line and ")" in line and not line.lstrip().startswith("//"):
            rows.append((pending,owner,line.strip(),line_no)); pending=None
    return sorted(rows)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--binary",required=True); p.add_argument("--dump",required=True)
    p.add_argument("--slot",type=lambda x:int(x,0),default=0x4E7B918)
    p.add_argument("--output",default="static-slot-xrefs.txt")
    a=p.parse_args()
    try:
        from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
        from capstone.arm64 import ARM64_OP_REG,ARM64_OP_MEM,ARM64_OP_IMM
        from elftools.elf.elffile import ELFFile
    except ImportError as e: raise SystemExit("Install capstone and pyelftools") from e
    methods=methods_from_dump(a.dump)
    lines=[f"IL2CPP static data-slot xrefs: {a.slot:#x}","Only decoded ARM64 executable PT_LOAD segments are scanned.",""]
    hits=0
    with open(a.binary,"rb") as f:
        elf=ELFFile(f); md=Cs(CS_ARCH_ARM64,CS_MODE_ARM); md.detail=True
        for seg in elf.iter_segments():
            if seg["p_type"]!="PT_LOAD" or not (int(seg["p_flags"])&1): continue
            start=int(seg["p_vaddr"]); f.seek(int(seg["p_offset"])); data=f.read(int(seg["p_filesz"]))
            pages={}
            insns=list(md.disasm(data,start))
            for i,ins in enumerate(insns):
                if ins.mnemonic=="adrp" and len(ins.operands)>=2 and ins.operands[0].type==ARM64_OP_REG and ins.operands[1].type==ARM64_OP_IMM:
                    pages[ins.reg_name(ins.operands[0].reg)]=int(ins.operands[1].imm)
                for op in ins.operands:
                    if op.type==ARM64_OP_MEM:
                        base=ins.reg_name(op.mem.base) if op.mem.base else ""
                        if base in pages and pages[base]+op.mem.disp==a.slot:
                            prev=insns[max(0,i-3):i+5]
                            owner=max((m for m in methods if m[0]<=ins.address),default=None,key=lambda m:m[0])
                            lines.append(f"XREF at {ins.address:#x}; ADRP {base} page={pages[base]:#x}; method={owner[1]+' '+owner[2] if owner else 'unmapped'}")
                            for x in prev: lines.append(f"  {x.address:#010x}: {x.mnemonic} {x.op_str}")
                            lines.append(""); hits+=1
                # Keep page-register values only briefly; a new ADRP overwrites same register.
                if ins.mnemonic in ("mov","ldr","ldp","add","sub") and ins.operands and ins.operands[0].type==ARM64_OP_REG:
                    dest=ins.reg_name(ins.operands[0].reg)
                    if dest in pages and ins.mnemonic!="adrp": pages.pop(dest,None)
    lines.append(f"Total exact ADRP+memory references: {hits}")
    Path(a.output).write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(f"hits={hits} output={a.output}")
if __name__=="__main__": main()
