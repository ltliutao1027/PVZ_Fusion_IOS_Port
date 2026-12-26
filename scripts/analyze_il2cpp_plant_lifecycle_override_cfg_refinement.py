#!/usr/bin/env python3
"""Refine lifecycle CFG exits: preserve branch targets and indirect BR register provenance."""
import json
from collections import Counter, deque
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM, CS_GRP_RET, CS_GRP_CALL, CS_GRP_JUMP
from capstone.arm64 import ARM64_OP_IMM, ARM64_OP_REG
from elftools.elf.elffile import ELFFile

BASE=Path("work/il2cpp-dump")
SCRIPT=BASE/"script.json"
BINARY=Path("work/il2cpp-input/libil2cpp.so")
SOURCE=Path("il2cpp-plant-lifecycle-override-native-report.json")
OUT=Path("il2cpp-plant-lifecycle-override-cfg-refinement-report.json")
MAX_BYTES=0x1000
MAX_INSNS=768
MAX_BLOCKS=384

def main():
    prior=json.loads(SOURCE.read_text(encoding="utf-8"))
    methods=json.loads(SCRIPT.read_text(encoding="utf-8")).get("ScriptMethod",[])
    starts=sorted({int(x["Address"]) for x in methods if isinstance(x.get("Address"),int)})
    exact={}
    for m in methods:
        if isinstance(m.get("Address"),int): exact.setdefault(int(m["Address"]),[]).append(m.get("Name"))
    md=Cs(CS_ARCH_ARM64,CS_MODE_ARM); md.detail=True
    with BINARY.open("rb") as f:
        elf=ELFFile(f); segs=[s for s in elf.iter_segments() if s["p_type"]=="PT_LOAD"]
    def fileoff(va):
        for s in segs:
            a=int(s["p_vaddr"]); d=va-a
            if 0<=d<int(s["p_memsz"]):
                return int(s["p_offset"]+d) if d<int(s["p_filesz"]) else None
        return None
    rows=[]
    for item in prior.get("overrides",[]):
        if not item.get("address"): continue
        va=int(item["address"],16); off=fileoff(va)
        if off is None: continue
        nxt=next((x for x in starts if x>va),None)
        span=min(MAX_BYTES,nxt-va if nxt else MAX_BYTES)
        with BINARY.open("rb") as f: f.seek(off); raw=f.read(span)
        insmap={i.address:i for i in md.disasm(raw,va)}
        q=deque([va]); visited=set(); blocks=[]; calls=[]; exits=[]
        while q and len(visited)<MAX_INSNS and len(blocks)<MAX_BLOCKS:
            start=q.popleft()
            if start in visited or start not in insmap: continue
            block=[]; pc=start
            while pc in insmap and pc not in visited and len(visited)<MAX_INSNS:
                ins=insmap[pc]; visited.add(pc); block.append(ins)
                nxtpc=pc+ins.size
                if ins.group(CS_GRP_CALL):
                    target=int(ins.operands[0].imm) if ins.operands and ins.operands[0].type==ARM64_OP_IMM else None
                    calls.append({"site":hex(pc),"mnemonic":ins.mnemonic,"target":hex(target) if target is not None else None,
                                  "target_script_methods":exact.get(target,[]) if target is not None else []})
                    pc=nxtpc; continue
                if ins.group(CS_GRP_RET):
                    exits.append({"kind":"return","site":hex(pc),"mnemonic":ins.mnemonic}); pc=None; break
                if ins.mnemonic=="br":
                    reg=ins.reg_name(ins.operands[0].reg) if ins.operands and ins.operands[0].type==ARM64_OP_REG else None
                    provenance=[]
                    if reg:
                        for prev in reversed(block[:-1]):
                            try: _,writes=prev.regs_access()
                            except Exception: writes=[]
                            if any(prev.reg_name(r)==reg for r in writes):
                                provenance.append({"address":hex(prev.address),"mnemonic":prev.mnemonic,"operands":prev.op_str})
                                break
                        if provenance:
                            defaddr=int(provenance[0]["address"],16)
                            for prev in block:
                                if defaddr-20 <= prev.address < defaddr and prev.address != defaddr:
                                    provenance.insert(0,{"address":hex(prev.address),"mnemonic":prev.mnemonic,"operands":prev.op_str})
                    exits.append({"kind":"indirect_br","site":hex(pc),"register":reg,"nearest_local_definition":provenance[-1] if provenance else None,
                                  "local_definition_context":provenance,"target_resolution":"unresolved_static_register_value"})
                    pc=None; break
                if ins.group(CS_GRP_JUMP):
                    target=int(ins.operands[0].imm) if ins.operands and ins.operands[0].type==ARM64_OP_IMM else None
                    conditional=(ins.mnemonic.startswith(("b.","cb","tb")) or ins.mnemonic in ("cbz","cbnz","tbz","tbnz"))
                    if target is not None and va<=target<va+span and target in insmap:
                        q.append(target); kind="conditional_internal" if conditional else "unconditional_internal"
                    elif target is not None:
                        kind="conditional_external" if conditional else "unconditional_external"
                        exits.append({"kind":kind,"site":hex(pc),"mnemonic":ins.mnemonic,"target":hex(target),
                                      "target_script_methods":exact.get(target,[]),
                                      "nearest_script_method_entry":hex(max((x for x in starts if x<=target),default=0)) if starts else None})
                    else:
                        kind="indirect_or_unresolved_jump"
                        exits.append({"kind":kind,"site":hex(pc),"mnemonic":ins.mnemonic,"target":None})
                    if conditional and nxtpc in insmap: q.append(nxtpc)
                    pc=None; break
                pc=nxtpc
            blocks.append({"start":hex(start),"instruction_count":len(block),
                           "instructions":[{"address":hex(i.address),"mnemonic":i.mnemonic,"operands":i.op_str} for i in block[:32]]})
        rows.append({"type":item.get("type"),"method":item.get("method"),"script_method_name":item.get("script_method_name"),
                     "address":hex(va),"previous_classification":item.get("classification"),
                     "visited_instruction_count":len(visited),"basic_block_count":len(blocks),
                     "exit_counts":dict(Counter(x["kind"] for x in exits)),"exits":exits,"direct_calls":calls,"blocks":blocks,
                     "pending_block_count":len(q)})
    all_exits=[e for r in rows for e in r["exits"]]
    all_calls=[c for r in rows for c in r["direct_calls"]]
    focus=[r for r in rows if r["type"] in ("Pot","XXSPot","KelpFume")]
    report={
      "title":"Plant lifecycle CFG exit-target and indirect-branch refinement",
      "summary":{"method_count":len(rows),"visited_instruction_count":sum(r["visited_instruction_count"] for r in rows),
        "basic_block_count":sum(r["basic_block_count"] for r in rows),
        "conditional_external_branch_count":sum(e["kind"]=="conditional_external" for e in all_exits),
        "unconditional_external_branch_count":sum(e["kind"]=="unconditional_external" for e in all_exits),
        "indirect_br_count":sum(e["kind"]=="indirect_br" for e in all_exits),
        "other_unresolved_jump_count":sum(e["kind"]=="indirect_or_unresolved_jump" for e in all_exits),
        "direct_call_count":len(all_calls),"direct_calls_exactly_mapped_to_script_methods":sum(bool(c["target_script_methods"]) for c in all_calls),
        "focus_methods":len(focus)},
      "methods":rows,"focus_methods":focus,
      "interpretation":["Conditional external branches are not classified as tail calls; their exact destinations are retained.",
        "Unconditional external B instructions are tail-branch candidates only, not proof of a tail call without function-boundary and calling-convention validation.",
        "BR register provenance records the nearest local definition in the same basic block; it does not evaluate runtime pointer values or resolve jump tables."],
      "limitations":["Static ARM64 analysis only; no live runtime dispatch was observed.",
        "The next ScriptMethod address is used as a conservative scan bound and may truncate shared code, thunks, or interleaved functions.",
        "Indirect branch destinations remain unresolved unless their register value can be proven from stronger dataflow or runtime evidence.",
        "A nearest ScriptMethod entry for an external target is contextual only; it is not a containment proof."]
    }
    OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"output":str(OUT),"summary":report["summary"]},ensure_ascii=False,indent=2))
if __name__=="__main__": main()
