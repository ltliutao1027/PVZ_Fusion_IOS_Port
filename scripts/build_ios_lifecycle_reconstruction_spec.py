#!/usr/bin/env python3
"""Build an implementation-oriented lifecycle handoff from verified Android static evidence."""
import json,re
from pathlib import Path

FILES={
 "dump":Path("work/il2cpp-dump/dump.cs"),
 "startup":Path("unity-startup-chain-report.json"),
 "native":Path("unity-startup-native-call-report.json"),
 "deep":Path("unity-startup-lifecycle-deep-report.json"),
 "bind":Path("unity-startup-bind-save-correlation-report.json"),
 "scene":Path("unity-scene-reconstruction-report.json"),
 "bridge":Path("unity-scene-il2cpp-bridge-report.json"),
}
for k,p in FILES.items():
 if not p.is_file(): raise SystemExit(f"Missing {k} input: {p}")
dump=FILES["dump"].read_text(encoding="utf-8",errors="replace")
data={k:json.loads(p.read_text(encoding="utf-8")) for k,p in FILES.items() if k!="dump"}

def class_block(name):
 m=re.search(r"\b(?:public|private|internal|protected)\s+(?:(?:sealed|abstract|static)\s+)*class\s+"+re.escape(name)+r"\b",dump)
 if not m:return ""
 start=dump.find("{",m.start()); depth=0
 for i in range(start,len(dump)):
  if dump[i]=="{":depth+=1
  elif dump[i]=="}":
   depth-=1
   if depth==0:return dump[start+1:i]
 return ""

def declarations(name):
 b=class_block(name)
 methods=[]
 for m in re.finditer(r"// RVA: (0x[0-9A-Fa-f]+).*?\n\s*(?:\[[^\n]+\]\s*\n\s*)*([^\n]+\([^\n]*\)\s*\{\s*\})",b):
  methods.append({"rva":m.group(1),"declaration":m.group(2).strip()})
 fields=[]
 in_fields=False
 for line in b.splitlines():
  t=line.strip()
  if t=="// Fields":in_fields=True;continue
  if t=="// Properties" or t=="// Methods":in_fields=False
  if in_fields and t and not t.startswith("//"):fields.append(t)
 return {"fields":fields,"methods":methods}

deep=data["deep"]
bind=data["bind"]
native=data["native"]
def method(owner,name):
 return next((x for x in deep.get("methods",[]) if x.get("method",{}).get("owner")==owner and x.get("method",{}).get("name")==name),None)
def calls(owner,name):
 m=method(owner,name)
 if not m:return []
 out=[]
 for c in m.get("calls",[]):
  ts=c.get("resolved_targets",[])
  out.append({"site":c.get("callsite"),"instruction":c.get("instruction"),
              "targets":[(t.get("namespace","")+"."+t.get("owner","")+"."+t.get("name","")).strip(".") for t in ts]})
 return out

legacy=declarations("GameAPP")
save=declarations("SaveInfo")
lifetime=declarations("LegacySceneLifetime")
newapp=declarations("GameAPP") # namespace distinction recorded below from exact native report
bind_calls=calls("LegacySceneLifetime","BindLegacyApp")
save_lifecycle=deep.get("save_lifecycle",{})
scene_gate=deep.get("scene_gate",{})
startup_methods=[]
for owner,name in [("MainMenu","ToNewPvz"),("GameAPP","Awake"),("GameAPP","Start"),
                   ("GameAPP","InitManagers"),("LegacySceneLifetime","RegisterSceneLoaded"),
                   ("LegacySceneLifetime","OnSceneLoaded"),("LegacySceneLifetime","BindLegacyApp")]:
 m=method(owner,name)
 if m: startup_methods.append({"owner":owner,"name":name,"rva":m.get("method",{}).get("rva"),"resolved_calls":calls(owner,name)})

report={
 "title":"PVZ Fusion iOS port — lifecycle reconstruction handoff",
 "source_platform":"Android ARM64 IL2CPP",
 "evidence_scope":"Static analysis of the Android binary, metadata, serialized Unity scenes and AssetRipper exports; not an iOS runtime test.",
 "confirmed_scene_flow":[
  {"step":1,"event":"RuntimeInitializeOnLoad","method":"NewPVZ.LegacySceneLifetime.RegisterSceneLoaded","evidence":"BeforeSceneLoad registration; removes prior sceneLoaded handler then adds its callback."},
  {"step":2,"event":"Legacy menu transition","method":"MainMenu.ToNewPvz","evidence":"Calls SceneManager.LoadScene(1); build index 1 maps to Assets/ANewPVZ/NewPVZ.unity."},
  {"step":3,"event":"Scene callback","method":"NewPVZ.LegacySceneLifetime.OnSceneLoaded","evidence":"For LoadSceneMode.Single, compares Scene.get_path() with the new scene path candidate; matching scene calls BindLegacyApp."},
  {"step":4,"event":"Legacy object binding","method":"NewPVZ.LegacySceneLifetime.BindLegacyApp","evidence":"Reflection field lookup, scene migration, component lookup, delegate creation, quitting handler removal, lifecycle component creation."},
  {"step":5,"event":"Save on shutdown","method":"LegacySceneLifetime.OnApplicationQuit / OnDestroy -> SaveOnce","evidence":"Both callbacks branch to SaveOnce; SaveOnce clears delegate field before indirect invocation."}
 ],
 "scene_gate":{
  "mode_condition":scene_gate.get("mode_condition","LoadSceneMode.Single-only path check as decoded in prior report"),
  "target_scene_path":"Assets/ANewPVZ/NewPVZ.unity",
  "legacy_scene_path":"Assets/Scenes/Main.unity",
  "confidence":"High for decoded mode/equality branch; static string object identity was correlated by metadata declaration, not runtime."
 },
 "legacy_scene_components":{
  "GameAPP":legacy,
  "SaveInfo":save,
  "LegacySceneLifetime":lifetime,
  "key_fields":{
   "GameAPP.Instance":"static singleton reference at offset 0x0",
   "SaveInfo.Instance":"static singleton reference at offset 0x0",
   "SaveInfo.playerSavingAllowed":"instance bool at offset 0x20",
   "LegacySceneLifetime.savePlayerData":"instance Action at offset 0x20"
  }
 },
 "binding_pipeline":{
  "reflection":"Type.GetField(string) at RVA 0x3efbb60; candidate field GameAPP.Instance, string value not conclusively tied to the callsite.",
  "scene_migration":"SceneManager.MoveGameObjectToScene at RVA 0x3efbc24.",
  "component_lookup":"GameObject.GetComponent(string) at RVA 0x3efbc3c; candidate component SaveInfo.",
  "delegate_creation":"Delegate.CreateDelegate(Type, object, string, bool, bool) at RVA 0x3efbccc; candidate target SaveInfo.SavePlayerData (RVA 0x2470E34).",
  "lifecycle_component":"GameObject.AddComponent<object> generic-shared call at RVA 0x3efbd24; delegate stored at component offset 0x20. Concrete generic instantiation remains unresolved.",
  "confidence":"The call order and method signature strongly support SaveInfo.SavePlayerData, but static string-to-callsite linkage and exact generic type are not proven."
 },
 "save_semantics":{
  "save_method_candidate":"SaveInfo.SavePlayerData",
  "save_method_rva":"0x2470E34",
  "save_field":"LegacySceneLifetime.savePlayerData",
  "once_guard":"Clear delegate field before invocation; both OnApplicationQuit and OnDestroy route to SaveOnce.",
  "important_port_requirement":"Preserve at-most-once save behavior and do not call save twice when both shutdown callbacks occur."
 },
 "new_scene_bootstrap":{
  "manager_initialization":["UIManager","CursorManager","LevelManager","AudioManager"],
  "evidence":"NewPVZ.GameAPP.InitManagers creates these managers; AudioManager loads sound/music resources and creates AudioSource objects.",
  "known_dependencies":["Unity scene object hierarchy","serialized prefab/resource references","UnityEngine scene lifecycle","audio source/resource loading"]
 },
 "ios_reconstruction_requirements":[
  "Rebuild Unity project structure: Assets, ProjectSettings, Packages/manifest.json, scenes and prefabs; AssetRipper export alone is not a complete Unity project.",
  "Recreate or serialize Main.unity and NewPVZ.unity scene objects; current export has no recovered .unity scene or .prefab source files.",
  "Implement equivalent lifecycle bridge with BeforeSceneLoad registration, Single-mode scene-path gate, legacy GameAPP lookup, object migration and save callback binding.",
  "Port gameplay C# logic from IL2CPP evidence; Android ARM64 machine code and Android .so files are not reusable as iOS binaries.",
  "Replace Android native dependencies with iOS-compatible implementations and validate Unity package/plugin compatibility.",
  "Build on macOS with a matching Unity 2022.3.62f1c1 editor, generate Xcode project, configure signing, and test on a physical iPhone."
 ],
 "remaining_unknowns":[
  "Exact runtime string argument to Type.GetField and its relationship to GameAPP.Instance.",
  "Exact runtime string argument to GetComponent(string), though SaveInfo is the strongest candidate.",
  "Exact method-name string passed to Delegate.CreateDelegate, though SaveInfo.SavePlayerData is the strongest candidate.",
  "Concrete generic type passed to GameObject.AddComponent<object> and TryGetComponent<object> after IL2CPP generic sharing.",
  "Exact reflection FieldInfo target and scene object identity in live execution.",
  "iOS behavior has not been tested; all current native evidence comes from Android ARM64."
 ],
 "methods_inspected":startup_methods,
 "next_phase":"Start a minimal Unity iOS reconstruction scaffold and implement the verified lifecycle bridge as a separately testable module; keep uncertain reflection bindings configurable until resolved."
}
out=Path("ios-lifecycle-reconstruction-spec.json")
out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"output":str(out),"scene_flow_steps":len(report["confirmed_scene_flow"]),
 "startup_methods":len(startup_methods),"binding_calls":len(bind_calls),
 "unknowns":len(report["remaining_unknowns"]),"next_phase":report["next_phase"]},ensure_ascii=False,indent=2))
