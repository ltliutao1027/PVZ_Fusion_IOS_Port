#!/usr/bin/env python3
"""Metadata-correlated, bounded ARM64 reconstruction of Unity startup lifecycle."""
import json, re
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM, CS_GRP_RET
from elftools.elf.elffile import ELFFile

TRACE=Path("unity-startup-native-call-report.json")
BINARY=Path("work/il2cpp-input/libil2cpp.so")
DUMP=Path("work/il2cpp-dump/dump.cs")
OUT=Path("unity-startup-lifecycle-deep-report.json")
FOCUS={"RegisterSceneLoaded","OnSceneLoaded","BindLegacyApp","OnApplicationQuit","OnDestroy","SaveOnce"}
HELPER=0x3015244
MAX_INS=320

for p in (TRACE,BINARY,DUMP):
    if not p.is_file(): raise SystemExit(f"Missing required input: {p}")
trace=json.loads(TRACE.read_text(encoding="utf-8"))
dump=DUMP.read_text(encoding="utf-8",errors="replace")

# Il2CppDumper records generic method bodies in RVA / |-MethodName form.
helper_match=re.search(r"\|-RVA:\s*0x3015244[^\n]*\n\s*\|-([^\n]+)",dump,re.I)
helper_name=helper_match.group(1).strip() if helper_match else None
legacy_match=re.search(r"class LegacySceneLifetime\s*:\s*MonoBehaviour.*?\n\}",dump,re.S)
legacy_block=legacy_match.group(0) if legacy_match else ""
scene_constants={}
for name in ("legacyScenePath","newScenePath"):
    m=re.search(rf"private const string {name}\s*=\s*\"([^\"]+)\"",legacy_block)
    if m: scene_constants[name]=m.group(1)

# Extract relevant field declarations from dump.cs for legacy/new app and save ownership.
def class_block(name):
    marker=f"class {name} "
    start=dump.find(marker)
    if start < 0: return ""
    brace=dump.find("{",start)
    end=dump.find("\\n}",brace)
    return dump[brace+1:end] if brace >= 0 and end >= 0 else ""
def field_declarations(block):
    fields=[]
    in_fields=False
    for line in block.splitlines():
        if line.strip()=="// Fields": in_fields=True; continue
        if line.strip()=="// Properties" or line.strip()=="// Methods": in_fields=False
        if in_fields and line.strip() and not line.strip().startswith("//"): fields.append(line.strip())
    return fields
legacy_fields=field_declarations(legacy_block)
gameapp_block=class_block("GameAPP")
gameapp_fields=field_declarations(gameapp_block)
saveinfo_block=class_block("SaveInfo")
saveinfo_fields=field_declarations(saveinfo_block)

with BINARY.open("rb") as f:
    elf=ELFFile(f)
    if elf.elfclass!=64 or elf["e_machine"]!="EM_AARCH64":
        raise SystemExit("Expected Android AArch64 IL2CPP binary")
    segs=[s for s in elf.iter_segments() if s["p_type"]=="PT_LOAD" and s["p_flags"]&1]
    md=Cs(CS_ARCH_ARM64,CS_MODE_ARM); md.detail=True

    def segment_for(va):
        return next((s for s in segs if int(s["p_vaddr"])<=va<int(s["p_vaddr"])+int(s["p_filesz"])),None)

    def decode_linear(start, limit=MAX_INS):
        seg=segment_for(start)
        if seg is None: return {"status":"outside_executable_segment","start":hex(start),"instructions":[]}
        data=seg.data(); off=start-int(seg["p_vaddr"]); out=[]
        for ins in md.disasm(data[off:min(len(data),off+limit*4)],start):
            try:
                reads,writes=ins.regs_access()
                reads=[ins.reg_name(x) for x in reads]; writes=[ins.reg_name(x) for x in writes]
            except Exception: reads=[]; writes=[]
            out.append({"address":hex(ins.address),"instruction":ins.mnemonic+" "+ins.op_str,
                        "registers_read":reads,"registers_written":writes})
            if ins.group(CS_GRP_RET): break
            # Only stop at an unconditional control transfer; conditional branches retain fall-through.
            if ins.mnemonic.lower() in ("b","br","braa","brab"): break
        return {"status":"decoded","start":hex(start),"instruction_count":len(out),"instructions":out}

    # Walk helper basic blocks rather than stopping at the first branch. Bounded to avoid runaway CFGs.
    def decode_cfg(start,max_blocks=24,max_ins_per_block=48):
        pending=[start]; seen=set(); blocks=[]
        while pending and len(blocks)<max_blocks:
            addr=pending.pop(0)
            if addr in seen: continue
            seen.add(addr); seg=segment_for(addr)
            if seg is None: continue
            data=seg.data(); off=addr-int(seg["p_vaddr"]); insns=[]; end_kind=None
            for ins in md.disasm(data[off:min(len(data),off+max_ins_per_block*4)],addr):
                insns.append({"address":hex(ins.address),"instruction":ins.mnemonic+" "+ins.op_str})
                mn=ins.mnemonic.lower()
                if ins.group(CS_GRP_RET): end_kind="return"; break
                if mn in ("b","br","braa","brab"):
                    end_kind="unconditional_branch"
                    if mn=="b" and ins.operands and ins.operands[0].type==2: pending.append(ins.operands[0].imm)
                    break
                if mn.startswith("b.") or mn in ("cbz","cbnz","tbz","tbnz"):
                    end_kind="conditional_branch"
                    if ins.operands and ins.operands[-1].type==2: pending.append(ins.operands[-1].imm)
                    pending.append(ins.address+4)
                    break
            blocks.append({"start":hex(addr),"end_kind":end_kind,"instructions":insns})
        return {"entry":hex(start),"block_count":len(blocks),"blocks":blocks,"unvisited_targets":len(pending)}

    methods=[]
    for item in trace.get("methods",[]):
        m=item.get("method",{})
        if m.get("owner")=="LegacySceneLifetime" and m.get("name") in FOCUS:
            start=int(m["va"],16) if isinstance(m.get("va"),str) else int(m.get("va",m.get("rva","0")),16)
            methods.append({"method":m,"calls":item.get("calls",[]),"branches":item.get("branches",[]),
                            "linear_disassembly":decode_linear(start)})
    helper_cfg=decode_cfg(HELPER)

# Explicitly summarize the branch gate visible in OnSceneLoaded.
on_loaded=next((x for x in methods if x["method"].get("name")=="OnSceneLoaded"),{})
ins=on_loaded.get("linear_disassembly",{}).get("instructions",[])
gate={"mode_register":"w19 (copied from method argument w1)",
      "mode_check":"cbnz w19 branches around scene-path check; path comparison therefore runs when mode == 0",
      "scene_path_check":"Scene.get_path() result is compared with a static string via System.String.op_Equality",
      "bind_condition":"when equality result bit 0 is set, BindLegacyApp(scene) is called; false result skips binding",
      "candidate_matching_constant":"newScenePath",
      "candidate_path_value":scene_constants.get("newScenePath"),
      "confidence":"high for mode==0 and equality-gated bind; candidate path identity inferred from lifecycle context, not yet mapped from the runtime string object"}
bind=next((x for x in methods if x["method"].get("name")=="BindLegacyApp"),None)
bind_ops=[]
for c in (bind or {}).get("calls",[]):
    resolved=c.get("resolved_targets",[])
    for t in resolved:
        bind_ops.append({"callsite":c.get("callsite"),"target":f'{t.get("namespace","")}::{t.get("owner","")}.{t.get("name","")}',
                         "declaration":t.get("declaration")})

report={
 "title":"Metadata-correlated Unity startup lifecycle and delegate provenance",
 "architecture":"Android ARM64 IL2CPP",
 "metadata_correlations":{
   "helper_rva":hex(HELPER),"helper_method_from_dump":helper_name,
   "legacy_scene_path":scene_constants.get("legacyScenePath"),
   "new_scene_path":scene_constants.get("newScenePath"),
   "helper_identification_confidence":"exact RVA-to-generic-method match in Il2CppDumper dump.cs" if helper_name else "unresolved"
 },
 "delegate_binding":{
   "registration_method":"NewPVZ.LegacySceneLifetime.RegisterSceneLoaded",
   "constructor_callsite":"0x3efb8c0 and 0x3efb8f8",
   "constructor":"UnityAction<Scene, Int32Enum>..ctor" if helper_name=="UnityAction<Scene, Int32Enum>..ctor" else helper_name,
   "callback_candidate":"NewPVZ.LegacySceneLifetime.OnSceneLoaded(Scene, LoadSceneMode)",
   "evidence":"RegisterSceneLoaded passes the delegate constructor's method-info argument from a static cell; constructor RVA matches UnityAction<Scene, Int32Enum>..ctor; event add_sceneLoaded accepts UnityAction<Scene, LoadSceneMode>.",
   "confidence":"strong static evidence; exact static-cell-to-method metadata pointer not independently decoded"
 },
 "scene_gate":gate,
 "bind_legacy_app_resolved_calls":bind_ops,
 "type_field_correlations":{
   "LegacySceneLifetime":legacy_fields,
   "legacy_GameAPP_static_fields":[x for x in gameapp_fields if "Instance" in x or "canvas" in x or "board" in x],
   "SaveInfo_fields":[x for x in saveinfo_fields if "Instance" in x or "LAST_SAVE_KEY" in x or "playerSavingAllowed" in x]
 },
 "save_lifecycle":{
   "field":"LegacySceneLifetime.savePlayerData : Action (instance offset 0x20)",
   "quit_callback":"OnApplicationQuit calls SaveOnce (tail branch at 0x3efbd68)",
   "destroy_callback":"OnDestroy calls SaveOnce (tail branch at 0x3efbda0)",
   "save_once_method_included":"SaveOnce" in {x["method"].get("name") for x in methods},
   "interpretation":"The same save delegate is protected by both application-quit and component-destroy paths; exact delegate target method string still requires metadata/string-object resolution."
 },
 "methods":methods,
 "delegate_constructor_cfg":helper_cfg,
 "analysis_notes":[
   "The helper RVA is matched against Il2CppDumper generic-method annotations; this identifies the helper as the UnityAction<Scene, Int32Enum> constructor.",
   "OnSceneLoaded checks LoadSceneMode argument for zero, obtains Scene.path, compares it with a static string, and calls BindLegacyApp only on equality.",
   "newScenePath is the likely compared string because binding is the new-scene handoff; the static string object's identity is not yet directly resolved.",
   "BindLegacyApp resolved calls are metadata-backed native call targets; reflection-derived component type and exact legacy object identity still need data-flow resolution.",
   "This is static Android ARM64 analysis, not runtime validation or iOS machine code."
 ]
}
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"report":str(OUT),"focused_methods":len(methods),"helper_method":helper_name,
 "helper_cfg_blocks":helper_cfg["block_count"],"scene_constants":scene_constants,
 "bind_resolved_call_count":len(bind_ops)},ensure_ascii=False,indent=2))
