#!/usr/bin/env python3
"""Inspect serialized MonoBehaviours and Animator controller references in zombie hierarchies."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import UnityPy

INPUT=Path("work/unity-input/data.unity3d")
ANIM=Path("unity-animation-controller-links-report.json")
OUT=Path("unity-animation-runtime-assignment-report.json")
if not INPUT.is_file() or not ANIM.is_file():
    raise SystemExit("Missing Unity input or animation-controller report")

def get(v,n,d=None):
    if isinstance(v,dict): return v.get(n,d)
    try: return getattr(v,n)
    except Exception: return d

def attrs(v):
    if isinstance(v,dict): return v
    try: return vars(v)
    except Exception: return {}

def seq(v):
    try: return list(v) if v is not None else []
    except Exception: return []

def typ(o): return str(get(get(o,"type"),"name",get(o,"type","unknown")))
def key(o): return (str(get(get(o,"assets_file"),"name","?")),int(get(o,"path_id",0)))
def ptr(v):
    d=attrs(v); pid=d.get("m_PathID",d.get("path_id")); fid=d.get("m_FileID",d.get("file_id",0))
    if pid is None:
        try: pid=object.__getattribute__(v,"m_PathID"); fid=object.__getattribute__(v,"m_FileID")
        except Exception: return None
    try: return {"file_id":int(fid or 0),"path_id":int(pid)}
    except Exception: return None

env=UnityPy.load(str(INPUT)); objects=list(env.objects)
bykey={key(o):o for o in objects}; bypath=defaultdict(list)
for o in objects: bypath[int(get(o,"path_id",0))].append(o)
cache={}; errors=Counter()
def read(o):
    k=key(o)
    if k not in cache:
        try: cache[k]=o.read()
        except Exception as e: cache[k]=None; errors[type(e).__name__]+=1
    return cache[k]
def resolve(p,owner,expected=None):
    if not p: return None,"null"
    if p["file_id"]==0:
        o=bykey.get((owner,p["path_id"]))
        if o is not None and (expected is None or typ(o)==expected): return key(o),"same-file"
        return None,"same-file-unresolved"
    c=[o for o in bypath.get(p["path_id"],[]) if expected is None or typ(o)==expected]
    if len(c)==1: return key(c[0]),"unique-path-id-candidate"
    return None,"external-ambiguous" if c else "external-unresolved"

scripts={}; controller_index={}
for o in objects:
    t=typ(o)
    if t not in ("MonoScript","AnimatorController","AnimatorOverrideController"): continue
    d=read(o)
    if d is None: continue
    if t=="MonoScript":
        scripts[key(o)]={"name":str(get(d,"m_Name","") or ""),"class_name":str(get(d,"m_ClassName","") or ""),
                         "namespace":str(get(d,"m_Namespace","") or ""),"assembly_name":str(get(d,"m_AssemblyName","") or "")}
    else: controller_index[key(o)]={"name":str(get(d,"m_Name","") or ""),"type":t}

anim=json.loads(ANIM.read_text(encoding="utf-8"))
selected=[]; go_keys=set()
for row in anim.get("animators",[]):
    h=row.get("game_object_hierarchy",[]); st=row.get("game_object_subtree",[])
    names=[str(x.get("name","")) for x in h+st]
    cn=str(row.get("controller_name") or "")
    if not (cn.lower().startswith("zombie") or any("zombie" in n.lower() for n in names)): continue
    selected.append({"animator_key":row.get("key"),"game_object_name":row.get("game_object_name"),
                     "controller_name":cn,"hierarchy":h,"subtree_node_count":len(st)})
    for x in h+st:
        k=x.get("key")
        if isinstance(k,list) and len(k)==2: go_keys.add((str(k[0]),int(k[1])))

components=[]; gos=[]; seen=set()
for gk in sorted(go_keys):
    go=bykey.get(gk)
    if go is None or typ(go)!="GameObject": continue
    gd=read(go)
    if gd is None: continue
    attached=[]
    for entry in seq(get(gd,"m_Component")):
        p=ptr(get(entry,"component",entry)); ck,status=resolve(p,gk[0])
        if not ck or ck not in bykey: continue
        co=bykey[ck]; ct=typ(co); attached.append({"key":list(ck),"type":ct,"resolution":status})
        if ck in seen: continue
        seen.add(ck); cd=read(co)
        if cd is None: components.append({"key":list(ck),"type":ct,"read_error":True}); continue
        rec={"key":list(ck),"type":ct}
        if ct=="MonoBehaviour":
            sp=ptr(get(cd,"m_Script")); sk,ss=resolve(sp,ck[0],"MonoScript")
            rec.update({"script_pointer":sp,"script_resolution":ss,"script":scripts.get(sk) if sk else None,
                        "serialized_field_names":sorted(x for x in attrs(cd) if not str(x).startswith("_") and x!="object_reader")})
        if ct=="Animator":
            cp=ptr(get(cd,"m_Controller")); target,status2=resolve(cp,ck[0])
            rec.update({"runtime_controller_pointer":cp,"runtime_controller_resolution":status2,
                        "runtime_controller":controller_index.get(target) if target else None})
        # Bounded recursive scan of serialized PPtrs in each component.
        refs=[]; stack=[(cd,"$",0)]; visited=set()
        while stack and len(refs)<100:
            v,path,depth=stack.pop()
            if v is None or depth>5 or isinstance(v,(str,bytes,int,float,bool)): continue
            ident=id(v)
            if ident in visited: continue
            visited.add(ident); pp=ptr(v)
            if pp:
                tk,rs=resolve(pp,ck[0]); to=bykey.get(tk) if tk else None; td=read(to) if to else None
                refs.append({"field_path":path,"pointer":pp,"resolution":rs,
                             "target_type":typ(to) if to else None,
                             "target_name":str(get(td,"m_Name","") or "") if td else None,
                             "target_key":list(tk) if tk else None})
                continue
            if isinstance(v,dict): children=v.items()
            elif isinstance(v,(list,tuple)): children=enumerate(v)
            else:
                try: children=vars(v).items()
                except Exception: continue
            for field,child in children:
                if field in ("object_reader","assets_file","parent") or child is None: continue
                if not isinstance(child,(str,bytes,int,float,bool)):
                    part=f"[{field}]" if isinstance(v,(list,tuple)) else str(field)
                    stack.append((child,f"{path}.{part}",depth+1))
        rec["pointer_references"]=refs
        components.append(rec)
    gos.append({"key":list(gk),"name":str(get(gd,"m_Name","") or ""),"components":attached})

script_counts=Counter(); controller_refs=Counter(); animator_refs=Counter()
for c in components:
    s=c.get("script") or {}
    if s:
        label="::".join(x for x in (s.get("namespace"),s.get("class_name") or s.get("name")) if x)
        script_counts[label or "<unnamed>"]+=1
    for r in c.get("pointer_references",[]):
        if r.get("target_type") in ("AnimatorController","AnimatorOverrideController"):
            controller_refs[(r.get("target_name"),r.get("target_type"))]+=1
    if c.get("type")=="Animator" and c.get("runtime_controller"):
        r=c["runtime_controller"]; animator_refs[(r["name"],r["type"])]+=1

report={"environment_object_count":len(objects),"selected_animator_count":len(selected),
        "selected_game_object_count":len(gos),"inspected_component_count":len(components),
        "mono_behaviour_count":sum(c.get("type")=="MonoBehaviour" for c in components),
        "animator_component_count":sum(c.get("type")=="Animator" for c in components),
        "script_class_counts":[{"script":k,"component_count":v} for k,v in script_counts.most_common(250)],
        "serialized_controller_reference_counts":[{"controller_name":k[0],"controller_type":k[1],"reference_count":v} for k,v in controller_refs.most_common(150)],
        "runtime_animator_controller_counts":[{"controller_name":k[0],"controller_type":k[1],"animator_count":v} for k,v in animator_refs.most_common(150)],
        "selected_animators":selected,"game_objects":gos,"components":components,"read_errors":dict(errors),
        "limitations":["MonoBehaviour records expose serialized fields only; this cannot execute or inspect runtime code paths.",
                       "A serialized Animator controller reference is its stored value, not proof of later runtime reassignment.",
                       "Nonzero external file_id references resolved by path ID are candidates, not definitive cross-file identity."]}
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:report[k] for k in ("environment_object_count","selected_animator_count","selected_game_object_count",
"inspected_component_count","mono_behaviour_count","animator_component_count","script_class_counts",
"serialized_controller_reference_counts","runtime_animator_controller_counts","read_errors")},ensure_ascii=False,indent=2))
