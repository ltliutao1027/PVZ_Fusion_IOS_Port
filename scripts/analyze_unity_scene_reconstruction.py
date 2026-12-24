#!/usr/bin/env python3
"""Recover scene hierarchy, component/script ownership and APK startup metadata."""
import json, zipfile
from collections import Counter, defaultdict
from pathlib import Path

INPUT = Path("work/unity-input/data.unity3d")
APK = Path("PVZ_Fusion_4.2_AZ.apk")
OUT = Path("unity-scene-reconstruction-report.json")

def safe(v):
    try: return str(v)
    except Exception: return "<unprintable>"

def get(v, k, default=None):
    if isinstance(v, dict): return v.get(k, default)
    try: return getattr(v, k)
    except Exception: return default

def seq(v):
    if v is None: return []
    try: return list(v)
    except Exception: return []

def file_name(obj):
    return safe(get(get(obj, "assets_file"), "name", "<unknown>"))

pptr_diagnostics=Counter()

def ptr(v):
    if v is None: return None
    cls=type(v).__name__
    pid=get(v,"m_PathID",get(v,"path_id"))
    fid=get(v,"m_FileID",get(v,"file_id",0))
    if pid is None or ("PPtr" not in cls and not hasattr(v,"m_PathID")): return None
    try:
        result={"file_id":int(fid or 0),"path_id":int(pid)}
        if result["path_id"] == 0:
            pptr_diagnostics["null"] += 1
            return result
        # UnityPy implements Unity's external-reference convention (fileID - 1)
        # and resolves the target SerializedFile through the owning file/container.
        try:
            target=v.deref()
            target_key=(file_name(target),int(get(target,"path_id",0)))
            result["target_key"]=target_key
            pptr_diagnostics["resolved_local" if result["file_id"]==0 else "resolved_external"] += 1
        except Exception as exc:
            result["deref_error"]=type(exc).__name__+": "+safe(exc)[:240]
            pptr_diagnostics["unresolved_local" if result["file_id"]==0 else "unresolved_external"] += 1
        return result
    except Exception:
        return None

def resolve(p, owner, object_map):
    if not p: return None
    target_key=p.get("target_key")
    if target_key:
        return object_map.get(tuple(target_key))
    if p["file_id"] == 0:
        return object_map.get((owner,p["path_id"]))
    return None

if not INPUT.is_file(): raise SystemExit(f"Missing {INPUT}")
try:
    import UnityPy
except Exception as exc: raise SystemExit(f"UnityPy import failed: {exc}")

env=UnityPy.load(str(INPUT))
objects=list(env.objects)
object_map={(file_name(o),int(get(o,"path_id",0))):o for o in objects}
types=Counter()
files=Counter()
cache={}
read_errors=Counter()

for o in objects:
    typ=safe(get(get(o,"type"),"name",get(o,"type","unknown")))
    types[typ]+=1
    files[file_name(o)]+=1

def read(o, mono_fallback=False):
    key=(file_name(o),int(get(o,"path_id",0)))
    if key not in cache:
        try: cache[key]=o.read()
        except Exception as exc:
            if mono_fallback:
                try: cache[key]=o.read(check_read=False)
                except Exception as exc2:
                    cache[key]=None; read_errors[type(exc2).__name__]+=1
            else:
                cache[key]=None; read_errors[type(exc).__name__]+=1
    return cache[key]

def typ(o):
    return safe(get(get(o,"type"),"name",get(o,"type","unknown")))

# Inspect build-scene metadata objects without assuming every Unity version exposes the same fields.
def bounded_value(value, depth=0):
    if depth > 3: return safe(value)[:240]
    if value is None or isinstance(value,(str,int,float,bool)): return value
    if isinstance(value,dict):
        return {str(k):bounded_value(v,depth+1) for k,v in list(value.items())[:80]}
    if isinstance(value,(list,tuple)):
        return [bounded_value(v,depth+1) for v in list(value)[:100]]
    if hasattr(value,"__dict__"):
        return {str(k):bounded_value(v,depth+1) for k,v in list(vars(value).items())[:80] if not str(k).startswith("_")}
    return safe(value)[:240]

build_settings_objects=[]
scene_asset_objects=[]
for candidate in objects:
    candidate_type=typ(candidate)
    if candidate_type not in ("BuildSettings","SceneAsset"):
        continue
    data=read(candidate,mono_fallback=True)
    if data is None:
        raw_diag={}
        try:
            raw=candidate.get_raw_data()
            raw_diag["raw_size_bytes"]=len(raw)
            raw_diag["raw_prefix_hex"]=raw[:256].hex()
        except Exception as raw_exc:
            raw_diag["raw_data_error"]=type(raw_exc).__name__+": "+safe(raw_exc)[:200]
        reader=get(candidate,"reader")
        for attr in ("Position","Size","byte_start","byte_size","version"):
            value=get(reader,attr)
            if value is not None:
                raw_diag["reader_"+attr]=safe(value)[:200]
        build_settings_objects.append({"serialized_file":file_name(candidate),
            "path_id":int(get(candidate,"path_id",0)),"type":candidate_type,
            "read_status":"unreadable","raw_diagnostics":raw_diag,
            "note":"UnityPy normal and check_read=False reads both failed; raw bytes and reader bounds are retained for targeted parser recovery."})
        continue
    fields=bounded_value(data)
    row={"serialized_file":file_name(candidate),"path_id":int(get(candidate,"path_id",0)),
         "type":candidate_type,"data":fields}
    if candidate_type=="BuildSettings": build_settings_objects.append(row)
    else: scene_asset_objects.append(row)

# Resolve MonoScript metadata where available, even when custom MonoBehaviour typetrees are absent.
script_info={}
for o in objects:
    if typ(o)!="MonoScript": continue
    d=read(o)
    if d is None: continue
    key=(file_name(o),int(get(o,"path_id",0)))
    script_info[key]={k:safe(get(d,k,"")) for k in ("m_ClassName","m_Namespace","m_AssemblyName")}

game_objects={}
transforms={}
for o in objects:
    t=typ(o)
    if t not in ("GameObject","Transform","RectTransform"): continue
    d=read(o)
    if d is None: continue
    key=(file_name(o),int(get(o,"path_id",0)))
    if t=="GameObject":
        comps=[]
        for entry in seq(get(d,"m_Component")):
            p=ptr(get(entry,"component"))
            target=resolve(p,key[0],object_map)
            ctype=typ(target) if target else "unresolved"
            script=None
            if target and ctype=="MonoBehaviour":
                md=read(target,mono_fallback=True)
                sp=ptr(get(md,"m_Script")) if md is not None else None
                so=resolve(sp,file_name(target),object_map)
                if so:
                    script=script_info.get((file_name(so),int(get(so,"path_id",0))))
            comps.append({"type":ctype,"path_id":p["path_id"] if p else None,"script":script})
        game_objects[key]={"path_id":key[1],"assets_file":key[0],"name":safe(get(d,"m_Name","")),
            "active":get(d,"m_IsActive"),"layer":get(d,"m_Layer"),"tag":get(d,"m_Tag"),
            "components":comps}
    else:
        transforms[key]={"game_object":ptr(get(d,"m_GameObject")),"father":ptr(get(d,"m_Father")),
            "children":[ptr(x) for x in seq(get(d,"m_Children"))]}

go_by_transform={}
transform_by_go={}
for tk,tr in transforms.items():
    go=resolve(tr["game_object"],tk[0],object_map)
    if go:
        gk=(file_name(go),int(get(go,"path_id",0)))
        go_by_transform[tk]=gk
        transform_by_go[gk]=tk

def parent_of(tk):
    tr=transforms.get(tk)
    if not tr: return None
    po=resolve(tr["father"],tk[0],object_map)
    return (file_name(po),int(get(po,"path_id",0))) if po else None

children=defaultdict(list)
roots=defaultdict(list)
for tk in transforms:
    parent=parent_of(tk)
    if parent in transforms: children[parent].append(tk)
    else: roots[tk[0]].append(tk)

scene_reports={}
for scene in ("level0","level1"):
    scene_go=[k for k in game_objects if k[0]==scene]
    scene_tf=[k for k in transforms if k[0]==scene]
    rows=[]
    visited=set()
    def visit(tk, parent_path="", depth=0):
        if tk in visited or len(rows)>=25000: return
        visited.add(tk)
        gk=go_by_transform.get(tk)
        go=game_objects.get(gk,{})
        name=go.get("name","")
        path=(parent_path+"/"+name).strip("/")
        rows.append({"transform_path_id":tk[1],"gameobject_path_id":gk[1] if gk else None,
            "name":name,"path":path,"parent_transform_path_id":parent_of(tk)[1] if parent_of(tk) else None,
            "active":go.get("active"),"layer":go.get("layer"),"tag":go.get("tag"),
            "components":go.get("components",[]),"depth":depth})
        for child in sorted(children.get(tk,[]),key=lambda x:x[1]):
            visit(child,path,depth+1)
    for root in sorted(roots.get(scene,[]),key=lambda x:x[1]): visit(root,"",0)
    comp_counts=Counter(c["type"] for row in rows for c in row["components"])
    script_counts=Counter((c["script"] or {}).get("m_ClassName","<unknown>") for row in rows for c in row["components"] if c["type"]=="MonoBehaviour")
    scene_reports[scene]={"gameobject_count":len(scene_go),"transform_count":len(scene_tf),
        "root_transform_count":len(roots.get(scene,[])),"traversed_transform_count":len(visited),
        "unvisited_transform_count":len(scene_tf)-len(visited),
        "component_type_counts":dict(comp_counts.most_common()),
        "monobehaviour_script_class_counts":dict(script_counts.most_common(200)),
        "hierarchy":rows}

startup={"apk_present":APK.exists(),"entries":{}}
if APK.exists():
    with zipfile.ZipFile(APK) as z:
        names=set(z.namelist())
        wanted=("assets/bin/Data/RuntimeInitializeOnLoads.json","assets/bin/Data/ScriptingAssemblies.json",
                "assets/bin/Data/boot.config","AndroidManifest.xml")
        for name in wanted:
            if name not in names:
                startup["entries"][name]={"present":False}; continue
            raw=z.read(name)
            row={"present":True,"size_bytes":len(raw)}
            if name.endswith(".json") or name.endswith(".config"):
                try:
                    text=raw.decode("utf-8-sig")
                    if name.endswith(".json"): row["parsed"]=json.loads(text)
                    else: row["text"]=text[:10000]
                except Exception as exc: row["decode_error"]=safe(exc)
            elif name=="AndroidManifest.xml":
                # AndroidManifest.xml is commonly binary AXML; preserve a bounded printable-string inventory.
                import re
                strings=[x.decode("utf-8","ignore") for x in re.findall(rb"[ -~]{4,}",raw)]
                row["printable_strings"]=strings[:300]
                row["note"]="Binary Android XML is not decoded as a full manifest tree by this pass."
            startup["entries"][name]=row

report={"title":"Unity scene hierarchy and startup metadata reconstruction",
 "unity_version":"2022.3.62f1c1","unitypy_version":getattr(UnityPy,"__version__","unknown"),
 "environment_object_count":len(objects),"serialized_file_count":len(files),
 "serialized_files":[{"name":k,"object_count":v} for k,v in files.most_common()],
 "object_type_counts":dict(types.most_common()),
 "scene_summaries":{k:{a:b for a,b in v.items() if a!="hierarchy"} for k,v in scene_reports.items()},
 "scenes":scene_reports,"build_settings_objects":build_settings_objects[:30],
 "scene_asset_objects":scene_asset_objects[:100],"startup_metadata":startup,
 "read_errors":dict(read_errors),
 "pptr_resolution_diagnostics":dict(pptr_diagnostics),
 "limitations":["Only objects in the supplied data.unity3d archive are represented; external resource files may hold additional content.",
 "PPtr references are dereferenced with UnityPy using each owner SerializedFile external-reference table; unresolved pointers are counted with bounded exception diagnostics.",
 "MonoBehaviour script names are recovered only where m_Script resolves to a MonoScript object; unresolved cases may still reflect missing external files or absent typetrees.",
 "The report reconstructs object hierarchy and metadata; it does not yet emit valid Unity .unity YAML scenes or prove runtime scene-loading order."]}
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"report":str(OUT),"object_count":len(objects),"serialized_file_count":len(files),
 "scene_summaries":report["scene_summaries"],"startup_metadata_present":{k:v["present"] for k,v in startup["entries"].items()},
 "read_errors":dict(read_errors),"pptr_resolution_diagnostics":dict(pptr_diagnostics)},ensure_ascii=False,indent=2))
