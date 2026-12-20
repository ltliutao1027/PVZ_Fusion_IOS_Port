#!/usr/bin/env python3
"""Link Unity Animator controllers, clips, GameObjects and animation bindings."""
from collections import Counter, defaultdict
from pathlib import Path
import json

INPUT = Path("work/unity-input/data.unity3d")
OUT = Path("unity-animation-controller-links-report.json")
MAX_SAMPLES = 250
MAX_CLIPS_PER_CONTROLLER = 2000

try:
    import UnityPy
except Exception as exc:
    raise SystemExit(f"UnityPy import failed: {exc}")
if not INPUT.is_file():
    raise SystemExit(f"Missing Unity bundle: {INPUT}")

def get(v, n, default=None):
    if isinstance(v, dict):
        return v.get(n, default)
    try:
        return getattr(v, n)
    except Exception:
        return default

def attrs(v):
    d = {}
    if v is None:
        return d
    try:
        d.update(vars(v))
    except Exception:
        pass
    try:
        for n in dir(v):
            if n.startswith("_") or n in d or n == "object_reader":
                continue
            try:
                x = getattr(v, n)
                if not callable(x):
                    d[n] = x
            except Exception:
                pass
    except Exception:
        pass
    return d

def seq(v):
    try:
        return list(v) if v is not None else []
    except Exception:
        return []

def ptr(v):
    if v is None:
        return None
    d = attrs(v)
    pid = d.get("m_PathID", d.get("path_id", get(v, "m_PathID")))
    fid = d.get("m_FileID", d.get("file_id", get(v, "m_FileID")))
    if pid is None:
        return None
    try:
        return {"file_id": int(fid or 0), "path_id": int(pid)}
    except Exception:
        return None

def key(o):
    return (str(get(get(o, "assets_file"), "name", "<unknown>")), int(get(o, "path_id", 0)))

def typ(o):
    return str(get(get(o, "type"), "name", get(o, "type", "unknown")))

def nm(d):
    return str(get(d, "m_Name", "") or "")

env = UnityPy.load(str(INPUT))
objects = list(env.objects)
by_key = {key(o): o for o in objects}
by_path = defaultdict(list)
for o in objects:
    by_path[int(get(o, "path_id", 0))].append(o)

cache = {}
errors = Counter()
def read(o):
    k = key(o)
    if k not in cache:
        try:
            cache[k] = o.read()
        except Exception as e:
            cache[k] = None
            errors[type(e).__name__] += 1
    return cache[k]

# Build a compact index of animation clips and their binding path hashes.
clips = {}
for o in objects:
    if typ(o) != "AnimationClip":
        continue
    d = read(o)
    if d is None:
        continue
    root = get(d, "m_ClipBindingConstant")
    bindings = []
    for i, b in enumerate(seq(get(root, "genericBindings"))):
        bd = attrs(b)
        p = bd.get("path")
        bindings.append({
            "index": i,
            "path_hash": (int(p) & 0xFFFFFFFF) if isinstance(p, int) else None,
            "attribute": bd.get("attribute"),
            "type_id": bd.get("typeID"),
            "custom_type": bd.get("customType"),
            "is_pptr_curve": bd.get("isPPtrCurve"),
            "is_int_curve": bd.get("isIntCurve")
        })
    clips[key(o)] = {"name": nm(d), "binding_count": len(bindings), "bindings": bindings}

# Read Animator and controller-like objects.
animators = []
controllers = {}
for o in objects:
    t = typ(o)
    if t not in ("Animator", "AnimatorController", "AnimatorOverrideController"):
        continue
    d = read(o)
    if d is None:
        continue
    k = key(o)
    if t == "Animator":
        animators.append({
            "key": list(k), "game_object": ptr(get(d, "m_GameObject")),
            "controller": ptr(get(d, "m_Controller"))
        })
    else:
        raw_clips = seq(get(d, "m_AnimationClips")) if t == "AnimatorController" else seq(get(d, "m_Clips"))
        clip_ptrs = []
        for item in raw_clips:
            # Override controller entries are structs with m_OriginalClip/m_OverrideClip.
            if t == "AnimatorOverrideController":
                itemd = attrs(item)
                pair = {}
                for field in ("m_OriginalClip", "m_OverrideClip"):
                    p = ptr(itemd.get(field))
                    pair[field] = p
                clip_ptrs.append(pair)
            else:
                clip_ptrs.append(ptr(item))
        tos = get(d, "m_TOS")
        tos_items = []
        for item in seq(tos):
            try:
                tos_items.append([str(x) for x in item])
            except Exception:
                tos_items.append(str(item))
        controllers[k] = {
            "type": t, "name": nm(d), "clip_ptrs": clip_ptrs,
            "base_controller_ptr": ptr(get(d, "m_Controller")) if t == "AnimatorOverrideController" else None,
        "base_controller_ptr_debug": (str(get(d, "m_Controller"))[:240] if t == "AnimatorOverrideController" else None),
            "tos_count": len(tos_items), "tos_samples": tos_items[:80],
            "field_names": sorted(attrs(d).keys())
        }

# Resolve local PPtrs strictly; for external PPtrs, report unique global path-ID matches as candidates.
def resolve_target(p, owner_file, expected_type=None):
    if not p:
        return None, "null"
    if p["file_id"] == 0:
        o = by_key.get((owner_file, p["path_id"]))
        if o is not None and (expected_type is None or typ(o) == expected_type):
            return key(o), "same-file"
        return None, "same-file-unresolved"
    candidates = [o for o in by_path.get(p["path_id"], []) if expected_type is None or typ(o) == expected_type]
    if len(candidates) == 1:
        return key(candidates[0]), "unique-path-id-candidate"
    return None, "external-unresolved" if not candidates else "external-ambiguous"

# Build exact clip-set fingerprints for base AnimatorControllers. Override
# controllers retain their original clip PPtrs; matching the complete resolved
# original-clip set provides a second deterministic route to the base graph
# when UnityPy does not expose m_Controller as a readable PPtr.
base_controller_clip_sets = {}
for base_key, base_data in controllers.items():
    if base_data.get("type") != "AnimatorController":
        continue
    resolved = set()
    for clip_ptr in base_data.get("clip_ptrs", []):
        target, status = resolve_target(clip_ptr, base_key[0], "AnimationClip")
        if target:
            resolved.add(tuple(target))
    if resolved:
        base_controller_clip_sets[base_key] = resolved

controller_rows = []
controller_clip_links = 0
controller_clip_unresolved = Counter()
for ck, c in controllers.items():
    links = []
    for p in c["clip_ptrs"][:MAX_CLIPS_PER_CONTROLLER]:
        if isinstance(p, dict) and ("m_OriginalClip" in p or "m_OverrideClip" in p):
            entry = {}
            for field, pp in p.items():
                target, status = resolve_target(pp, ck[0], "AnimationClip")
                entry[field] = {"ptr": pp, "target": list(target) if target else None, "resolution": status,
                                "clip_name": clips[target]["name"] if target in clips else None}
            links.append(entry)
        else:
            target, status = resolve_target(p, ck[0], "AnimationClip")
            links.append({"ptr": p, "target": list(target) if target else None, "resolution": status,
                          "clip_name": clips[target]["name"] if target in clips else None})
            if target in clips:
                controller_clip_links += 1
            else:
                controller_clip_unresolved[status] += 1
    base_target, base_status = resolve_target(c.get("base_controller_ptr"), ck[0], "AnimatorController") if c.get("base_controller_ptr") else (None, "base-pointer-unavailable")
    if c.get("type") == "AnimatorOverrideController" and not base_target:
        original_targets = set()
        for pair in c.get("clip_ptrs", []):
            original_ptr = pair.get("m_OriginalClip") if isinstance(pair, dict) else None
            original_target, _ = resolve_target(original_ptr, ck[0], "AnimationClip")
            if original_target:
                original_targets.add(tuple(original_target))
        candidates = [
            candidate_key for candidate_key, clip_set in base_controller_clip_sets.items()
            if original_targets and clip_set == original_targets
        ]
        if len(candidates) == 1:
            base_target = candidates[0]
            base_status = "exact-original-clip-set-match"
        elif len(candidates) > 1:
            base_status = "ambiguous-original-clip-set-match"
        else:
            base_status = "no-exact-original-clip-set-match"
    base_controller = controllers.get(base_target) if base_target else None
    controller_rows.append({
        "key": list(ck), **c,
        "base_controller_target": list(base_target) if base_target else None,
        "base_controller_resolution": base_status,
        "base_controller_name": base_controller.get("name") if base_controller else None,
        "resolved_clip_links": links,
        "resolved_clip_count": sum(1 for x in links if x.get("clip_name") or
                                   any(v.get("clip_name") for v in x.values() if isinstance(v, dict)))
    })

# Recover the prefab hierarchy above each Animator GameObject.
def game_object_hierarchy(start_key, max_depth=12):
    chain = []
    current_go_key = start_key
    seen = set()
    for _ in range(max_depth):
        if not current_go_key or current_go_key in seen or current_go_key not in by_key:
            break
        seen.add(current_go_key)
        go_data = read(by_key[current_go_key])
        if go_data is None:
            break
        chain.append({"key": list(current_go_key), "name": nm(go_data)})
        transform_key = None
        for component_entry in seq(get(go_data, "m_Component")):
            component_ptr = ptr(get(component_entry, "component", component_entry))
            candidate, _ = resolve_target(component_ptr, current_go_key[0], "Transform")
            if candidate:
                transform_key = candidate
                break
        if not transform_key or transform_key not in by_key:
            break
        transform_data = read(by_key[transform_key])
        father_ptr = ptr(get(transform_data, "m_Father")) if transform_data is not None else None
        father_key, _ = resolve_target(father_ptr, transform_key[0], "Transform")
        if not father_key or father_key not in by_key:
            break
        father_data = read(by_key[father_key])
        parent_go_ptr = ptr(get(father_data, "m_GameObject")) if father_data is not None else None
        current_go_key, _ = resolve_target(parent_go_ptr, father_key[0], "GameObject")
    return chain

def game_object_subtree(start_key, max_nodes=250, max_depth=10):
    if not start_key or start_key not in by_key:
        return []
    result = []
    queue = [(start_key, 0)]
    seen = set()
    while queue and len(result) < max_nodes:
        go_key, depth = queue.pop(0)
        if go_key in seen or go_key not in by_key or depth > max_depth:
            continue
        seen.add(go_key)
        go_data = read(by_key[go_key])
        if go_data is None:
            continue
        component_types = []
        transform_key = None
        for entry in seq(get(go_data, "m_Component")):
            component_ptr = ptr(get(entry, "component", entry))
            component_key, _ = resolve_target(component_ptr, go_key[0], None)
            if not component_key or component_key not in by_key:
                continue
            component_obj = by_key[component_key]
            component_types.append(typ(component_obj))
            if typ(component_obj) == "Transform":
                transform_key = component_key
        result.append({"key": list(go_key), "name": nm(go_data),
                       "depth": depth, "component_types": component_types})
        if transform_key:
            transform_data = read(by_key[transform_key])
            for child_ptr in seq(get(transform_data, "m_Children")) if transform_data is not None else []:
                child_transform_key, _ = resolve_target(ptr(child_ptr), transform_key[0], "Transform")
                if child_transform_key and child_transform_key in by_key:
                    child_transform_data = read(by_key[child_transform_key])
                    child_go_key, _ = resolve_target(ptr(get(child_transform_data, "m_GameObject")) if child_transform_data is not None else None,
                                                     child_transform_key[0], "GameObject")
                    if child_go_key:
                        queue.append((child_go_key, depth + 1))
    return result

# Connect Animator -> controller -> clips, preserving unresolved external references.
# Propagate inferred override-controller base graph links into Animator assignments.
resolved_override_bases = {
    tuple(row.get("key", [])): row
    for row in controller_rows
    if row.get("type") == "AnimatorOverrideController"
}
animator_rows = []
animator_controller_status = Counter()
animator_clip_associations = []
for a in animators:
    ak = tuple(a["key"])
    cp = a["controller"]
    target, status = resolve_target(cp, ak[0], None)
    animator_controller_status[status] += 1
    c = controllers.get(target) if target else None
    clip_names = []
    if c:
        for p in c["clip_ptrs"]:
            if isinstance(p, dict) and "m_OriginalClip" in p:
                for pp in p.values():
                    tkey, _ = resolve_target(pp, target[0], "AnimationClip")
                    if tkey in clips:
                        clip_names.append(clips[tkey]["name"])
            else:
                tkey, _ = resolve_target(p, target[0], "AnimationClip")
                if tkey in clips:
                    clip_names.append(clips[tkey]["name"])
    game_object_key, game_object_status = resolve_target(a["game_object"], ak[0], "GameObject")
    game_object_data = read(by_key[game_object_key]) if game_object_key in by_key else None
    base_controller_target = None
    base_controller_name = None
    base_controller_resolution = "not-resolved"
    if c and c.get("type") == "AnimatorOverrideController":
        override_link = resolved_override_bases.get(tuple(target or []), {})
        base_controller_target = tuple(override_link.get("base_controller_target") or []) or None
        base_controller_resolution = override_link.get("base_controller_resolution", "missing-base-controller-pointer")
        base_controller = controllers.get(base_controller_target) if base_controller_target else None
        base_controller_name = base_controller.get("name") if base_controller else None
    elif c and c.get("type") == "AnimatorController":
        base_controller_target = target
        base_controller_name = c.get("name")
        base_controller_resolution = "direct-controller"
    row = {**a, "game_object_target": list(game_object_key) if game_object_key else None,
           "game_object_resolution": game_object_status,
           "game_object_name": nm(game_object_data) if game_object_data is not None else None,
           "game_object_hierarchy": game_object_hierarchy(game_object_key) if game_object_key else [],
           "game_object_subtree": game_object_subtree(game_object_key) if game_object_key else [],
           "controller_target": list(target) if target else None,
           "controller_resolution": status, "controller_name": c["name"] if c else None,
           "base_controller_target": list(base_controller_target) if base_controller_target else None,
           "base_controller_name": base_controller_name,
           "base_controller_resolution": base_controller_resolution,
           "clip_names": clip_names}
    animator_rows.append(row)
    if c:
        animator_clip_associations.append({
            "animator": a["key"], "controller": list(target),
            "controller_name": c["name"], "clip_names": clip_names
        })

# Trace only lightweight serialized containers. The previous generic attrs()/dir()
# walk expanded every UnityPy wrapper for every asset and could run for hours.
TARGET_PATH_IDS = {7844, 5110, 5111, 27315, 27316, 5097, 5098, 5099, 5100, 5085, 5086, 5087, 5088, 5121, 5122, 5123, 5124}
reference_consumers = []
# 21k Unity objects × 350 nodes is a bounded full-environment scan.
# The previous 250k global cap stopped after only a small fraction of objects.
REFERENCE_NODE_BUDGET = 10000000
REFERENCE_NODES_PER_OWNER = 350
REFERENCE_MAX_DEPTH = 6
reference_nodes_visited = 0
reference_owners_scanned = 0
reference_budget_exhausted = False

def fast_pointer(value):
    """Read PPtr identifiers without attrs()/dir() or dynamic __getattr__."""
    if isinstance(value, dict):
        data = value
    else:
        try:
            data = vars(value)
        except Exception:
            data = {}
    pid = data.get("m_PathID", data.get("path_id"))
    fid = data.get("m_FileID", data.get("file_id", 0))
    if pid is None:
        # A few UnityPy PPtr versions expose these as simple properties.
        try:
            pid = object.__getattribute__(value, "m_PathID")
        except Exception:
            return None
        try:
            fid = object.__getattribute__(value, "m_FileID")
        except Exception:
            fid = 0
    try:
        return {"file_id": int(fid or 0), "path_id": int(pid)}
    except Exception:
        return None

for owner in objects:
    if reference_nodes_visited >= REFERENCE_NODE_BUDGET:
        reference_budget_exhausted = True
        break
    owner_data = read(owner)
    if owner_data is None:
        continue
    reference_owners_scanned += 1
    owner_key = key(owner)
    stack = [(owner_data, "", 0)]
    seen_nodes = set()
    owner_visited = 0
    while stack and owner_visited < REFERENCE_NODES_PER_OWNER:
        value, field_path, depth = stack.pop()
        owner_visited += 1
        reference_nodes_visited += 1
        if reference_nodes_visited >= REFERENCE_NODE_BUDGET:
            reference_budget_exhausted = True
        if value is None or depth > REFERENCE_MAX_DEPTH or isinstance(value, (str, bytes, int, float, bool)):
            continue
        oid = id(value)
        if oid in seen_nodes:
            continue
        seen_nodes.add(oid)
        # Check pointer-like dicts and wrapper objects before descending.
        p = fast_pointer(value)
        if p and p.get("path_id") in TARGET_PATH_IDS:
            target_candidates = by_path.get(p["path_id"], [])
            reference_consumers.append({
                "owner": list(owner_key), "owner_type": typ(owner),
                "owner_name": nm(owner_data), "field_path": field_path,
                "pointer": p, "target_type_candidates": sorted({typ(x) for x in target_candidates}),
                "target_name_candidates": sorted({nm(read(x)) for x in target_candidates if read(x) is not None})
            })
            continue
        if isinstance(value, dict):
            children = value.items()
        elif isinstance(value, (list, tuple)):
            children = enumerate(value)
        else:
            # vars() is intentionally used instead of dir()/attrs(); it only
            # exposes already-materialized serialized fields and avoids UnityPy
            # dynamic attribute lookup. Opaque wrappers are skipped.
            try:
                children = vars(value).items()
            except Exception:
                continue
        for field, child in children:
            if field in ("object_reader", "assets_file", "parent"):
                continue
            if child is not None and not isinstance(child, (str, bytes, int, float, bool)):
                part = f"[{field}]" if isinstance(value, (list, tuple)) else str(field)
                next_path = f"{field_path}{part}" if field_path else part
                stack.append((child, next_path, depth + 1))
        if reference_budget_exhausted:
            break

reference_consumer_summary = Counter(
    (row["pointer"]["path_id"], row["owner_type"]) for row in reference_consumers
)

# Aggregate which binding path hashes occur in clips referenced by each resolved Animator.
binding_hash_by_animator = Counter()
binding_clip_by_animator = Counter()
for row in animator_clip_associations:
    for clip_name in row["clip_names"]:
        # Names are not unique; aggregate via controller clip pointers again below.
        pass
controller_type_counts = Counter(c["type"] for c in controllers.values())
binding_attr_counts = Counter()
binding_type_counts = Counter()
for c in clips.values():
    for b in c["bindings"]:
        if b["attribute"] is not None: binding_attr_counts[str(b["attribute"])] += 1
        if b["type_id"] is not None: binding_type_counts[str(b["type_id"])] += 1

report = {
    "unitypy_version": getattr(UnityPy, "__version__", "unknown"),
    "environment_object_count": len(objects),
    "controller_object_counts": dict(controller_type_counts),
    "animation_clip_count": len(clips),
    "animator_count": len(animators),
    "animator_controller_resolution": dict(animator_controller_status),
    "controller_clip_reference_count": sum(len(c["clip_ptrs"]) for c in controllers.values()),
    "resolved_controller_clip_links": controller_clip_links,
    "unresolved_controller_clip_references": dict(controller_clip_unresolved),
    "animators_with_resolved_controller": sum(1 for a in animator_rows if a["controller_target"]),
    "animators_with_clip_associations": sum(1 for a in animator_rows if a["clip_names"]),
    "binding_count_total": sum(c["binding_count"] for c in clips.values()),
    "binding_attribute_distribution": dict(binding_attr_counts.most_common(100)),
    "binding_type_id_distribution": dict(binding_type_counts.most_common(100)),
    "controllers": controller_rows,
    "focused_reference_consumers": reference_consumers,
    "reference_traversal_metrics": {
        "owners_scanned": reference_owners_scanned,
        "nodes_visited": reference_nodes_visited,
        "node_budget": REFERENCE_NODE_BUDGET,
        "nodes_per_owner_limit": REFERENCE_NODES_PER_OWNER,
        "max_depth": REFERENCE_MAX_DEPTH,
        "budget_exhausted": reference_budget_exhausted
    },
    "focused_reference_consumer_summary": [
        {"target_path_id": key[0], "owner_type": key[1], "reference_count": count}
        for key, count in reference_consumer_summary.most_common(100)
    ],
    "animators": animator_rows,
    "clips": [
        {"key": list(k), "name": v["name"], "binding_count": v["binding_count"],
         "bindings": v["bindings"]}
        for k, v in clips.items()
    ],
    "read_errors": dict(errors),
    "reference_traversal_metrics": {
        "owners_scanned": reference_owners_scanned,
        "nodes_visited": reference_nodes_visited,
        "node_budget": REFERENCE_NODE_BUDGET,
        "nodes_per_owner_limit": REFERENCE_NODES_PER_OWNER,
        "max_depth": REFERENCE_MAX_DEPTH,
        "budget_exhausted": reference_budget_exhausted
    },
    "limitations": [
        "Same-file PPtrs are resolved exactly within their owning serialized file.",
        "Nonzero external file_id references are only matched when a pathID has exactly one object of the expected type across the loaded environment; these are candidates, not definitive external-file resolution.",
        "AnimatorOverrideController clip pairs are retained separately and are not treated as ordinary controller clip arrays.",
        "Controller clip references do not prove that every clip is reachable in a runtime state machine.",
        "Binding path hashes and numeric attribute/type identifiers are retained; this report does not claim semantic path/property decoding."
    ]
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: report[k] for k in (
    "controller_object_counts", "animation_clip_count", "animator_count",
    "animator_controller_resolution", "controller_clip_reference_count",
    "resolved_controller_clip_links", "unresolved_controller_clip_references",
    "animators_with_resolved_controller", "animators_with_clip_associations",
    "binding_count_total", "read_errors"
)}, ensure_ascii=False, indent=2))
