#!/usr/bin/env python3
"""Find whole-binary direct callers of Unity scene events and startup manager methods."""
import bisect, json, re
from collections import Counter, defaultdict
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64 import ARM64_OP_IMM
from elftools.elf.elffile import ELFFile

DUMP=Path("work/il2cpp-dump/dump.cs")
BINARY=Path("work/il2cpp-input/libil2cpp.so")
OUT=Path("unity-startup-global-callers-report.json")
EVENT_NAMES={"add_sceneLoaded","remove_sceneLoaded","add_quitting","remove_quitting","add_activeSceneChanged","remove_activeSceneChanged"}
MANAGER_OWNERS={"LegacySceneLifetime","GameAPP","UIManager","AudioManager","CursorManager","LevelManager"}
LIFECYCLE_NAMES={"RegisterSceneLoaded","OnSceneLoaded","BindLegacyApp","OnDestroy","OnApplicationQuit","SaveOnce","Awake","Start","InitManagers","Initialize","Active","Clear",".ctor",".cctor"}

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
            if mm: methods.append({"namespace":namespace,"owner":owner,"name":mm.group(1),"rva":pending,"declaration":decl,"dump_line":line_no})
            pending=None
        elif decl and not decl.startswith("//"): pending=None
    return methods

if not DUMP.is_file() or not BINARY.is_file(): raise SystemExit("Missing IL2CPP dump or Android ARM64 binary")
methods=parse_methods(DUMP.read_text(encoding="utf-8",errors="replace"))
if not methods: raise SystemExit("No RVA-annotated IL2CPP methods parsed")
with BINARY.open("rb") as f:
    elf=ELFFile(f)
    if elf.elfclass!=64 or elf["e_machine"]!="EM_AARCH64": raise SystemExit("Expected Android AArch64 IL2CPP binary")
    loads=[s for s in elf.iter_segments() if s["p_type"]=="PT_LOAD"]
    base=min(int(s["p_vaddr"]) for s in loads)
    executable=[s for s in loads if s["p_flags"]&1]
    for m in methods: m["va"]=base+m["rva"]
    targets=defaultdict(list)
    for m in methods:
        if m["name"] in EVENT_NAMES or (m["owner"] in MANAGER_OWNERS and m["name"] in LIFECYCLE_NAMES): targets[m["va"]].append(m)
    target_by_va=dict(targets)
    if not target_by_va: raise SystemExit("No event or manager target methods found in metadata")
    sorted_methods=sorted(methods,key=lambda m:m["va"]); starts=[m["va"] for m in sorted_methods]
    md=Cs(CS_ARCH_ARM64,CS_MODE_ARM); md.detail=True
    hits=[]; scanned_instructions=0; scanned_bytes=0; capped=False
    MAX_INSTRUCTIONS=12000000
    MAX_HITS=10000
    PROGRESS_EVERY=1000000
    print(f"Targets: {len(target_by_va)}; executable segments: {len(executable)}; budget: {MAX_INSTRUCTIONS:,} instructions",flush=True)
    for seg_index,seg in enumerate(executable,1):
        data=seg.data(); seg_va=int(seg["p_vaddr"]); scanned_bytes+=len(data)
        print(f"Scanning executable segment {seg_index}/{len(executable)} ({len(data):,} bytes)",flush=True)
        for ins in md.disasm(data,seg_va):
            scanned_instructions+=1
            if scanned_instructions % PROGRESS_EVERY == 0:
                print(f"Progress: {scanned_instructions:,} instructions; {len(hits):,} hits",flush=True)
            if scanned_instructions >= MAX_INSTRUCTIONS or len(hits) >= MAX_HITS:
                capped=True
                break
            if ins.mnemonic.lower()!="bl" or not ins.operands or ins.operands[0].type!=ARM64_OP_IMM: continue
            target_va=int(ins.operands[0].imm)
            if target_va not in target_by_va: continue
            idx=bisect.bisect_right(starts,ins.address)-1
            caller=sorted_methods[idx] if idx>=0 else None
            caller_obj=None
            if caller and ins.address-caller["va"]<=0x20000:
                caller_obj={k:caller[k] for k in ("namespace","owner","name","rva","declaration")}
                caller_obj["rva"]=hex(caller_obj["rva"])
            for target in target_by_va[target_va]:
                hits.append({"callsite":hex(ins.address),"target":{"namespace":target["namespace"],"owner":target["owner"],"name":target["name"],"rva":hex(target["rva"])},"caller":caller_obj,"instruction":ins.mnemonic+" "+ins.op_str})
        if capped:
            print("Scan budget reached; preserving partial results.",flush=True)
            break
unique={(h["callsite"],h["target"]["namespace"],h["target"]["owner"],h["target"]["name"]):h for h in hits}
hits=list(unique.values()); by_target=defaultdict(list)
for h in hits: by_target[h["target"]["owner"]+"."+h["target"]["name"]].append(h)
owner_edges=Counter()
for h in hits:
    c=h.get("caller")
    if c and c["owner"] in MANAGER_OWNERS and h["target"]["owner"] in MANAGER_OWNERS:
        owner_edges[c["owner"]+"."+c["name"]+" -> "+h["target"]["owner"]+"."+h["target"]["name"]]+=1
report={"title":"Whole-binary startup event and manager caller cross-reference","architecture":"Android ARM64 IL2CPP",
 "scan":{"executable_bytes":scanned_bytes,"decoded_instructions":scanned_instructions,"metadata_methods":len(methods),"target_method_addresses":len(target_by_va),"budget_reached":capped,"complete":not capped},
 "target_call_counts":dict(sorted((k,len(v)) for k,v in by_target.items())),
 "event_registration_evidence":{n:by_target.get(n,[]) for n in sorted(EVENT_NAMES)},
 "manager_lifecycle_callers":{n:by_target[n] for n in sorted(by_target) if n.split(".")[-1] in LIFECYCLE_NAMES and n.split(".")[0] in MANAGER_OWNERS},
 "manager_to_manager_edges":[{"edge":k,"call_count":v} for k,v in sorted(owner_edges.items())],
 "all_hits":hits,
 "limitations":["Only direct ARM64 BL instructions with exact metadata method-start targets are resolved.","Caller attribution uses nearest preceding metadata RVA within 0x20000 bytes; it is a candidate, not proof of method ownership.","Indirect calls, runtime thunks, generic sharing, delegates and vtables are not resolved.","A static callsite does not prove execution in every play session.","All addresses/instructions are Android ARM64 and cannot be reused as iOS code.","A bounded scan may be incomplete when budget_reached is true."]}
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"scan":report["scan"],"target_call_counts":report["target_call_counts"],"manager_to_manager_edges":len(report["manager_to_manager_edges"])},ensure_ascii=False,indent=2),flush=True)
