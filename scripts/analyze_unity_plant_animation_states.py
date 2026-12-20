#!/usr/bin/env python3
"""Recover AnimatorController state-machine graphs and plant state-to-motion links."""
from collections import Counter
from pathlib import Path
import json
import UnityPy

INPUT = Path("work/unity-input/data.unity3d")
PLANT_REPORT = Path("unity-plant-animation-runtime-report.json")
OUT = Path("unity-plant-animation-state-graph-report.json")

def get(v, name, default=None):
    if v is None: return default
    if isinstance(v, dict): return v.get(name, default)
    try: return getattr(v, name)
    except Exception: return default

def seq(v):
    if v is None: return []
    try: return list(v)
    except Exception: return []

def ptr(v):
    if v is None: return None
    if isinstance(v, dict):
        d=v
        pid=d.get("m_PathID", d.get("path_id"))
        fid=d.get("m_FileID", d.get("file_id", 0))
    else:
        try: d=vars(v)
        except Exception: d={}
        pid=d.get("m_PathID", d.get("path_id"))
        fid=d.get("m_FileID", d.get("file_id", 0))
        if pid is None:
            try: pid=object.__getattribute__(v,"m_PathID")
            except Exception: return None
            try: fid=object.__getattribute__(v,"m_FileID")
            except Exception: fid=0
    try: return (int(fid or 0),int(pid)) if int(pid) else None
    except Exception: return None

def fields(v):
    if isinstance(v,dict): return v
    try: return vars(v)
    except Exception: return {}

def name(v):
    return str(get(v,"m_Name","") or "")

plant=json.loads(PLANT_REPORT.read_text(encoding="utf-8"))
plant_types=set()
plant_controller_names=set()
for a in plant.get("animators",[]):
    if a.get("controller_name"): plant_controller_names.add(a["controller_name"])
    plant_types.update(a.get("matched_plant_types",[]))

env=UnityPy.load(str(INPUT))
objects=list(env.objects)
def typ(o): return str(get(get(o,"type"),"name",get(o,"type","unknown")))
def key(o): return (str(get(get(o,"assets_file"),"name","<unknown>")),int(get(o,"path_id",0)))
by_key={key(o):o for o in objects}
by_path={}
for o in objects: by_path.setdefault(int(get(o,"path_id",0)),[]).append(o)
cache={}
errors=Counter()
def read(o):
    k=key(o)
    if k not in cache:
        try: cache[k]=o.read()
        except Exception as e: cache[k]=None; errors[type(e).__name__]+=1
    return cache[k]
def resolve(p, owner_file, expected=None):
    if not p: return None,"null"
    fid,pid=p
    if fid==0:
        o=by_key.get((owner_file,pid))
        if o and (expected is None or typ(o)==expected): return key(o),"same-file"
    candidates=[o for o in by_path.get(pid,[]) if expected is None or typ(o)==expected]
    if len(candidates)==1: return key(candidates[0]),"unique-path-candidate"
    return None,"unresolved" if not candidates else "ambiguous"

interesting={"AnimatorController","AnimatorStateMachine","AnimatorState","AnimatorTransition","AnimatorStateTransition","BlendTree"}
rows={}
for o in objects:
    t=typ(o)
    if t not in interesting: continue
    d=read(o)
    if d is None: continue
    k=key(o); f=fields(d)
    row={"key":list(k),"type":t,"name":name(d),"fields":sorted(f.keys())}
    if t=="AnimatorController":
        p=ptr(get(d,"m_StateMachine"))
        target,status=resolve(p,k[0],"AnimatorStateMachine")
        row.update(state_machine_pointer=list(p) if p else None,state_machine_target=list(target) if target else None,state_machine_resolution=status)
    elif t=="AnimatorStateMachine":
        states=[]
        for entry in seq(get(d,"m_ChildStates")):
            ed=fields(entry); p=ptr(ed.get("m_State"))
            target,status=resolve(p,k[0],"AnimatorState")
            states.append({"state_pointer":list(p) if p else None,"state_target":list(target) if target else None,"resolution":status})
        machines=[]
        for entry in seq(get(d,"m_ChildStateMachines")):
            ed=fields(entry); p=ptr(ed.get("m_StateMachine"))
            target,status=resolve(p,k[0],"AnimatorStateMachine")
            machines.append({"machine_pointer":list(p) if p else None,"machine_target":list(target) if target else None,"resolution":status})
        row.update(child_states=states,child_state_machines=machines,
                   any_state_transitions=[list(ptr(x)) if ptr(x) else None for x in seq(get(d,"m_AnyStateTransitions"))],
                   entry_transitions=[list(ptr(x)) if ptr(x) else None for x in seq(get(d,"m_EntryTransitions"))])
    elif t=="AnimatorState":
        motion=ptr(get(d,"m_Motion")); target,status=resolve(motion,k[0],None)
        transitions=[]
        for p0 in seq(get(d,"m_Transitions")):
            p=ptr(p0); tk,ts=resolve(p,k[0],None)
            transitions.append({"pointer":list(p) if p else None,"target":list(tk) if tk else None,"resolution":ts})
        row.update(motion_pointer=list(motion) if motion else None,motion_target=list(target) if target else None,
                   motion_type=typ(by_key[target]) if target in by_key else None,
                   transitions=transitions, speed=get(d,"m_Speed"),cycle_offset=get(d,"m_CycleOffset"),write_defaults=get(d,"m_WriteDefaultValues"))
    elif t=="BlendTree":
        children=[]
        for entry in seq(get(d,"m_Childs")):
            ed=fields(entry); p=ptr(ed.get("m_Motion")); target,status=resolve(p,k[0],None)
            children.append({"motion_pointer":list(p) if p else None,"motion_target":list(target) if target else None,
                             "motion_type":typ(by_key[target]) if target in by_key else None,
                             "resolution":status,"threshold":ed.get("m_Threshold"),
                             "position":str(ed.get("m_Position")) if ed.get("m_Position") is not None else None})
        row["children"]=children
    rows[k]=row

# Walk state machines recursively from controllers used by plant Animator objects.
controller_rows=[]
visited=set()
def walk_machine(machine_key,depth=0):
    if not machine_key or machine_key not in rows or depth>20 or machine_key in visited: return
    visited.add(machine_key)
    row=rows[machine_key]
    for state_ref in row.get("child_states",[]):
        sk=tuple(state_ref["state_target"]) if state_ref.get("state_target") else None
        if sk and sk in rows:
            sr=rows[sk]
            motion=tuple(sr["motion_target"]) if sr.get("motion_target") else None
            if motion and motion in by_key and typ(by_key[motion])=="BlendTree":
                # BlendTree children are included in the global state inventory.
                pass
    for child in row.get("child_state_machines",[]):
        ck=tuple(child["machine_target"]) if child.get("machine_target") else None
        walk_machine(ck,depth+1)

for o in objects:
    if typ(o)!="AnimatorController": continue
    d=read(o)
    if d is None or name(d) not in plant_controller_names: continue
    k=key(o); p=ptr(get(d,"m_StateMachine")); target,status=resolve(p,k[0],"AnimatorStateMachine")
    before=len(visited); walk_machine(target)
    controller_rows.append({"controller_key":list(k),"controller_name":name(d),
                            "state_machine_key":list(target) if target else None,
                            "state_machine_resolution":status,
                            "reachable_state_machine_count":len(visited)-before})

reachable=[]
for k in visited:
    machine=rows.get(k,{})
    states=[]
    for ref in machine.get("child_states",[]):
        sk=tuple(ref["state_target"]) if ref.get("state_target") else None
        sr=rows.get(sk,{})
        motion=tuple(sr["motion_target"]) if sr.get("motion_target") else None
        motion_obj=by_key.get(motion) if motion else None
        md=read(motion_obj) if motion_obj else None
        state={"state_key":list(sk) if sk else None,"state_name":sr.get("name"),
               "motion_key":list(motion) if motion else None,"motion_type":typ(motion_obj) if motion_obj else None,
               "motion_name":name(md) if md is not None else None,
               "transitions":sr.get("transitions",[])}
        if motion_obj and typ(motion_obj)=="BlendTree":
            state["blend_tree_children"]=rows.get(motion,{}).get("children",[])
        states.append(state)
    reachable.append({"state_machine_key":list(k),"state_machine_name":machine.get("name"),
                      "states":states,"child_state_machines":machine.get("child_state_machines",[])})

type_counts=Counter(r["type"] for r in rows.values())
report={"environment_object_count":len(objects),"plant_controller_names":sorted(plant_controller_names),
        "plant_type_count":len(plant_types),"serialized_animation_graph_object_counts":dict(type_counts),
        "plant_controller_count":len(controller_rows),"controllers":controller_rows,
        "reachable_state_machine_count":len(visited),"reachable_state_machines":reachable,
        "all_plant_named_state_graph_objects":[r for r in rows.values() if r["type"] in ("AnimatorState","BlendTree") and r["name"]],
        "read_errors":dict(errors),
        "limitations":["Controller-to-state-machine and state-to-motion links are only definitive for same-file PPtrs.",
                       "The report enumerates serialized state graph data; it does not simulate runtime parameters or transition conditions.",
                       "Controller names are used to focus the graph inventory on controllers already associated with plant Animators."]}
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"plant_controller_count":report["plant_controller_count"],
 "reachable_state_machine_count":report["reachable_state_machine_count"],
 "state_graph_object_counts":dict(type_counts),"read_errors":dict(errors)},ensure_ascii=False,indent=2))
