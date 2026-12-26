#!/usr/bin/env python3
"""Decode Unity's embedded AnimatorController ControllerConstant state graph."""
from collections import Counter
from pathlib import Path
import json
import UnityPy

INPUT = Path("work/unity-input/data.unity3d")
PLANT_REPORT = Path("unity-plant-animation-runtime-report.json")
CONTROLLER_LINKS_REPORT = Path("unity-animation-controller-links-report.json")
OUT = Path("unity-plant-animation-state-graph-report.json")

def get(v, n, default=None):
    if v is None: return default
    if isinstance(v, dict): return v.get(n, default)
    try: return getattr(v, n)
    except Exception: return default

def attrs(v):
    if isinstance(v, dict): return v
    # UnityPy generated typetree structs may expose serialized fields through
    # descriptors/slots rather than __dict__. Merge vars() with safe dir/getattr
    # inspection so scalar_fields can see the actual m_* values.
    result = {}
    try:
        result.update(vars(v))
    except Exception:
        pass
    try:
        names = dir(v)
    except Exception:
        names = ()
    for field in names:
        if field.startswith("_") or field in result:
            continue
        try:
            value = getattr(v, field)
        except Exception:
            continue
        if not callable(value):
            result[field] = value
    return result

def seq(v):
    if v is None: return []
    try: return list(v)
    except Exception: return []

def data(v):
    # UnityPy represents serialized OffsetPtr<T> payloads as .data.
    return get(v, "data", v)

def scalar_fields(v):
    out = {}
    for k, x in attrs(v).items():
        if k.startswith("_") or k in ("object_reader", "assets_file"): continue
        if x is None or isinstance(x, (str, int, float, bool)):
            out[k] = x
    return out

def describe_serialized(value, depth=0, seen=None, max_depth=16, max_items=64):
    """Bounded structural dump; expand BlendTree nodes without guessing their meaning."""
    if seen is None: seen = set()
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if depth >= max_depth:
        return {"type": type(value).__name__, "truncated": True}
    ident = id(value)
    if ident in seen:
        return {"type": type(value).__name__, "shared_reference": True}
    seen.add(ident)
    try:
        if isinstance(value, (list, tuple)):
            items = list(value)
            return {"type": type(value).__name__, "length": len(items),
                    "items": [describe_serialized(x, depth + 1, seen, max_depth, max_items)
                              for x in items[:max_items]],
                    "truncated": len(items) > max_items}
        fields = attrs(value)
        result = {"type": type(value).__name__}
        scalar = {}
        nested = {}
        for field, item in fields.items():
            if field.startswith("_") or field in ("object_reader", "assets_file"):
                continue
            if item is None or isinstance(item, (str, int, float, bool)):
                scalar[field] = item
            elif isinstance(item, (list, tuple)):
                nested[field] = describe_serialized(item, depth + 1, seen, max_depth, max_items)
            elif field in ("data", "m_LeafInfoArray", "m_BlendTreeConstantArray",
                           "m_BlendTreeConstantIndexArray", "m_BlendEventArrayConstant",
                           "m_NodeArray", "m_Childs", "m_Motion", "m_Values",
                           "m_ValueArray", "m_ChildIndices", "m_BlendEventIDArray"):
                nested[field] = describe_serialized(item, depth + 1, seen, max_depth, max_items)
            else:
                nested[field] = {"type": type(item).__name__}
        if scalar: result["scalars"] = scalar
        if nested: result["nested"] = nested
        return result
    finally:
        seen.discard(ident)

def typ(o):
    return str(get(get(o, "type"), "name", get(o, "type", "unknown")))

def key(o):
    return (str(get(get(o, "assets_file"), "name", "<unknown>")), int(get(o, "path_id", 0)))

def name(v):
    return str(get(v, "m_Name", "") or "")

plant = json.loads(PLANT_REPORT.read_text(encoding="utf-8"))
plant_names = {a.get("controller_name") for a in plant.get("animators", []) if a.get("controller_name")}
# Controller-link analysis can infer an AnimatorOverrideController base controller
# from exact original-clip-set evidence even when UnityPy cannot expose m_Controller.
# Include those base names so their serialized state graphs are decoded as well.
if CONTROLLER_LINKS_REPORT.is_file():
    controller_links = json.loads(CONTROLLER_LINKS_REPORT.read_text(encoding="utf-8"))
    plant_names.update(
        row.get("base_controller_name")
        for row in controller_links.get("controllers", [])
        if row.get("type") == "AnimatorOverrideController"
        and row.get("base_controller_resolution") in ("same-file", "exact-original-clip-set-match")
        and row.get("base_controller_name")
    )
plant_types = {t for a in plant.get("animators", []) for t in a.get("matched_plant_types", [])}
env = UnityPy.load(str(INPUT))
objects = list(env.objects)
by_key = {key(o): o for o in objects}
# Include base AnimatorControllers referenced by plant AnimatorOverrideControllers,
# even when the base graph's own name is not listed as a plant controller.
for animator in plant.get("animators", []):
    controller_ptr = animator.get("controller_ptr") or animator.get("controller_target")
    if not isinstance(controller_ptr, (list, tuple)) or len(controller_ptr) != 2:
        continue
    override = by_key.get((str(controller_ptr[0]), int(controller_ptr[1])))
    if override is None or typ(override) != "AnimatorOverrideController":
        continue
    try:
        override_data = override.read()
        base_ptr = get(override_data, "m_Controller")
        base_file = int(get(base_ptr, "m_FileID", 0) or 0)
        base_path = int(get(base_ptr, "m_PathID", 0) or 0)
        base_key = (str(get(get(override, "assets_file"), "name", "<unknown>")), base_path) if base_file == 0 else None
        base_obj = by_key.get(base_key) if base_key else None
        if base_obj is not None and typ(base_obj) == "AnimatorController":
            base_data = base_obj.read()
            if name(base_data): plant_names.add(name(base_data))
    except Exception:
        pass
cache = {}
errors = Counter()

def read(o):
    k = key(o)
    if k not in cache:
        try: cache[k] = o.read()
        except Exception as e:
            cache[k] = None
            errors[type(e).__name__] += 1
    return cache[k]

def name_map(controller):
    result = {}
    for item in seq(get(controller, "m_TOS")):
        pair = seq(item)
        if len(pair) >= 2:
            try: result[int(pair[0]) & 0xffffffff] = str(pair[1])
            except Exception: pass
    return result

def decode_transition(value, names):
    t = data(value)
    row = scalar_fields(t)
    # Hash IDs are mapped through AnimatorController.m_TOS when present.
    for field in ("m_Destination", "m_FullPathID", "m_ID", "m_UserID", "m_ConditionEvent"):
        v = row.get(field)
        if isinstance(v, int): row[field + "_name"] = names.get(v & 0xffffffff)
    conditions = []
    for c0 in seq(get(t, "m_ConditionConstantArray")):
        c = data(c0)
        condition = scalar_fields(c)
        event_id = condition.get("m_EventID")
        if isinstance(event_id, int):
            condition["m_EventID_name"] = names.get(event_id & 0xffffffff)
        conditions.append(condition)
    if conditions: row["conditions"] = conditions
    return row

def decode_blend(value, names, depth=0):
    """Decode serialized BlendTreeConstant nodes without guessing clip identity."""
    b = data(value)
    if b is None or depth > 8: return {"truncated": True}
    row = scalar_fields(b)
    for k, v in list(row.items()):
        if k.endswith("ID") and isinstance(v, int):
            row[k + "_name"] = names.get(v & 0xffffffff)
    nodes = []
    for node_index, node0 in enumerate(seq(get(b, "m_NodeArray"))):
        node = data(node0)
        nd = scalar_fields(node)
        child_indices = [int(x) for x in seq(get(node, "m_ChildIndices"))]
        nd["node_index"] = node_index
        nd["child_indices"] = child_indices
        for field in ("m_Blend1dData", "m_Blend2dData", "m_BlendDirectData"):
            payload = data(get(node, field))
            if payload is not None:
                nd[field] = scalar_fields(payload)
                for array_field in ("m_ChildThresholdArray", "m_ChildPositionArray",
                                    "m_ChildMagnitudeArray", "m_ChildPairVectorArray",
                                    "m_ChildPairAvgMagInvArray", "m_ChildBlendEventIDArray"):
                    values = get(payload, array_field)
                    if values is not None:
                        nd[field][array_field] = seq(values)
                neighbours = get(payload, "m_ChildNeighborListArray")
                if neighbours is not None:
                    nd[field]["m_ChildNeighborListArray"] = [
                        seq(get(data(x), "m_NeighborArray")) for x in seq(neighbours)]
        nodes.append(nd)
    if nodes:
        for node in nodes:
            node["child_node_indices_valid"] = [
                i for i in node["child_indices"] if 0 <= i < len(nodes)]
            node["invalid_child_node_indices"] = [
                i for i in node["child_indices"] if not 0 <= i < len(nodes)]
        row["nodes"] = nodes
    return row

controllers = []
global_counts = Counter()
for o in objects:
    if typ(o) != "AnimatorController": continue
    c = read(o)
    if c is None or name(c) not in plant_names: continue
    cc = get(c, "m_Controller")
    if cc is None: continue
    names = name_map(c)
    layers = []
    state_machines = []
    for li, layer0 in enumerate(seq(get(cc, "m_LayerArray"))):
        layer = data(layer0)
        ld = scalar_fields(layer)
        idx = ld.get("m_StateMachineIndex")
        if isinstance(idx, int): ld["state_machine_index"] = idx
        layers.append({"index": li, **ld})
    machine_array = seq(get(cc, "m_StateMachineArray"))
    for mi, machine0 in enumerate(machine_array):
        machine = data(machine0)
        md = scalar_fields(machine)
        states = []
        for si, state0 in enumerate(seq(get(machine, "m_StateConstantArray"))):
            state = data(state0)
            sd = scalar_fields(state)
            for field in ("m_NameID", "m_FullPathID", "m_PathID", "m_TagID"):
                value = sd.get(field)
                if isinstance(value, int): sd[field + "_name"] = names.get(value & 0xffffffff)
            transitions = [decode_transition(t, names) for t in seq(get(state, "m_TransitionConstantArray"))]
            blends = [decode_blend(b, names) for b in seq(get(state, "m_BlendTreeConstantArray"))]
            leaf_info = get(state, "m_LeafInfoArray")
            states.append({"index": si, **sd, "transition_count": len(transitions),
                           "transitions": transitions, "blend_tree_constant_count": len(blends),
                           "blend_tree_constants": blends,
                           "blend_tree_constant_indices": seq(get(state, "m_BlendTreeConstantIndexArray")),
                           "leaf_info": scalar_fields(leaf_info) if leaf_info is not None else None})
        any_transitions = [decode_transition(t, names) for t in seq(get(machine, "m_AnyStateTransitionConstantArray"))]
        selectors = []
        for selector0 in seq(get(machine, "m_SelectorStateConstantArray")):
            selector = data(selector0)
            selectors.append({**scalar_fields(selector),
                "transitions": [decode_transition(t, names) for t in seq(get(selector, "m_TransitionConstantArray"))]})
        # DestinationState is an index into this machine's StateConstantArray.
        # Resolve only valid indexes and preserve the original numeric value.
        def resolve_destinations(transitions):
            for transition in transitions:
                destination = transition.get("m_DestinationState")
                if isinstance(destination, int):
                    transition["destination_state_index"] = destination
                    if 0 <= destination < len(states):
                        target = states[destination]
                        transition["destination_state_name"] = target.get("m_FullPathID_name") or target.get("m_NameID_name")
                    else:
                        transition["destination_state_name"] = None
        for state in states:
            resolve_destinations(state["transitions"])
        resolve_destinations(any_transitions)
        for selector in selectors:
            resolve_destinations(selector["transitions"])
            selector["full_path_name"] = names.get(int(selector.get("m_FullPathID", 0)) & 0xffffffff)
        default_index = md.get("m_DefaultState")
        default_name = (states[default_index].get("m_FullPathID_name") or states[default_index].get("m_NameID_name")
                        if isinstance(default_index, int) and 0 <= default_index < len(states) else None)
        state_machines.append({"index": mi, **md, "default_state_index": default_index,
                               "default_state_name": default_name, "states": states,
                               "any_state_transitions": any_transitions, "selector_states": selectors})
        global_counts["state_machines"] += 1
        global_counts["states"] += len(states)
        global_counts["transitions"] += sum(s["transition_count"] for s in states) + len(any_transitions) + sum(len(x["transitions"]) for x in selectors)
        global_counts["blend_tree_constants"] += sum(s["blend_tree_constant_count"] for s in states)
    clip_names = []
    for p in seq(get(c, "m_AnimationClips")):
        # Resolve controller-level clip pointers within the same serialized file.
        pd = scalar_fields(p)
        path_id = pd.get("m_PathID")
        file_id = pd.get("m_FileID")
        clip_row = {"file_id": file_id, "path_id": path_id}
        if isinstance(path_id, int) and file_id in (None, 0):
            target = by_key.get((key(o)[0], path_id))
            if target is not None and typ(target) == "AnimationClip":
                clip = read(target)
                clip_row["clip_name"] = name(clip)
                clip_row["clip_key"] = list(key(target))
        clip_names.append(clip_row)
    # Controller parameter metadata is stored in ControllerConstant.m_Values.
    parameter_rows = []
    values_ptr = get(get(cc, "m_Values"), "data")
    for value0 in seq(get(values_ptr, "m_ValueArray")):
        value = scalar_fields(data(value0))
        parameter_id = value.get("m_ID")
        if isinstance(parameter_id, int):
            value["name"] = names.get(parameter_id & 0xffffffff)
        parameter_rows.append(value)
    for layer in layers:
        binding = layer.get("m_Binding")
        if isinstance(binding, int):
            layer["name"] = names.get(binding & 0xffffffff)
    # BlendTreeNodeConstant.m_ClipID is a zero-based index into the
    # AnimatorController.m_AnimationClips array. 0xFFFFFFFF is the no-clip sentinel.
    # Keep raw IDs and only resolve indexes that are in range.
    for machine in state_machines:
        for state in machine["states"]:
            resolved_refs = []
            slot_rows = []
            for tree_index, tree in enumerate(state["blend_tree_constants"]):
                for node in tree.get("nodes", []):
                    clip_id = node.get("m_ClipID")
                    if isinstance(clip_id, int) and clip_id != 0xffffffff:
                        node["clip_array_index"] = clip_id
                        if 0 <= clip_id < len(clip_names):
                            node["clip_reference"] = {"resolved": True, **clip_names[clip_id]}
                            resolved_refs.append({"blend_tree_index": tree_index,
                                                  "node_index": node["node_index"],
                                                  **node["clip_reference"]})
                        else:
                            node["clip_reference"] = {"resolved": False, "reason": "clip_id_out_of_range",
                                                      "clip_array_length": len(clip_names)}
                    elif clip_id == 0xffffffff:
                        node["clip_reference"] = {"resolved": False, "reason": "no_clip_sentinel"}
            for slot_index, tree_index in enumerate(state["blend_tree_constant_indices"]):
                slot = {"slot_index": slot_index, "blend_tree_index": tree_index}
                if isinstance(tree_index, int) and 0 <= tree_index < len(state["blend_tree_constants"]):
                    slot["valid"] = True
                    slot["blend_tree"] = state["blend_tree_constants"][tree_index]
                else:
                    slot["valid"] = False
                slot_rows.append(slot)
            state["blend_tree_slots"] = slot_rows
            state["resolved_motion_clip_references"] = resolved_refs
    controllers.append({"key": list(key(o)), "name": name(c), "layers": layers,
                        "state_machines": state_machines, "name_hash_entries": len(names),
                        "parameters": parameter_rows, "controller_clip_inventory": clip_names,
                        "animation_clip_pointers": clip_names})

# Capture a small, bounded sample of the raw UnityPy structures behind state
# motion data. This is diagnostic evidence, not an inferred clip association.
serialization_debug_samples = []
for controller_obj in controllers:
    if controller_obj["name"] not in ("Peashooter", "BigGatlingPea"):
        continue
    source = by_key.get((controller_obj["key"][0], controller_obj["key"][1]))
    source_data = read(source) if source is not None else None
    cc_data = get(source_data, "m_Controller")
    sample = {"controller": controller_obj["name"], "controller_constant": describe_serialized(cc_data)}
    for machine_index, machine0 in enumerate(seq(get(cc_data, "m_StateMachineArray"))[:2]):
        machine = data(machine0)
        state_samples = []
        for state_index, state0 in enumerate(seq(get(machine, "m_StateConstantArray"))[:4]):
            state = data(state0)
            state_samples.append({"state_index": state_index,
                "state_name_hash": scalar_fields(state).get("m_NameID"),
                "state_fields": describe_serialized(state)})
        sample.setdefault("state_machines", []).append({"index": machine_index,
                                                          "states": state_samples})
    serialization_debug_samples.append(sample)

report = {"environment_object_count": len(objects), "plant_type_count": len(plant_types),
          "plant_controller_names": sorted(plant_names), "plant_controller_count": len(controllers),
          "serialization_debug_samples": serialization_debug_samples,
          "embedded_graph_counts": dict(global_counts), "controllers": controllers,
          "read_errors": dict(errors),
          "method": "AnimatorController.m_Controller -> m_LayerArray/m_StateMachineArray -> StateConstant and TransitionConstant arrays",
          "limitations": ["Unity serialized controller constants are decoded; runtime parameter evaluation is not simulated.",
                          "BlendTreeNodeConstant.m_ClipID is resolved against AnimatorController.m_AnimationClips by zero-based index; out-of-range IDs and 0xFFFFFFFF no-clip sentinels remain explicitly unresolved.",
                          "Blend-tree child node indices are validated within each BlendTreeConstant.m_NodeArray; runtime parameter evaluation and actual blend weights are not simulated."]}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"plant_controller_count": len(controllers), "embedded_graph_counts": dict(global_counts),
                  "read_errors": dict(errors), "report": str(OUT)}, ensure_ascii=False, indent=2))
