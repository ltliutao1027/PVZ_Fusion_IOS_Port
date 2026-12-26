#!/usr/bin/env python3
"""Correlate LegacySceneLifetime reflection/delegate arguments with IL2CPP metadata."""
import json, re, struct
from pathlib import Path

DUMP=Path("work/il2cpp-dump/dump.cs")
META=Path("work/il2cpp-input/global-metadata.dat")
NATIVE=Path("unity-startup-native-call-report.json")
ARGS=Path("unity-startup-argument-flow-report.json")
DEEP=Path("unity-startup-lifecycle-deep-report.json")
OUT=Path("unity-startup-bind-save-correlation-report.json")
for p in (DUMP,META,NATIVE,ARGS,DEEP):
    if not p.is_file(): raise SystemExit(f"Missing required input: {p}")
dump=DUMP.read_text(encoding="utf-8",errors="replace")
native=json.loads(NATIVE.read_text(encoding="utf-8"))
args=json.loads(ARGS.read_text(encoding="utf-8"))
deep=json.loads(DEEP.read_text(encoding="utf-8"))

def extract_class(name):
    patterns=[rf"public class {re.escape(name)}\b",rf"public sealed class {re.escape(name)}\b",
              rf"private sealed class {re.escape(name)}\b"]
    m=next((re.search(p,dump) for p in patterns if re.search(p,dump)),None)
    if not m: return ""
    start=dump.find("{",m.start())
    depth=0
    for i in range(start,len(dump)):
        if dump[i]=="{": depth+=1
        elif dump[i]=="}":
            depth-=1
            if depth==0: return dump[start+1:i]
    return ""

def fields_and_methods(block):
    fields=[]; methods=[]
    section=""
    for line in block.splitlines():
        t=line.strip()
        if t=="// Fields": section="fields"; continue
        if t=="// Properties": section="properties"; continue
        if t=="// Methods": section="methods"; continue
        if t.startswith("// RVA:"):
            pending=t
            continue
        if section=="fields" and t and not t.startswith("//"):
            fields.append(t)
        if section=="methods" and t and not t.startswith("//"):
            if "(" in t and ")" in t:
                methods.append({"declaration":t,"rva":pending if "pending" in locals() else None})
                pending=None
    return fields,methods

gameapp=extract_class("GameAPP")
saveinfo=extract_class("SaveInfo")
game_fields,game_methods=fields_and_methods(gameapp)
save_fields,save_methods=fields_and_methods(saveinfo)
save_player=[m for m in save_methods if "SavePlayerData(" in m["declaration"]]
game_instance=[x for x in game_fields if re.search(r"\bInstance\s*;",x)]

# Parse the metadata string-literal table (Il2CppGlobalMetadataHeader v24+ layout).
strings=[]
with META.open("rb") as f:
    header=f.read(16)
    magic,version,lit_off,lit_count=struct.unpack("<4I",header)
    if magic!=0xFAB11BAF: raise SystemExit("Unexpected IL2CPP metadata magic")
    f.seek(16)
    lit_data_off,lit_data_count=struct.unpack("<2I",f.read(8))
    f.seek(lit_off)
    entries=[struct.unpack("<II",f.read(8)) for _ in range(lit_count//8)]
    for length,index in entries:
        if length>0 and length<4096 and index+length<=lit_data_count:
            f.seek(lit_data_off+index)
            raw=f.read(length)
            try: value=raw.decode("utf-8")
            except UnicodeDecodeError: continue
            if any(k.lower() in value.lower() for k in
                   ("GameAPP","SaveInfo","SavePlayerData","Instance","LegacySceneLifetime")):
                strings.append(value)
strings=sorted(set(strings))

# Pull exact relevant callsites and their argument-register context from the reports.
bind=next((m for m in native.get("methods",[]) if
           m.get("method",{}).get("owner")=="LegacySceneLifetime" and
           m.get("method",{}).get("name")=="BindLegacyApp"),{})
wanted=[]
for c in bind.get("calls",[]):
    names=[t.get("owner","")+"."+t.get("name","") for t in c.get("resolved_targets",[])]
    if any(x in ("GameObject.GetComponent","Delegate.CreateDelegate","Type.GetField") for x in names):
        wanted.append({"callsite":c.get("callsite"),"instruction":c.get("instruction"),"targets":names})
arg_rows=[]
for row in args.get("calls",[]):
    if row.get("caller")=="LegacySceneLifetime.BindLegacyApp":
        if any(x in " ".join(row.get("resolved_targets",[])) for x in
               ("GetComponent","CreateDelegate","GetField")):
            arg_rows.append(row)

report={
 "title":"Legacy scene bind and save delegate metadata correlation",
 "architecture":"Android ARM64 IL2CPP static analysis",
 "reflection_field":{
   "legacy_GameAPP_static_fields":game_instance,
   "candidate":"Instance",
   "confidence":"candidate only: GameAPP has a static Instance field and BindLegacyApp calls Type.GetField; the runtime string argument is not yet decoded"
 },
 "component_lookup":{
   "api":"GameObject.GetComponent(string)",
   "callsite":"0x3efbc3c",
   "candidate_component":"SaveInfo",
   "evidence":["SaveInfo is a MonoBehaviour with a public static Instance field.",
               "SaveInfo declares public void SavePlayerData(), a no-argument instance method compatible with System.Action.",
               "The following Delegate.CreateDelegate call uses the object returned by GetComponent as its target."],
   "confidence":"strong candidate, not exact proof: runtime type-name string at the GetComponent callsite is loaded through a static cell whose value is not yet resolved"
 },
 "save_delegate":{
   "api":"Delegate.CreateDelegate(Type, object, string, bool, bool)",
   "callsite":"0x3efbccc",
   "candidate_target_method":"SaveInfo.SavePlayerData",
   "candidate_method_rva":"0x2470E34",
   "evidence":["SaveInfo.SavePlayerData has an instance, parameterless void signature matching Action.",
               "CreateDelegate receives the component lookup result as its target object.",
               "The method-name argument is loaded from a static cell; its actual string value is not yet decoded."],
   "confidence":"strong candidate, not exact proof"
 },
 "save_once":{
   "method":"LegacySceneLifetime.SaveOnce",
   "behavior":"Loads savePlayerData from this+0x20, clears the field before invocation, checks for null, then branches through the delegate method pointer.",
   "quit_and_destroy":"OnApplicationQuit and OnDestroy both tail-branch to SaveOnce.",
   "interpretation":"Clear-before-invoke prevents duplicate execution when both lifecycle paths run."
 },
 "metadata_string_candidates":strings,
 "relevant_bind_calls":wanted,
 "argument_register_context":arg_rows,
 "class_declarations":{
   "GameAPP_fields":game_fields,
   "SaveInfo_fields":save_fields,
   "SaveInfo_SavePlayerData":save_player
 },
 "limitations":[
   "Static Android ARM64 evidence only; no iOS runtime validation.",
   "The static-cell contents supplying Type.GetField, GetComponent(string), and Delegate.CreateDelegate method-name strings have not yet been resolved.",
   "Candidate SaveInfo.SavePlayerData is supported by type/signature and call ordering but must not be treated as a proven runtime binding until those strings are mapped."
 ]
}
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"report":str(OUT),"GameAPP_Instance_fields":len(game_instance),
                  "SaveInfo_SavePlayerData_candidates":len(save_player),
                  "metadata_string_candidates":len(strings),
                  "relevant_bind_calls":len(wanted),"argument_contexts":len(arg_rows)},ensure_ascii=False,indent=2))
