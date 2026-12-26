#!/usr/bin/env python3
"""Match animation binding path hashes against Animator-root-relative Transform paths."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import zlib

INPUT = Path("work/unity-input/data.unity3d")
OUT = Path("unity-animation-relative-path-report.json")
MAX_SAMPLES = 100
try:
    import UnityPy
except Exception as exc:
    raise SystemExit(f"UnityPy import failed: {exc}")
if not INPUT.is_file():
    raise SystemExit(f"Missing Unity bundle: {INPUT}")

def get(v, n, default=None):
    if isinstance(v, dict): return v.get(n, default)
    try: return getattr(v, n)
    except Exception: return default

def attrs(v):
    d = {}
    if v is None: return d
    try: d.update(vars(v))
    except Exception: pass
    try:
        for n in dir(v):
            if n.startswith("_") or n in d or n == "object_reader": continue
            try:
                x = getattr(v, n)
                if not callable(x): d[n] = x
            except Exception: pass
    except Exception: pass
    return d

def seq(v):
    try: return list(v) if v is not None else []
    except Exception: return []

def ptr(v):
    if v is None: return None
    d = attrs(v)
    pid = d.get("m_PathID", d.get("path_id", get(v, "m_PathID")))
    fid = d.get("m_FileID", d.get("file_id", get(v, "m_FileID")))
    if pid is None: return None
    try: return {"file_id": int(fid or 0), "path_id": int(pid)}
    except Exception: return None

def key(o):
    return (str(get(get(o, "assets_file"), "name", "<unknown>")), int(get(o, "path_id", 0)))

def typ(o):
    return str(get(get(o, "type"), "name", get(o, "type", "unknown")))

def name(d):
    return str(get(d, "m_Name", "") or "")

env = UnityPy.load(str(INPUT))
objects = list(env.objects)
by_key = {key(o): o for o in objects}
by_path = defaultdict(list)
type_id_to_names = defaultdict(set)
for o in objects:
    by_path[int(get(o, "path_id", 0))].append(o)
    raw_type = get(o, "type")
    try:
        numeric_type = int(get(raw_type, "value", raw_type))
        type_id_to_names[numeric_type].add(typ(o))
    except Exception:
        pass
type_id_to_names = {k: sorted(v) for k, v in type_id_to_names.items()}
cache = {}
read_errors = Counter()
def read(o):
    k=key(o)
    if k not in cache:
        try: cache[k]=o.read()
        except Exception as e: cache[k]=None; read_errors[type(e).__name__]+=1
    return cache[k]

def resolve(p, owner_file, expected=None):
    if not p: return None, "null"
    if p["file_id"] == 0:
        o=by_key.get((owner_file,p["path_id"]))
        if o is not None and (expected is None or typ(o)==expected): return key(o), "same-file"
        return None, "same-file-unresolved"
    xs=[o for o in by_path.get(p["path_id"],[]) if expected is None or typ(o)==expected]
    if len(xs)==1: return key(xs[0]), "unique-external-candidate"
    return None, "external-unresolved" if not xs else "external-ambiguous"

# Read GameObjects and Transform hierarchy.
gos, transforms, animators = {}, {}, []
for o in objects:
    t=typ(o)
    if t not in ("GameObject","Transform","RectTransform","Animator"): continue
    d=read(o)
    if d is None: continue
    k=key(o)
    if t=="GameObject":
        gos[k]={"name":name(d),"components":[ptr(get(x,"component")) for x in seq(get(d,"m_Component"))]}
    elif t in ("Transform","RectTransform"):
        transforms[k]={"game_object":ptr(get(d,"m_GameObject")),"father":ptr(get(d,"m_Father")),
                       "children":[ptr(x) for x in seq(get(d,"m_Children"))]}
    else:
        animators.append({"key":k,"game_object":ptr(get(d,"m_GameObject")),
                          "controller":ptr(get(d,"m_Controller"))})

component_owner={}
go_transform={}
go_component_types={}
for gk,g in gos.items():
    names=[]
    for p in g["components"]:
        target,_=resolve(p,gk[0])
        if target:
            component_owner[target]=gk
            names.append(typ(by_key[target]))
    go_component_types[gk]=sorted(set(names))
for tk,tr in transforms.items():
    target,_=resolve(tr["game_object"],tk[0],"GameObject")
    if target:
        go_transform[target]=tk
        component_owner[tk]=target

def parent(tk):
    p=transforms[tk]["father"]
    target,_=resolve(p,tk[0],"Transform")
    if target: return target
    target,_=resolve(p,tk[0],"RectTransform")
    return target

children=defaultdict(list)
for tk in transforms:
    p=parent(tk)
    if p: children[p].append(tk)

def relative_paths(root):
    result={}
    stack=[(root,"",set())]
    while stack:
        tk,path,seen=stack.pop()
        if tk in seen or len(seen)>128: continue
        result[tk]=path
        newseen=set(seen); newseen.add(tk)
        for child in children.get(tk,[]):
            gk=component_owner.get(child)
            part=gos.get(gk,{}).get("name","")
            cp=part if not path else path+"/"+part
            stack.append((child,cp,newseen))
    return result

# Cache clips and their GenericBinding hashes.
clips={}
for o in objects:
    if typ(o)!="AnimationClip": continue
    d=read(o)
    if d is None: continue
    bindings=[]
    root=get(d,"m_ClipBindingConstant")
    for i,b in enumerate(seq(get(root,"genericBindings"))):
        bd=attrs(b); h=bd.get("path")
        bindings.append({"index":i,"hash":(int(h)&0xffffffff) if isinstance(h,int) else None,
                         "attribute":bd.get("attribute"),"type_id":bd.get("typeID"),
                         "class_id":bd.get("classID"),"is_pptr_curve":bd.get("isPPtrCurve")})
    muscle = get(d, "m_MuscleClip")
    index_array = seq(get(muscle, "m_IndexArray"))
    active_indices = [int(x) for x in index_array if isinstance(x, int) and x >= 0]
    clips[key(o)]={"name":name(d),"bindings":bindings,"active_muscle_indices":active_indices}

# Controllers: base controller clip refs and override controller mapping.
controllers={}
for o in objects:
    t=typ(o)
    if t not in ("AnimatorController","AnimatorOverrideController"): continue
    d=read(o)
    if d is None: continue
    k=key(o)
    if t=="AnimatorController":
        refs=[ptr(x) for x in seq(get(d,"m_AnimationClips"))]
        base=None; overrides=[]
    else:
        refs=[]
        base=ptr(get(d,"m_Controller"))
        overrides=[]
        for x in seq(get(d,"m_Clips")):
            xd=attrs(x)
            overrides.append({"original":ptr(xd.get("m_OriginalClip")),"override":ptr(xd.get("m_OverrideClip"))})
    controllers[k]={"type":t,"name":name(d),"refs":refs,"base":base,"overrides":overrides}

def clips_for_controller(ck, seen=None):
    if seen is None: seen=set()
    if ck in seen or ck not in controllers: return []
    seen.add(ck); c=controllers[ck]
    if c["type"]=="AnimatorController":
        out=[]
        for p in c["refs"]:
            target,_=resolve(p,ck[0],"AnimationClip")
            if target in clips: out.append(target)
        return out
    base,_=resolve(c["base"],ck[0],"AnimatorController")
    baseclips=clips_for_controller(base,seen) if base else []
    replace={}
    for pair in c["overrides"]:
        orig,_=resolve(pair["original"],ck[0],"AnimationClip")
        over,_=resolve(pair["override"],ck[0],"AnimationClip")
        if orig and over: replace[orig]=over
    return [replace.get(x,x) for x in baseclips]

# Build candidate attribute-name hashes from serialized fields on matching Unity component types.
attribute_names_by_type = defaultdict(lambda: defaultdict(set))
used_binding_type_ids = set()
used_attribute_hashes = set()
for clip in clips.values():
    for binding in clip["bindings"]:
        try: used_binding_type_ids.add(int(binding["type_id"]))
        except Exception: pass
        if isinstance(binding["attribute"], int): used_attribute_hashes.add(int(binding["attribute"]) & 0xffffffff)
for o in objects:
    raw_type = get(o, "type")
    try: numeric_type = int(get(raw_type, "value", raw_type))
    except Exception: continue
    if numeric_type not in used_binding_type_ids: continue
    d = read(o)
    if d is None: continue
    for field_name in attrs(d):
        h = zlib.crc32(field_name.encode("utf-8")) & 0xffffffff
        if h in used_attribute_hashes:
            attribute_names_by_type[numeric_type][h].add(field_name)
attribute_hash_candidates = {
    str(type_id): {str(h): sorted(names) for h, names in hashes.items()}
    for type_id, hashes in attribute_names_by_type.items()
}

# Quantify how often each serialized-field candidate is supported by clip bindings.
attribute_binding_counts = Counter()
attribute_candidate_binding_counts = Counter()
attribute_candidate_samples = []
for clip in clips.values():
    for binding in clip["bindings"]:
        try:
            type_id = int(binding["type_id"])
            attribute_hash = int(binding["attribute"]) & 0xffffffff
        except Exception:
            continue
        attribute_binding_counts[(type_id, attribute_hash)] += 1
        candidates = attribute_names_by_type.get(type_id, {}).get(attribute_hash, set())
        if candidates:
            attribute_candidate_binding_counts[(type_id, attribute_hash)] += 1
            if len(attribute_candidate_samples) < MAX_SAMPLES:
                attribute_candidate_samples.append({
                    "clip": clip["name"], "type_id": type_id,
                    "attribute_hash": attribute_hash,
                    "candidate_field_names": sorted(candidates),
                    "candidate_count": len(candidates)
                })
attribute_candidate_coverage = {
    "binding_occurrence_total": sum(attribute_binding_counts.values()),
    "binding_occurrences_with_field_candidate": sum(attribute_candidate_binding_counts.values()),
    "unique_type_attribute_pairs_total": len(attribute_binding_counts),
    "unique_type_attribute_pairs_with_candidate": len(attribute_candidate_binding_counts),
    "per_type": {
        str(type_id): {
            "binding_occurrences": sum(count for (tid, _), count in attribute_binding_counts.items() if tid == type_id),
            "occurrences_with_candidate": sum(count for (tid, _), count in attribute_candidate_binding_counts.items() if tid == type_id),
            "unique_attribute_hashes": sum(1 for tid, _ in attribute_binding_counts if tid == type_id),
            "unique_hashes_with_candidate": sum(1 for tid, h in attribute_binding_counts if tid == type_id and (tid, h) in attribute_candidate_binding_counts)
        }
        for type_id in sorted(used_binding_type_ids)
    }
}


# Focused inventory of Transform animation attributes (Unity class/type ID 4).
# Attribute values are serialized property identifiers; do not assume they are
# component-field CRC32 hashes or assign semantic names without curve evidence.
transform_attribute_counts = Counter()
transform_attribute_signatures = Counter()
transform_attribute_samples = []
transform_attribute_sample_limit = MAX_SAMPLES
for clip in clips.values():
    for binding in clip["bindings"]:
        try:
            type_id = int(binding["type_id"])
            attribute = int(binding["attribute"])
        except Exception:
            continue
        if type_id != 4:
            continue
        transform_attribute_counts[attribute] += 1
        signature = (attribute, str(binding["class_id"]), str(bool(binding["is_pptr_curve"])))
        transform_attribute_signatures[signature] += 1
        if len(transform_attribute_samples) < transform_attribute_sample_limit:
            transform_attribute_samples.append({
                "clip": clip["name"],
                "binding_index": binding["index"],
                "path_hash": binding["hash"],
                "attribute": attribute,
                "class_id": binding["class_id"],
                "is_pptr_curve": binding["is_pptr_curve"]
            })
transform_attribute_report = {
    "unity_type_id": 4,
    "binding_occurrences": sum(transform_attribute_counts.values()),
    "distinct_attribute_values": len(transform_attribute_counts),
    "attribute_value_counts": [
        {"attribute": attribute, "count": count}
        for attribute, count in transform_attribute_counts.most_common()
    ],
    "attribute_class_pptr_signature_counts": [
        {"attribute": signature[0], "class_id": signature[1],
         "is_pptr_curve": signature[2], "count": count}
        for signature, count in transform_attribute_signatures.most_common()
    ],
    "samples": transform_attribute_samples,
    "interpretation_note": "Attribute values are identifiers. This inventory does not infer position/rotation/scale semantics."
}


# Cross-reference Transform binding attribute identifiers with serialized curve families
# present in each AnimationClip. This is correlation evidence, not semantic proof.
transform_attribute_curve_family_counts = Counter()
transform_attribute_curve_family_samples = []
animation_clip_serialized_field_inventory = []
curve_family_fields = (
    "m_PositionCurves", "m_RotationCurves", "m_CompressedRotationCurves",
    "m_EulerCurves", "m_ScaleCurves", "m_FloatCurves", "m_PPtrCurves"
)
for o in objects:
    if typ(o) != "AnimationClip":
        continue
    d = read(o)
    if d is None:
        continue
    binding_root = get(d, "m_ClipBindingConstant")
    clip_bindings = seq(get(binding_root, "genericBindings"))
    transform_attrs = []
    for b in clip_bindings:
        try:
            if int(get(b, "typeID")) == 4:
                transform_attrs.append(int(get(b, "attribute")))
        except Exception:
            pass
    if not transform_attrs:
        continue
    clip_fields = attrs(d)
    family_counts = {field: len(seq(clip_fields.get(field))) for field in curve_family_fields}
    if len(animation_clip_serialized_field_inventory) < MAX_SAMPLES:
        muscle = clip_fields.get("m_MuscleClip")
        muscle_fields = attrs(muscle)
        muscle_clip_ptr = muscle_fields.get("m_Clip")
        muscle_clip_ptr_fields = attrs(muscle_clip_ptr)
        muscle_clip_target = None
        muscle_clip_read_error = None
        if muscle_clip_ptr is not None:
            for method_name in ("read", "deref", "get_obj"):
                method = getattr(muscle_clip_ptr, method_name, None)
                if callable(method):
                    try:
                        muscle_clip_target = method()
                        if muscle_clip_target is not None:
                            break
                    except Exception as exc:
                        muscle_clip_read_error = f"{method_name}: {type(exc).__name__}: {exc}"
        muscle_clip_target_fields = attrs(muscle_clip_target)
        animation_clip_serialized_field_inventory.append({
            "clip": name(d),
            "python_type": type(d).__name__,
            "compressed": bool(clip_fields.get("m_Compressed", False)),
            "muscle_clip_size": clip_fields.get("m_MuscleClipSize"),
            "muscle_clip_python_type": type(muscle).__name__,
            "muscle_clip_field_names": sorted(muscle_fields.keys()),
            "muscle_clip_field_types": {
                field: type(value).__name__ for field, value in muscle_fields.items()
                if field != "object_reader"
            },
            "muscle_clip_list_lengths": {
                field: len(seq(value)) for field, value in muscle_fields.items()
                if isinstance(value, (list, tuple))
            },
            "muscle_clip_pointer_type": type(muscle_clip_ptr).__name__,
            "muscle_clip_pointer_field_names": sorted(muscle_clip_ptr_fields.keys()),
            "muscle_clip_pointer_field_types": {
                field: type(value).__name__ for field, value in muscle_clip_ptr_fields.items()
                if field != "object_reader"
            },
            "muscle_clip_target_type": type(muscle_clip_target).__name__ if muscle_clip_target is not None else None,
            "muscle_clip_target_field_names": sorted(muscle_clip_target_fields.keys()),
            "muscle_clip_target_field_types": {
                field: type(value).__name__ for field, value in muscle_clip_target_fields.items()
                if field != "object_reader"
            },
            "muscle_clip_target_list_lengths": {
                field: len(seq(value)) for field, value in muscle_clip_target_fields.items()
                if isinstance(value, (list, tuple))
            },
            "muscle_clip_read_error": muscle_clip_read_error,
            "field_names": sorted(clip_fields.keys()),
            "curve_family_field_presence": {
                field: field in clip_fields for field in curve_family_fields
            },
            "curve_family_value_types": {
                field: type(clip_fields.get(field)).__name__ for field in curve_family_fields
            },
            "curve_family_list_lengths": family_counts
        })
    active_families = [field for field, count in family_counts.items() if count > 0]
    for attribute in transform_attrs:
        for field in active_families:
            transform_attribute_curve_family_counts[(attribute, field)] += 1
    if len(transform_attribute_curve_family_samples) < MAX_SAMPLES:
        transform_attribute_curve_family_samples.append({
            "clip": name(d),
            "transform_attributes": transform_attrs[:50],
            "curve_family_counts": family_counts
        })
transform_attribute_curve_family_report = {
    "counts": [
        {"attribute": attribute, "curve_family": field, "binding_clip_occurrences": count}
        for (attribute, field), count in transform_attribute_curve_family_counts.most_common()
    ],
    "samples": transform_attribute_curve_family_samples,
    "interpretation_note": "Curve-family co-occurrence is correlation only; clips may contain multiple families and do not prove an attribute's semantic channel."
}

animator_rows=[]
all_binding_total=0
matched_bindings=0
unmatched_bindings=0
unique_relative_hashes=set()
per_animator=Counter()
match_samples=[]
binding_signature_counts=Counter()
matched_target_component_counts=Counter()
matched_target_signature_counts=Counter()
binding_target_samples=[]
active_muscle_clip_animator_binding_matches=[]
focused_clip_global_candidate_scores=defaultdict(list)

# Pull the exact plant state -> AnimationClip references recovered by the
# serialized AnimatorController analysis. This lets the hierarchy pass focus
# on real plant clips rather than a small hard-coded sample of clip PathIDs.
plant_state_clip_refs = defaultdict(list)
plant_state_report_path = Path("unity-plant-animation-state-graph-report.json")
if plant_state_report_path.is_file():
    try:
        plant_state_report = json.loads(plant_state_report_path.read_text(encoding="utf-8"))
        for controller in plant_state_report.get("controllers", []):
            controller_key = tuple(controller.get("key", []))
            controller_name = controller.get("name")
            for machine in controller.get("state_machines", []):
                for state in machine.get("states", []):
                    state_name = state.get("m_FullPathID_name") or state.get("name") or str(state.get("index"))
                    for clip_ref in state.get("resolved_motion_clip_references", []):
                        clip_key = tuple(clip_ref.get("clip_key", []))
                        if len(clip_key) == 2:
                            plant_state_clip_refs[clip_key].append({
                                "controller_key": list(controller_key),
                                "controller_name": controller_name,
                                "state_name": state_name,
                                "blend_tree_index": clip_ref.get("blend_tree_index"),
                                "node_index": clip_ref.get("node_index"),
                                "clip_name": clip_ref.get("clip_name")
                            })
    except Exception as exc:
        read_errors[type(exc).__name__] += 1
plant_state_clip_keys = set(plant_state_clip_refs)
FOCUSED_ACTIVE_CLIP_PATH_IDS = {5095, 5096, 5104, 5105, 5110, 5111, 5119, 5120}
binding_type_component_validation=Counter()
binding_type_component_samples=[]
for a in animators:
    ak=a["key"]
    go,_=resolve(a["game_object"],ak[0],"GameObject")
    root=go_transform.get(go) if go else None
    ctrl,_=resolve(a["controller"],ak[0])
    clip_keys=clips_for_controller(ctrl) if ctrl else []
    rel=relative_paths(root) if root else {}
    hindex=defaultdict(list)
    for tk,path in rel.items():
        h=zlib.crc32(path.encode("utf-8"))&0xffffffff
        hindex[h].append({"path":path,"transform":list(tk),"game_object":list(component_owner.get(tk,()))})
        unique_relative_hashes.add(h)
    # Compare every focused clip's binding path hashes against every Animator
    # hierarchy, even when that Animator does not reference the clip's controller.
    # This is particularly useful for clips present in a controller with no
    # directly resolved Animator component.
    for focused_key, focused_info in clips.items():
        if focused_key[1] not in FOCUSED_ACTIVE_CLIP_PATH_IDS and focused_key not in plant_state_clip_keys:
            continue
        candidate_rows = []
        for binding in focused_info.get("bindings", []):
            path_hash = binding.get("hash")
            candidates = hindex.get(path_hash, []) if path_hash is not None else []
            if candidates:
                candidate_rows.append({
                    "generic_binding_index": binding["index"],
                    "path_hash": path_hash,
                    "attribute": binding["attribute"],
                    "type_id": binding["type_id"],
                    "class_id": binding["class_id"],
                    "candidate_relative_paths": [x["path"] for x in candidates],
                    "candidate_transform_keys": [x["transform"] for x in candidates],
                    "candidate_game_object_keys": [x["game_object"] for x in candidates],
                    "candidate_component_types": sorted({
                        component_type
                        for candidate in candidates
                        for component_type in go_component_types.get(tuple(candidate["game_object"]), [])
                    })
                })
        if candidate_rows:
            total_rows = len(focused_info.get("bindings", []))
            focused_clip_global_candidate_scores[focused_key].append({
                "clip_path_id": focused_key[1],
                "clip_name": focused_info.get("name"),
                "animator_path_id": ak[1],
                "animator_game_object_name": gos.get(go, {}).get("name") if go else None,
                "animator_controller_key": list(ctrl) if ctrl else None,
                "controller_name": controllers.get(ctrl, {}).get("name") if ctrl else None,
                "generic_binding_count": total_rows,
                "matched_generic_binding_count": len(candidate_rows),
                "coverage_ratio": round(len(candidate_rows) / total_rows, 6) if total_rows else 0,
                "binding_matches": candidate_rows
            })
    local_total=local_match=0
    local_unmatched=Counter()
    for ck in clip_keys:
        clip_info = clips.get(ck, {})
        if ck[1] in FOCUSED_ACTIVE_CLIP_PATH_IDS and clip_info.get("active_muscle_indices"):
            focused_rows = []
            for fb in clip_info.get("bindings", []):
                fh = fb.get("hash")
                candidates = hindex.get(fh, []) if fh is not None else []
                target_types = set()
                for candidate in candidates:
                    candidate_go = tuple(candidate["game_object"])
                    target_types.update(go_component_types.get(candidate_go, []))
                focused_rows.append({
                    "generic_binding_index": fb["index"],
                    "path_hash": fh,
                    "candidate_relative_paths": [x["path"] for x in candidates],
                    "candidate_transform_keys": [x["transform"] for x in candidates],
                    "candidate_game_object_keys": [x["game_object"] for x in candidates],
                    "candidate_component_types": sorted(target_types),
                    "attribute": fb["attribute"],
                    "type_id": fb["type_id"],
                    "class_id": fb["class_id"],
                    "is_pptr_curve": fb["is_pptr_curve"],
                    "path_hash_match_count": len(candidates)
                })
            active_muscle_clip_animator_binding_matches.append({
                "animator_path_id": ak[1],
                "animator_game_object_name": gos.get(go, {}).get("name") if go else None,
                "controller_name": controllers.get(ctrl, {}).get("name") if ctrl else None,
                "clip_path_id": ck[1],
                "clip_name": clip_info.get("name"),
                "active_muscle_index_count": len(clip_info["active_muscle_indices"]),
                "active_muscle_indices": clip_info["active_muscle_indices"],
                "generic_binding_count": len(focused_rows),
                "generic_bindings_with_relative_path_candidates": sum(1 for x in focused_rows if x["path_hash_match_count"]),
                "generic_binding_rows": focused_rows
            })
        for b in clip_info.get("bindings", []):
            binding_signature_counts[(str(b["class_id"]),str(b["type_id"]),str(b["attribute"]),str(bool(b["is_pptr_curve"])))] += 1
            h=b["hash"]
            if h is None: continue
            local_total+=1
            if h in hindex:
                local_match+=1
                target_types=set()
                target_paths=[]
                for candidate in hindex[h]:
                    candidate_go=tuple(candidate["game_object"])
                    target_types.update(go_component_types.get(candidate_go,[]))
                    target_paths.append(candidate["path"])
                target_types=tuple(sorted(target_types))
                try:
                    expected_type_id=int(b["type_id"])
                except Exception:
                    expected_type_id=None
                expected_type_names=type_id_to_names.get(expected_type_id,[]) if expected_type_id is not None else []
                exact_component_match=any(t in target_types for t in expected_type_names)
                validation_key=(expected_type_names[0] if len(expected_type_names)==1 else str(expected_type_id),
                                "component-present" if exact_component_match else "component-not-confirmed")
                binding_type_component_validation[validation_key]+=1
                if len(binding_type_component_samples)<MAX_SAMPLES:
                    binding_type_component_samples.append({
                      "clip":clips[ck]["name"],"path_hash":h,"candidate_paths":target_paths[:5],
                      "type_id":b["type_id"],"expected_unity_type_names":expected_type_names,
                      "components_on_candidate_gameobject":list(target_types),
                      "exact_component_present":exact_component_match})
                for component_type in target_types:
                    matched_target_component_counts[component_type]+=1
                target_signature=(str(b["class_id"]),str(b["type_id"]),str(b["attribute"]),target_types)
                matched_target_signature_counts[target_signature]+=1
                if len(binding_target_samples)<MAX_SAMPLES:
                    binding_target_samples.append({
                      "animator_path_id":ak[1],"controller_name":controllers.get(ctrl,{}).get("name") if ctrl else None,
                      "clip":clips[ck]["name"],"binding_index":b["index"],"path_hash":h,
                      "candidate_paths":target_paths[:5],"target_component_types":list(target_types),
                      "class_id":b["class_id"],"type_id":b["type_id"],"attribute":b["attribute"],
                      "is_pptr_curve":b["is_pptr_curve"]})
                if len(match_samples)<MAX_SAMPLES:
                    match_samples.append({"animator_path_id":ak[1],"controller":list(ctrl) if ctrl else None,
                      "clip":clips[ck]["name"],"binding_index":b["index"],"path_hash":h,
                      "relative_path_candidates":hindex[h][:5],"attribute":b["attribute"],"type_id":b["type_id"]})
            else: local_unmatched[str(h)]+=1
    all_binding_total+=local_total
    matched_bindings+=local_match
    unmatched_bindings+=local_total-local_match
    per_animator["with_relative_path_matches" if local_match else "without_relative_path_matches"]+=1
    animator_rows.append({"animator":list(ak),"game_object":list(go) if go else None,
      "game_object_name":gos.get(go,{}).get("name") if go else None,
      "controller":list(ctrl) if ctrl else None,"controller_name":controllers.get(ctrl,{}).get("name") if ctrl else None,
      "clip_count":len(clip_keys),"relative_transform_count":len(rel),
      "binding_count":local_total,"matched_binding_count":local_match,
      "unmatched_binding_count":local_total-local_match,
      "top_unmatched_hashes":local_unmatched.most_common(10)})

report={
 "unitypy_version":getattr(UnityPy,"__version__","unknown"),
 "environment_object_count":len(objects),
 "game_object_count":len(gos),"transform_count":len(transforms),
 "animator_count":len(animators),"controller_count":len(controllers),
 "animation_clip_count":len(clips),
 "animators_with_resolved_gameobject":sum(1 for x in animator_rows if x["game_object"]),
 "animators_with_resolved_controller":sum(1 for x in animator_rows if x["controller"]),
 "animators_with_clip_bindings":sum(1 for x in animator_rows if x["binding_count"]),
 "animator_relative_path_hash_count":len(unique_relative_hashes),
 "binding_count_in_animator_contexts":all_binding_total,
 "crc32_relative_path_candidate_matches":matched_bindings,
 "crc32_relative_path_unmatched":unmatched_bindings,
 "animators_with_and_without_matches":dict(per_animator),
 "top_animators_by_matched_bindings":sorted(animator_rows,key=lambda x:x["matched_binding_count"],reverse=True)[:MAX_SAMPLES],
 "animator_samples":animator_rows[:MAX_SAMPLES],
 "binding_match_samples":match_samples,
 "binding_class_type_attribute_counts":[
   {"class_id":k[0],"type_id":k[1],"attribute":k[2],"is_pptr_curve":k[3],"count":v}
   for k,v in binding_signature_counts.most_common(300)
 ],
 "matched_target_component_type_counts":dict(matched_target_component_counts.most_common()),
 "binding_type_id_to_unity_object_type":{str(k):v for k,v in sorted(type_id_to_names.items())},
 "binding_type_component_validation":[
   {"unity_type":k[0],"validation":k[1],"count":v}
   for k,v in binding_type_component_validation.most_common()
 ],
 "binding_type_component_samples":binding_type_component_samples,
 "attribute_hash_field_name_candidates":attribute_hash_candidates,
 "attribute_hash_candidate_coverage":attribute_candidate_coverage,
 "attribute_hash_candidate_samples":attribute_candidate_samples,
 "transform_animation_attribute_inventory":transform_attribute_report,
 "transform_attribute_curve_family_correlation":transform_attribute_curve_family_report,
 "animation_clip_serialized_field_inventory":animation_clip_serialized_field_inventory,
 "matched_target_binding_signature_counts":[
   {"class_id":k[0],"type_id":k[1],"attribute":k[2],"target_component_types":list(k[3]),"count":v}
   for k,v in matched_target_signature_counts.most_common(500)
 ],
 "binding_target_samples":binding_target_samples,
 "active_muscle_clip_animator_binding_matches":active_muscle_clip_animator_binding_matches,
 "active_muscle_clip_global_hierarchy_candidates":[
   {
     "clip_key":list(clip_id),
     "candidate_animator_hierarchy_count":len(candidates),
     "top_candidates":sorted(candidates,key=lambda x:(x["matched_generic_binding_count"],x["coverage_ratio"]),reverse=True)[:10]
   }
   for clip_id,candidates in sorted(focused_clip_global_candidate_scores.items())
 ],
 "plant_state_clip_binding_candidates":[
   {
     "clip_key":list(clip_key),
     "clip_name":clips.get(clip_key,{}).get("name"),
     "state_references":state_refs,
     "candidate_animator_hierarchy_count":len(focused_clip_global_candidate_scores.get(clip_key,[])),
     "top_candidates":[
       {
         **candidate,
         "controller_matches_state_reference":any(
           candidate.get("animator_controller_key")==state_ref.get("controller_key")
           for state_ref in state_refs
         )
       }
       for candidate in sorted(
         focused_clip_global_candidate_scores.get(clip_key,[]),
         key=lambda x:(
           any(x.get("animator_controller_key")==r.get("controller_key") for r in state_refs),
           x["matched_generic_binding_count"],x["coverage_ratio"]
         ),reverse=True
       )[:10]
     ]
   }
   for clip_key,state_refs in sorted(plant_state_clip_refs.items())
 ],
 "active_muscle_clip_animator_binding_match_summary":{
   "focused_clip_path_ids":sorted(FOCUSED_ACTIVE_CLIP_PATH_IDS),
   "animator_clip_context_count":len(active_muscle_clip_animator_binding_matches),
   "matched_generic_binding_rows":sum(x["generic_bindings_with_relative_path_candidates"] for x in active_muscle_clip_animator_binding_matches),
   "total_generic_binding_rows":sum(x["generic_binding_count"] for x in active_muscle_clip_animator_binding_matches)
 },
 "read_errors":dict(read_errors),
 "limitations":[
  "Relative paths are reconstructed from serialized Transform parent links beneath each Animator GameObject.",
  "CRC32 is tested as a candidate path hash only; this analysis does not assert it is Unity's exact Animator.StringToHash implementation.",
  "AnimatorOverrideController replacements are applied only when both original and override AnimationClip PPtrs resolve exactly.",
  "External PPtrs that cannot be resolved uniquely are omitted from clip associations.",
  "A path hash match may collide; candidate paths are retained rather than treated as proof of semantic property binding.",
  "The focused active-muscle report associates selected AnimationClip objects with Animator/controller contexts and GenericBinding path-hash candidates; it does not map StreamedClip curve indices to GenericBinding indices."
 ]
}
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:report[k] for k in (
 "game_object_count","transform_count","animator_count","controller_count","animation_clip_count",
 "animators_with_resolved_gameobject","animators_with_resolved_controller","animators_with_clip_bindings",
 "animator_relative_path_hash_count","binding_count_in_animator_contexts",
 "crc32_relative_path_candidate_matches","crc32_relative_path_unmatched",
 "animators_with_and_without_matches","read_errors")},ensure_ascii=False,indent=2))
