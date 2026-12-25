#!/usr/bin/env python3
"""Inspect ARM64 argument-register setup immediately before selected startup calls."""
import json
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from elftools.elf.elffile import ELFFile

REPORT=Path("unity-startup-native-call-report.json")
BINARY=Path("work/il2cpp-input/libil2cpp.so")
OUT=Path("unity-startup-argument-flow-report.json")
TARGET_NAMES={"LoadScene","LoadSceneAsync","MoveGameObjectToScene","GetComponent","CreateDelegate",
              "add_sceneLoaded","remove_sceneLoaded","add_quitting","remove_quitting"}
if not REPORT.is_file() or not BINARY.is_file():
    raise SystemExit("Missing startup native-call report or Android ARM64 binary")
trace=json.loads(REPORT.read_text(encoding="utf-8"))
wanted=[]
for method in trace.get("methods",[]):
    for call in method.get("calls",[]):
        targets=call.get("resolved_targets",[])
        if any(t.get("name") in TARGET_NAMES for t in targets):
            wanted.append({"caller":method["method"],"call":call,
                           "target_names":[t.get("owner","")+"."+t.get("name","") for t in targets]})
    # RegisterSceneLoaded ends in an AArch64 B tail-branch to add_sceneLoaded.
    # It is not represented in the native-call report's ordinary calls list.
    for branch in method.get("branches",[]):
        if branch.get("target") == "0x4995978":
            wanted.append({"caller":method["method"],
                           "call":{"callsite":branch["address"],
                                   "instruction":"b_tail #0x4995978"},
                           "target_names":["SceneManager.add_sceneLoaded"]})
with BINARY.open("rb") as f:
    elf=ELFFile(f)
    segments=[s for s in elf.iter_segments() if s["p_type"]=="PT_LOAD" and s["p_flags"]&1]
    md=Cs(CS_ARCH_ARM64,CS_MODE_ARM); md.detail=True
    rows=[]
    for item in wanted:
        site=int(item["call"]["callsite"],16)
        seg=next((s for s in segments if int(s["p_vaddr"])<=site<int(s["p_vaddr"])+int(s["p_filesz"])),None)
        if seg is None:
            rows.append({**item,"status":"callsite_outside_executable_segment"}); continue
        base=int(seg["p_vaddr"]); data=seg.data(); off=site-base
        start=max(0,off-16*4)
        insns=list(md.disasm(data[start:off+4],base+start))
        insns=[i for i in insns if i.address<site][-16:]
        context=[{"address":hex(i.address),"instruction":i.mnemonic+" "+i.op_str} for i in insns]
        writes=[]
        for i in insns:
            try: regs_write=[i.reg_name(r) for r in i.regs_access()[1]]
            except Exception: regs_write=[]
            arg_regs=[r for r in regs_write if r in
                      ("w0","x0","w1","x1","w2","x2","w3","x3",
                       "w4","x4","w5","x5","w6","x6","w7","x7")]
            if arg_regs:
                writes.append({"address":hex(i.address),"instruction":i.mnemonic+" "+i.op_str,
                               "writes_argument_registers":arg_regs})
        rows.append({"status":"context_disassembled","caller":item["caller"]["owner"]+"."+item["caller"]["name"],
                     "callsite":item["call"]["callsite"],"call_instruction":item["call"]["instruction"],
                     "resolved_targets":item["target_names"],"preceding_instructions":context,
                     "argument_register_writes_in_window":writes,
                     "interpretation_limit":"A bounded instruction window is not a complete data-flow proof; values may originate earlier or through memory."})
out={"title":"Startup call argument-register context","architecture":"Android ARM64 IL2CPP",
     "inspected_call_count":len(rows),"calls":rows,
     "limitations":["Only a 16-instruction window before each selected callsite is inspected.",
                    "Register writes are context, not a full reaching-definitions proof.",
                    "Android ARM64 evidence does not provide iOS machine code."]}
OUT.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"report":str(OUT),"inspected_call_count":len(rows),
                  "argument_register_write_windows":sum(bool(x.get("argument_register_writes_in_window")) for x in rows)},ensure_ascii=False,indent=2))
