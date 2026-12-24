#!/usr/bin/env python3
"""Trace bounded ARM64 control flow for Unity startup and scene-transition methods."""
import json, re
from collections import deque
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM, CS_GRP_RET
from capstone.arm64 import ARM64_OP_IMM
from elftools.elf.elffile import ELFFile

DUMP=Path("work/il2cpp-dump/dump.cs")
BINARY=Path("work/il2cpp-input/libil2cpp.so")
OUT=Path("unity-startup-native-call-report.json")
FOCUS={
 ("","MainMenu","Start"),("","MainMenu","ToNewPvz"),
 ("","GameAPP","Awake"),("","GameAPP","Start"),("","GameAPP","LoadResources"),
 ("NewPVZ","LegacySceneLifetime","RegisterSceneLoaded"),
 ("NewPVZ","LegacySceneLifetime","OnSceneLoaded"),
 ("NewPVZ","LegacySceneLifetime","BindLegacyApp"),
 ("NewPVZ","LegacySceneLifetime","OnDestroy"),
 ("NewPVZ","LegacySceneLifetime","SaveOnce"),
 ("NewPVZ","LegacySceneLifetime","OnApplicationQuit"),
 ("NewPVZ","LegacySceneLifetime",".ctor"),
 ("NewPVZ","GameAPP","Awake"),("NewPVZ","GameAPP","InitManagers"),("NewPVZ","GameAPP","Start"),
 ("NewPVZ","UIManager",".ctor"),("NewPVZ","AudioManager",".ctor"),
 ("","CursorManager",".ctor"),
 ("NewPVZ.GameLevel","LevelManager",".ctor"),
 ("GameLevel","LevelManager",".cctor"),("GameLevel","LevelManager","Initialize"),
 ("GameLevel","LevelManager","Active"),("GameLevel","LevelManager","Clear"),
}
MAX_INS=2500
MAX_SPAN=0x10000
# Expand from a hand-picked entry list to the complete bounded method surface
# of startup/lifetime/manager classes, so constructor callers and cleanup paths
# are not missed merely because their method names were unknown in advance.
FOCUS_OWNERS={
 ("NewPVZ","LegacySceneLifetime"),
 ("NewPVZ","GameAPP"),
 ("NewPVZ","UIManager"),
 ("NewPVZ","AudioManager"),
 ("","CursorManager"),
 ("NewPVZ.GameLevel","LevelManager"),
 ("GameLevel","LevelManager"),
}
MAX_SELECTED_METHODS=140

def parse_methods(text):
    methods=[]; owner=""; namespace=""; pending=None
    for line_no,line in enumerate(text.splitlines(),1):
        m=re.match(r"// Namespace:\s*(.*)",line)
        if m: namespace=m.group(1).strip()
        m=re.search(r"\b(?:class|struct)\s+([\w.<>]+)",line)
        if m: owner=m.group(1)
        m=re.search(r"//\s*RVA:\s*0x([0-9a-fA-F]+)",line)
        if m: pending=int(m.group(1),16); continue
        if pending is None: continue
        decl=line.strip()
        if "(" in decl and ")" in decl and not decl.startswith("//"):
            mm=re.search(r"([~\w.<>]+)\s*\(",decl)
            if mm:
                methods.append({"namespace":namespace,"owner":owner,"name":mm.group(1),
                                "rva":pending,"declaration":decl,"dump_line":line_no})
            pending=None
        elif decl and not decl.startswith("//"): pending=None
    return methods

if not DUMP.is_file() or not BINARY.is_file():
    raise SystemExit("Missing IL2CPP dump or Android ARM64 libil2cpp.so")
all_methods=parse_methods(DUMP.read_text(encoding="utf-8",errors="replace"))
selected=[m for m in all_methods if
          (m["namespace"],m["owner"],m["name"]) in FOCUS or
          (m["namespace"],m["owner"]) in FOCUS_OWNERS]
# Keep deterministic metadata order and a hard upper bound on work per run.
selected=selected[:MAX_SELECTED_METHODS]
if not selected: raise SystemExit("No selected startup methods with RVA annotations")
with BINARY.open("rb") as stream:
    elf=ELFFile(stream)
    if elf.elfclass!=64 or elf["e_machine"]!="EM_AARCH64":
        raise SystemExit("Expected Android AArch64 IL2CPP library")
    loads=[s for s in elf.iter_segments() if s["p_type"]=="PT_LOAD"]
    executable=[s for s in loads if s["p_flags"]&1]
    base=min(int(s["p_vaddr"]) for s in loads)
    for m in all_methods: m["va"]=base+m["rva"]
    by_va={}
    for m in all_methods: by_va.setdefault(m["va"],[]).append(m)
    known=set(by_va)
    md=Cs(CS_ARCH_ARM64,CS_MODE_ARM); md.detail=True
    segdata={int(s["p_vaddr"]):s.data() for s in executable}
    reports=[]
    for m in selected:
        start=m["va"]
        seg=next((s for s in executable if int(s["p_vaddr"])<=start<int(s["p_vaddr"])+int(s["p_filesz"])),None)
        if seg is None:
            reports.append({"method":{k:(hex(v) if k in ("rva","va") else v) for k,v in m.items()},"status":"rva_not_executable"})
            continue
        sva=int(seg["p_vaddr"]); data=segdata[sva]; end=min(sva+int(seg["p_filesz"]),start+MAX_SPAN)
        queue=deque([start]); visited=set(); calls=[]; branches=[]; count=0
        while queue and count<MAX_INS:
            pc=queue.popleft()
            while start<=pc<end and pc not in visited and count<MAX_INS:
                if pc!=start and pc in known: break
                ins=next(iter(md.disasm(data[pc-sva:pc-sva+4],pc,count=1)),None)
                if ins is None: break
                visited.add(pc); count+=1; nxt=pc+ins.size; mn=ins.mnemonic.lower()
                imm=int(ins.operands[0].imm) if ins.operands and ins.operands[0].type==ARM64_OP_IMM else None
                if mn in ("bl","blr"):
                    targets=by_va.get(imm,[]) if mn=="bl" and imm is not None else []
                    calls.append({"callsite":hex(pc),"instruction":ins.mnemonic+" "+ins.op_str,
                                  "call_kind":"direct" if mn=="bl" else "indirect",
                                  "target_va":hex(imm) if imm is not None and mn=="bl" else None,
                                  "resolved_targets":[{"namespace":t["namespace"],"owner":t["owner"],"name":t["name"],"declaration":t["declaration"]} for t in targets]})
                    pc=nxt; continue
                if mn in ("br","braa","brab"):
                    branches.append({"address":hex(pc),"kind":"indirect_tail_branch","instruction":ins.mnemonic+" "+ins.op_str}); break
                if ins.group(CS_GRP_RET): break
                if mn=="b" and imm is not None:
                    branches.append({"address":hex(pc),"kind":"direct_branch","target":hex(imm)})
                    queue.append(imm); break
                if (mn.startswith("b.") or mn in ("cbz","cbnz","tbz","tbnz")) and imm is not None:
                    branches.append({"address":hex(pc),"kind":"conditional_branch","target":hex(imm)})
                    queue.append(imm); pc=nxt; continue
                pc=nxt
        reports.append({
            "method":{"namespace":m["namespace"],"owner":m["owner"],"name":m["name"],
                      "rva":hex(m["rva"]),"va":hex(m["va"]),"declaration":m["declaration"]},
            "status":"bounded_cfg_scanned","decoded_instruction_count":count,
            "direct_call_count":sum(c["call_kind"]=="direct" for c in calls),
            "resolved_direct_call_count":sum(bool(c["resolved_targets"]) for c in calls),
            "indirect_call_count":sum(c["call_kind"]=="indirect" for c in calls),
            "calls":calls,"branches":branches
        })
report={
 "title":"Unity startup and scene-transition native call trace",
 "architecture":"Android ARM64 IL2CPP",
 "selected_method_count":len(selected),
 "selected_owner_method_counts":{namespace+"::"+owner:sum(1 for m in selected if (m["namespace"],m["owner"])==(namespace,owner)) for namespace,owner in sorted({(m["namespace"],m["owner"]) for m in selected})},
 "methods":reports,
 "summary":{
  "methods_scanned":sum(x["status"]=="bounded_cfg_scanned" for x in reports),
  "decoded_instructions":sum(x.get("decoded_instruction_count",0) for x in reports),
  "direct_calls":sum(x.get("direct_call_count",0) for x in reports),
  "resolved_direct_calls":sum(x.get("resolved_direct_call_count",0) for x in reports),
  "indirect_calls":sum(x.get("indirect_call_count",0) for x in reports),
  "scene_api_calls":[
   {"caller":x["method"]["owner"]+"."+x["method"]["name"],"call":c}
   for x in reports for c in x.get("calls",[])
   if any(t["owner"] in ("SceneManager","AsyncOperation","LegacySceneLifetime") or
          t["name"] in ("LoadScene","LoadSceneAsync","RegisterSceneLoaded","OnSceneLoaded","BindLegacyApp")
          for t in c["resolved_targets"])
  ]
 },
 "limitations":[
  "Only selected startup/transition methods are scanned with bounded recursive control-flow traversal.",
  "Direct BL targets are matched to Il2CppDumper metadata method starts; unresolved calls may target runtime, generic, or external code.",
  "Indirect calls and branches are recorded but not resolved.",
  "Static reachability does not prove a call executes in a particular play session.",
  "RVA and machine code are from Android ARM64 and cannot be reused as iOS executable code."
 ]
}
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps(report["summary"],ensure_ascii=False,indent=2))
