#!/usr/bin/env python3
"""Branch-aware CFG refinement for concrete Plant lifecycle overrides."""
import json, re
from collections import Counter, deque
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM, CS_GRP_RET, CS_GRP_CALL, CS_GRP_JUMP, CS_OP_IMM
from capstone.arm64 import ARM64_OP_IMM
from elftools.elf.elffile import ELFFile

BASE=Path("work/il2cpp-dump")
DUMP=BASE/"dump.cs"
SCRIPT=BASE/"script.json"
BINARY=Path("work/il2cpp-input/libil2cpp.so")
SOURCE=Path("il2cpp-plant-lifecycle-override-native-report.json")
OUT=Path("il2cpp-plant-lifecycle-override-cfg-report.json")
MAX_BYTES=0x1000
MAX_INSNS=512
MAX_BLOCKS=256

def main():
    prior=json.loads(SOURCE.read_text(encoding="utf-8"))
    methods=json.loads(SCRIPT.read_text(encoding="utf-8")).get("ScriptMethod",[])
    exact={}
    starts=sorted({int(x["Address"]) for x in methods if isinstance(x.get("Address"),int)})
    for m in methods:
        if isinstance(m.get("Address"),int):
            exact.setdefault(int(m["Address"]),[]).append(m.get("Name"))
    md=Cs(CS_ARCH_ARM64,CS_MODE_ARM); md.detail=True
    with BINARY.open("rb") as f:
        elf=ELFFile(f)
        segs=[s for s in elf.iter_segments() if s["p_type"]=="PT_LOAD"]
    def offset(va):
        for s in segs:
            a=int(s["p_vaddr"]); b=a+int(s["p_memsz"])
            if a<=va<b:
                d=va-a
                return int(s["p_offset"]+d) if d<int(s["p_filesz"]) else None
        return None
    rows=[]
    for item in prior.get("overrides",[]):
        if not item.get("address"): continue
        va=int(item["address"],16); off=offset(va)
        if off is None: continue
        nxt=next((x for x in starts if x>va),None)
        span=min(MAX_BYTES,nxt-va if nxt else MAX_BYTES)
        with BINARY.open("rb") as f:
            f.seek(off); code=f.read(span)
        insmap={i.address:i for i in md.disasm(code,va)}
        queue=deque([va]); visited=set(); blocks=[]; calls=[]; exits=Counter()
        while queue and len(visited)<MAX_INSNS and len(blocks)<MAX_BLOCKS:
            start=queue.popleft()
            if start in visited or start not in insmap: continue
            block=[]; pc=start
            while pc in insmap and pc not in visited and len(visited)<MAX_INSNS:
                ins=insmap[pc]; visited.add(pc)
                block.append({"address":hex(pc),"mnemonic":ins.mnemonic,"operands":ins.op_str})
                nextpc=pc+ins.size
                if ins.group(CS_GRP_CALL):
                    target=None
                    if ins.operands and ins.operands[0].type==ARM64_OP_IMM: target=int(ins.operands[0].imm)
                    calls.append({"site":hex(pc),"mnemonic":ins.mnemonic,"target":hex(target) if target is not None else None,
                                  "target_script_methods":exact.get(target,[]) if target is not None else []})
                    pc=nextpc; continue
                if ins.group(CS_GRP_RET):
                    exits["ret"]+=1; pc=None; break
                if ins.mnemonic=="br":
                    exits["indirect_branch"]+=1; pc=None; break
                if ins.group(CS_GRP_JUMP):
                    target=None
                    if ins.operands and ins.operands[0].type==ARM64_OP_IMM: target=int(ins.operands[0].imm)
                    conditional=(ins.mnemonic.startswith(("b." ,"cb","tb")) or ins.mnemonic in ("cbz","cbnz","tbz","tbnz"))
                    if target is not None and va<=target<va+span and target in insmap: queue.append(target)
                    elif target is not None: exits["direct_branch_outside_span"]+=1
                    else: exits["indirect_or_unresolved_jump"]+=1
                    if conditional and nextpc in insmap: queue.append(nextpc)
                    elif not conditional and target is None: exits["unresolved_jump"]+=1
                    pc=None; break
                pc=nextpc
            blocks.append({"start":hex(start),"instruction_count":len(block),"instructions":block[:24]})
        if queue: exits["analysis_limit_or_pending_blocks"]+=len(queue)
        status=("ret_reachable" if exits["ret"] else
                "tail_or_external_branch_exit" if exits["direct_branch_outside_span"] else
                "indirect_exit" if exits["indirect_branch"] else
                "no_exit_within_bound")
        rows.append({
          "type":item.get("type"),"method":item.get("method"),"script_method_name":item.get("script_method_name"),
          "address":hex(va),"previous_classification":item.get("classification"),
          "cfg_status":status,"visited_instruction_count":len(visited),"basic_block_count":len(blocks),
          "exit_counts":dict(exits),"direct_calls":calls,"blocks":blocks
        })
    allcalls=[(r,c) for r in rows for c in r["direct_calls"]]
    plant=next((r for r in rows if r["type"]=="Plantwalker" and r["method"]=="OnCreate"),None)
    summary={
      "override_cfg_method_count":len(rows),
      "ret_reachable_count":sum(r["cfg_status"]=="ret_reachable" for r in rows),
      "tail_or_external_branch_exit_count":sum(r["cfg_status"]=="tail_or_external_branch_exit" for r in rows),
      "indirect_exit_count":sum(r["cfg_status"]=="indirect_exit" for r in rows),
      "no_exit_within_bound_count":sum(r["cfg_status"]=="no_exit_within_bound" for r in rows),
      "visited_instruction_count":sum(r["visited_instruction_count"] for r in rows),
      "basic_block_count":sum(r["basic_block_count"] for r in rows),
      "direct_call_count":len(allcalls),
      "direct_calls_exactly_mapped_to_script_methods":sum(bool(c["target_script_methods"]) for _,c in allcalls),
      "plantwalker_oncreate_direct_calls":len(plant["direct_calls"]) if plant else 0
    }
    report={
      "title":"Branch-aware Plant lifecycle override CFG and direct-call report",
      "summary":summary,"methods":rows,
      "plantwalker_oncreate":plant,
      "interpretation":[
        "CFG traversal follows reachable direct branches from each ScriptMethod entry; BL/BLR calls continue at the fallthrough instruction.",
        "Direct call targets are mapped only on exact ScriptMethod.Address matches; unresolved targets are retained as addresses.",
        "A RET-reachable result establishes a reachable return path, not complete function coverage or gameplay semantics."
      ],
      "limitations":[
        "Static ARM64 analysis only; runtime dispatch and execution were not observed.",
        "The upper scan bound is the next ScriptMethod address or 0x1000 bytes; this is conservative but may truncate functions with shared/thunk layouts.",
        "Indirect branches and jump-table targets are not resolved; blocks beyond limits may remain unexplored.",
        "Direct BL targets that land inside a method rather than exactly at its ScriptMethod entry are intentionally not assigned a method name."
      ]
    }
    OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"output":str(OUT),"summary":summary},ensure_ascii=False,indent=2))

if __name__=="__main__": main()
