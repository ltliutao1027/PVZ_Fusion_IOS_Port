#!/usr/bin/env python3
"""Deep, bounded ARM64 inspection of Unity scene-lifecycle methods and delegate helper."""
import json
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM, CS_GRP_RET
from elftools.elf.elffile import ELFFile

TRACE=Path("unity-startup-native-call-report.json")
BINARY=Path("work/il2cpp-input/libil2cpp.so")
OUT=Path("unity-startup-lifecycle-deep-report.json")
FOCUS={"RegisterSceneLoaded","OnSceneLoaded","BindLegacyApp"}
HELPERS={"RegisterSceneLoaded delegate/helper candidate":0x3015244}
MAX_INS=320

if not TRACE.is_file() or not BINARY.is_file():
    raise SystemExit("Missing startup native-call report or Android ARM64 binary")
trace=json.loads(TRACE.read_text(encoding="utf-8"))
with BINARY.open("rb") as f:
    elf=ELFFile(f)
    if elf.elfclass!=64 or elf["e_machine"]!="EM_AARCH64":
        raise SystemExit("Expected Android AArch64 IL2CPP binary")
    segs=[s for s in elf.iter_segments() if s["p_type"]=="PT_LOAD" and s["p_flags"]&1]
    md=Cs(CS_ARCH_ARM64,CS_MODE_ARM); md.detail=True

    def segment_for(va):
        return next((s for s in segs if int(s["p_vaddr"])<=va<int(s["p_vaddr"])+int(s["p_filesz"])),None)

    def decode_linear(start, limit, stop_at_ret=True):
        seg=segment_for(start)
        if seg is None: return {"status":"outside_executable_segment","start":hex(start),"instructions":[]}
        base=int(seg["p_vaddr"]); data=seg.data(); off=start-base
        insns=[]
        for ins in md.disasm(data[off:min(len(data),off+limit*4)],start):
            try:
                reads,writes=ins.regs_access()
                reads=[ins.reg_name(x) for x in reads]
                writes=[ins.reg_name(x) for x in writes]
            except Exception:
                reads=[]; writes=[]
            insns.append({"address":hex(ins.address),"instruction":ins.mnemonic+" "+ins.op_str,
                          "registers_read":reads,"registers_written":writes})
            if stop_at_ret and (ins.group(CS_GRP_RET) or ins.mnemonic.lower() in ("b","br","braa","brab")): break
        return {"status":"decoded","start":hex(start),"instruction_count":len(insns),"instructions":insns}

    methods=[]
    for item in trace.get("methods",[]):
        m=item.get("method",{})
        if m.get("owner")=="LegacySceneLifetime" and m.get("name") in FOCUS:
            start=int(m["va"],16) if isinstance(m.get("va"),str) else int(m.get("va",m.get("rva","0")),16)
            methods.append({"method":m,"native_cfg_summary":{"decoded_instruction_count":item.get("decoded_instruction_count"),
                             "calls":item.get("calls",[]),"branches":item.get("branches",[])},
                            "linear_disassembly":decode_linear(start,MAX_INS)})
    helpers=[{"label":label,**decode_linear(va,96)} for label,va in HELPERS.items()]

report={
 "title":"Deep Unity startup lifecycle and delegate provenance inspection",
 "architecture":"Android ARM64 IL2CPP",
 "methods":methods,
 "helper_candidates":helpers,
 "analysis_notes":[
  "RegisterSceneLoaded reaches SceneManager.add_sceneLoaded through an AArch64 B tail branch; this report inspects the preceding method body and helper candidate.",
  "A return value in x0 subsequently copied into callee-saved x19 and passed in x0 at the event-registration tail branch is consistent with a delegate/object being forwarded, but its exact runtime type and target require metadata or complete data-flow resolution.",
  "OnSceneLoaded scene-path comparison and BindLegacyApp object/component/delegate operations are shown as machine instructions for manual correlation.",
  "Linear disassembly stops at the first RET and may not represent every branch path; the accompanying bounded CFG summary records known calls and branches.",
  "Static Android ARM64 analysis does not prove runtime execution and does not supply iOS machine code."
]}
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"report":str(OUT),"focused_methods":len(methods),
 "method_instruction_counts":{x["method"]["name"]:x["linear_disassembly"].get("instruction_count",0) for x in methods},
 "helper_instruction_count":helpers[0].get("instruction_count",0)},ensure_ascii=False,indent=2))
