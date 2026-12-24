#!/usr/bin/env python3
"""Bridge recovered scene MonoBehaviour scripts to IL2CPP dump.cs declarations."""
import json, re
from collections import Counter
from pathlib import Path

SCENE = Path("unity-scene-reconstruction-report.json")
DUMP = Path("work/il2cpp-dump/dump.cs")
OUT = Path("unity-scene-il2cpp-bridge-report.json")

if not SCENE.is_file(): raise SystemExit(f"Missing {SCENE}")
if not DUMP.is_file(): raise SystemExit(f"Missing {DUMP}")
scene=json.loads(SCENE.read_text(encoding="utf-8"))
dump=DUMP.read_text(encoding="utf-8",errors="replace")

type_re=re.compile(r"(?m)^// Namespace: ?([^\n]*)\n(?P<body>.*?)(?=^// Namespace: ?[^\n]*\n|\Z)",re.S|re.M)
method_re=re.compile(r"(?m)^\s*// RVA: (0x[0-9A-Fa-f]+) Offset: (0x[0-9A-Fa-f]+) VA: (0x[0-9A-Fa-f]+)\n\s*(.*?)\s*\{ \}")
types=[]
for m in type_re.finditer(dump):
    body=m.group("body")
    head=re.search(r"(?m)^\s*(?:(?:public|private|protected|internal|static|abstract|sealed|partial)\s+)*(?:class|struct|enum|interface)\s+([A-Za-z_][A-Za-z0-9_<>.,]*)[^\n]*// TypeDefIndex: (\d+)",body)
    if not head: continue
    name=head.group(1).split("<",1)[0]
    methods=[]
    for mm in method_re.finditer(body):
        methods.append({"rva":mm.group(1),"offset":mm.group(2),"va":mm.group(3),"signature":mm.group(4).strip()[:300]})
    types.append({"namespace":m.group(1).strip(),"class_name":name,"type_def_index":int(head.group(2)),"methods":methods})

by_key={}
for t in types:
    by_key.setdefault((t["namespace"],t["class_name"]),[]).append(t)

scene_scripts=[]
for scene_name, data in scene.get("scenes",{}).items():
    for row in data.get("hierarchy",[]):
        for comp in row.get("components",[]):
            if comp.get("type")!="MonoBehaviour": continue
            script=comp.get("script") or {}
            name=script.get("m_ClassName","")
            namespace=script.get("m_Namespace","")
            assembly=script.get("m_AssemblyName","")
            candidates=by_key.get((namespace,name),[])
            result=[]
            for t in candidates:
                result.append({"namespace":t["namespace"],"class_name":t["class_name"],
                    "type_def_index":t["type_def_index"],"method_count":len(t["methods"]),
                    "methods":t["methods"][:120]})
            scene_scripts.append({"scene":scene_name,"gameobject":row.get("name"),
                "component_path_id":comp.get("path_id"),"assembly":assembly,
                "namespace":namespace,"class_name":name,
                "match_status":"matched" if result else "no_exact_type_match",
                "il2cpp_candidates":result})

counts=Counter(x["match_status"] for x in scene_scripts)
report={"title":"Scene MonoBehaviour to IL2CPP type and method bridge",
 "scene_component_count":len(scene_scripts),"match_counts":dict(counts),
 "matched_component_count":counts["matched"],
 "unique_scene_types":len({(x["assembly"],x["namespace"],x["class_name"]) for x in scene_scripts}),
 "scene_scripts":scene_scripts,"dump_type_count":len(types),
 "limitations":["dump.cs is a merged IL2CPP metadata view and does not preserve a reliable per-assembly ownership field for every declaration; the MonoScript assembly remains the source of assembly identity.",
 "RVA values describe the Android ARM64 IL2CPP binary analyzed in this project, not iOS executable addresses.",
 "A type match does not prove a runtime call path or establish scene load order."]}
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"report":str(OUT),"scene_component_count":len(scene_scripts),
 "match_counts":dict(counts),"dump_type_count":len(types)},ensure_ascii=False,indent=2))
