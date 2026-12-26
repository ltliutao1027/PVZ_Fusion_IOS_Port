#!/usr/bin/env python3
"""Fast ARM64 BL cross-reference scan for Unity startup/event methods."""
import bisect, json, re, struct, sys
from collections import Counter, defaultdict
from pathlib import Path
from elftools.elf.elffile import ELFFile

DUMP=Path("work/il2cpp-dump/dump.cs")
BINARY=Path("work/il2cpp-input/libil2cpp.so")
OUT=Path("unity-startup-global-callers-report.json")
MAX_WORDS=60_000_000
MAX_HITS=10_000
PROGRESS_EVERY=5_000_000
EVENT_NAMES={"add_sceneLoaded","remove_sceneLoaded","add_quitting","remove_quitting","add_activeSceneChanged","remove_activeSceneChanged"}
MANAGER_OWNERS={"LegacySceneLifetime","GameAPP","UIManager","AudioManager","CursorManager","LevelManager"}
METHOD_NAMES={"RegisterSceneLoaded","OnSceneLoaded","BindLegacyApp","OnDestroy","OnApplicationQuit","SaveOnce","Awake","Start","InitManagers","Initialize","Active","Clear",".ctor",".cctor"}

def parse_methods(source):
    result=[]; owner=""; namespace=""; pending=None
    for line_no,line in enumerate(source.splitlines(),1):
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
            if mm: result.append({"namespace":namespace,"owner":owner,"name":mm.group(1),"rva":pending,"declaration":decl,"dump_line":line_no})
            pending=None
        elif decl and not decl.startswith("//"): pending=None
    return result

def signed26(value):
    return value-(1<<26) if value&(1<<25) else value

def main():
    if not DUMP.is_file() or not BINARY.is_file(): raise SystemExit("Missing IL2CPP dump or Android ARM64 binary")
    methods=parse_methods(DUMP.read_text(encoding="utf-8",errors="replace"))
    if not methods: raise SystemExit("No RVA-annotated IL2CPP methods parsed")
    hits=[]; words_scanned=0; bytes_scanned=0; capped=False
    with BINARY.open("rb") as f:
        elf=ELFFile(f)
        if elf.elfclass!=64 or elf["e_machine"]!="EM_AARCH64": raise SystemExit("Expected Android AArch64 IL2CPP binary")
        loads=[s for s in elf.iter_segments() if s["p_type"]=="PT_LOAD"]
        if not loads: raise SystemExit("No ELF PT_LOAD segments found")
        base=min(int(s["p_vaddr"]) for s in loads)
        executable=[s for s in loads if s["p_flags"]&1]
        for m in methods: m["va"]=base+m["rva"]
        targets=defaultdict(list)
        for m in methods:
            if m["name"] in EVENT_NAMES or (m["owner"] in MANAGER_OWNERS and m["name"] in METHOD_NAMES): targets[m["va"]].append(m)
        target_by_va=dict(targets)
        if not target_by_va: raise SystemExit("No event or manager target methods found in metadata")
        ordered=sorted(methods,key=lambda m:m["va"]); starts=[m["va"] for m in ordered]
        print(f"Targets: {len(target_by_va)}; executable segments: {len(executable)}; optimized BL scan budget: {MAX_WORDS:,} words",flush=True)
        for seg_index,seg in enumerate(executable,1):
            data=seg.data(); seg_va=int(seg["p_vaddr"]); bytes_scanned+=len(data)
            aligned_len=len(data)-(len(data)%4)
            print(f"Scanning segment {seg_index}/{len(executable)} ({aligned_len:,} aligned bytes)",flush=True)
            for offset,(word,) in enumerate(struct.iter_unpack("<I",data[:aligned_len])):
                words_scanned+=1
                # AArch64 BL immediate encoding: bits 31..26 are 100101.
                opcode=word & 0xFC000000
                # AArch64 B (tail branch) and BL (call) share imm26 target encoding.
                if opcode in (0x14000000,0x94000000):
                    imm26=word & 0x03FFFFFF
                    dest=seg_va+offset*4+(signed26(imm26)<<2)
                    if dest in target_by_va:
                        callsite=seg_va+offset*4
                        idx=bisect.bisect_right(starts,callsite)-1
                        candidate=ordered[idx] if idx>=0 else None
                        caller=None
                        if candidate and callsite-candidate["va"]<=0x20000:
                            caller={k:candidate[k] for k in ("namespace","owner","name","rva","declaration")}
                            caller["rva"]=hex(caller["rva"])
                        call_kind="bl" if opcode==0x94000000 else "b_tail"
                        for target in target_by_va[dest]:
                            hits.append({"callsite":hex(callsite),"call_kind":call_kind,"target":{"namespace":target["namespace"],"owner":target["owner"],"name":target["name"],"rva":hex(target["rva"])},"caller":caller,"instruction":call_kind+" "+hex(dest)})
                            if len(hits)>=MAX_HITS:
                                capped=True; break
                if words_scanned%PROGRESS_EVERY==0:
                    print(f"Progress: {words_scanned:,} words; {len(hits):,} hits",flush=True)
                if words_scanned>=MAX_WORDS or capped:
                    capped=True; break
            if capped:
                print("Scan limit reached; preserving partial results.",flush=True)
                break
    unique={(h["callsite"],h["target"]["namespace"],h["target"]["owner"],h["target"]["name"]):h for h in hits}
    hits=list(unique.values()); by_target=defaultdict(list)
    for h in hits: by_target[h["target"]["owner"]+"."+h["target"]["name"]].append(h)
    edges=Counter()
    for h in hits:
        c=h.get("caller")
        if c and c["owner"] in MANAGER_OWNERS and h["target"]["owner"] in MANAGER_OWNERS:
            edges[c["owner"]+"."+c["name"]+" -> "+h["target"]["owner"]+"."+h["target"]["name"]]+=1
    report={"title":"Fast whole-binary startup event and manager caller cross-reference","architecture":"Android ARM64 IL2CPP",
      "scan":{"executable_bytes":bytes_scanned,"aligned_words_scanned":words_scanned,"metadata_methods":len(methods),"target_method_addresses":len(target_by_va),"limit_reached":capped,"complete":not capped},
      "target_call_counts":dict(sorted((k,len(v)) for k,v in by_target.items())),
      "call_kind_counts":dict(sorted(Counter(h.get("call_kind","bl") for h in hits).items())),
      "event_registration_evidence":{n:by_target.get(n,[]) for n in sorted(EVENT_NAMES)},
      "manager_lifecycle_callers":{n:by_target[n] for n in sorted(by_target) if n.split(".")[-1] in METHOD_NAMES and n.split(".")[0] in MANAGER_OWNERS},
      "manager_to_manager_edges":[{"edge":k,"call_count":v} for k,v in sorted(edges.items())],"all_hits":hits,
      "limitations":["Only direct AArch64 BL immediate calls to exact metadata method-start addresses are resolved.","Caller attribution is a nearest-preceding-RVA candidate, not proof of method ownership.","Indirect calls, runtime thunks, generic sharing, delegates and vtables are not resolved.","A static callsite does not prove runtime execution.","A bounded scan may be incomplete when limit_reached is true.","Android ARM64 addresses cannot be reused as iOS code."]}
    OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"scan":report["scan"],"target_call_counts":report["target_call_counts"],"manager_to_manager_edges":len(report["manager_to_manager_edges"])},ensure_ascii=False,indent=2),flush=True)

if __name__=="__main__":
    try: main()
    except Exception as exc:
        print(f"Global caller scan failed: {type(exc).__name__}: {exc}",file=sys.stderr,flush=True)
        raise
