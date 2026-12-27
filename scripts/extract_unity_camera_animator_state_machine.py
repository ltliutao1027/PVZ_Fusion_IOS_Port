#!/usr/bin/env python3
"""Extract the exact Mecanim state-machine graph for the recovered Camera controller."""
from collections import Counter
from pathlib import Path
import json

INPUT = Path("work/unity-input/data.unity3d")
OUT = Path("unity-camera-animator-state-machine-report.json")
CONTROLLER_FILE = "sharedassets1.assets"
CONTROLLER_PATH_ID = 6
MAX_DEPTH = 8
MAX_ITEMS = 500

def attrs(value):
    if isinstance(value, dict):
        return value
    result = {}
    try:
        result.update(vars(value))
    except Exception:
        pass
    for cls in type(value).__mro__:
        slots = getattr(cls, "__slots__", ())
        if isinstance(slots, str):
            slots = (slots,)
        for name in slots:
            if name not in ("__dict__", "__weakref__") and name not in result:
                try:
                    result[name] = getattr(value, name)
                except Exception:
                    pass
    return result

def get(value, name, default=None):
    try:
        return getattr(value, name)
    except Exception:
        return attrs(value).get(name, default)

def seq(value):
    try:
        return list(value) if value is not None else []
    except Exception:
        return []

def ptr(value):
    if value is None:
        return None
    data = attrs(value)
    path_id = data.get("m_PathID", data.get("path_id"))
    file_id = data.get("m_FileID", data.get("file_id", 0))
    if path_id is None:
        path_id = get(value, "m_PathID", get(value, "path_id"))
    if path_id is None:
        return None
    try:
        return {"file_id": int(file_id or 0), "path_id": int(path_id)}
    except (TypeError, ValueError):
        return None

def plain(value, depth=0):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    p = ptr(value)
    if p is not None:
        return {"kind": "PPtr", **p}
    if depth >= MAX_DEPTH:
        return {"truncated": True, "type": type(value).__name__}
    if isinstance(value, dict):
        items = list(value.items())
    elif isinstance(value, (list, tuple)):
        items = list(enumerate(value))
    else:
        items = [(k, v) for k, v in attrs(value).items()
                 if not str(k).startswith("_") and k not in ("object_reader", "assets_file", "reader")]
    result = {}
    for key, child in items[:MAX_ITEMS]:
        result[str(key)] = plain(child, depth + 1)
    if len(items) > MAX_ITEMS:
        result["__truncated_items__"] = len(items) - MAX_ITEMS
    return result

def main():
    if not INPUT.is_file():
        raise SystemExit(f"Missing Unity input: {INPUT}")
    import UnityPy
    env = UnityPy.load(str(INPUT))
    objects = list(env.objects)
    index = {}
    files = {}
    for obj in objects:
        filename = str(get(get(obj, "assets_file"), "name", "<unknown>"))
        path_id = int(get(obj, "path_id", 0))
        index[(filename, path_id)] = obj
        files[filename] = get(obj, "assets_file")

    cache = {}
    errors = Counter()
    def read(obj):
        key = (str(get(get(obj, "assets_file"), "name", "<unknown>")), int(get(obj, "path_id", 0)))
        if key not in cache:
            try:
                cache[key] = obj.read()
            except Exception as exc:
                cache[key] = None
                errors[type(exc).__name__] += 1
        return cache[key]

    def resolve(owner_file, value, expected=None):
        p = ptr(value)
        if not p or not p["path_id"]:
            return None, "null"
        target_file = owner_file
        if p["file_id"]:
            source = files.get(owner_file)
            externals = seq(get(source, "externals")) if source is not None else []
            if p["file_id"] < 1 or p["file_id"] > len(externals):
                return None, "invalid-file-id"
            external = externals[p["file_id"] - 1]
            target_file = str(get(external, "name", "") or get(external, "path", ""))
            target_file = target_file.replace("\\", "/").split("/")[-1]
        obj = index.get((target_file, p["path_id"]))
        if obj is None:
            return None, "unresolved-exact-file"
        kind = str(get(get(obj, "type"), "name", get(obj, "type", "unknown"))).rsplit(".", 1)[-1]
        if expected and kind != expected:
            return None, "unexpected-type:" + kind
        return obj, "resolved"

    def object_row(obj, expected=None):
        if obj is None:
            return None
        data = read(obj)
        if data is None:
            return {"path_id": int(get(obj, "path_id", 0)), "read_status": "unreadable"}
        return {"serialized_file": str(get(get(obj, "assets_file"), "name", "<unknown>")),
                "path_id": int(get(obj, "path_id", 0)),
                "type": str(get(get(obj, "type"), "name", get(obj, "type", "unknown"))).rsplit(".", 1)[-1],
                "name": str(get(data, "m_Name", "") or ""),
                "fields": plain(data)}

    controller = index.get((CONTROLLER_FILE, CONTROLLER_PATH_ID))
    if controller is None:
        raise SystemExit(f"Controller not found: {CONTROLLER_FILE} path_id={CONTROLLER_PATH_ID}")
    controller_data = read(controller)
    if controller_data is None:
        raise SystemExit("Camera AnimatorController could not be read")
    controller_debug = {
        "python_type": type(controller_data).__name__,
        "module": type(controller_data).__module__,
        "attribute_keys": sorted(str(k) for k in attrs(controller_data).keys()),
        "matching_dir_names": sorted(n for n in dir(controller_data)
                                     if any(token in n.lower() for token in ("layer", "state", "controller", "parameter"))),
        "repr": repr(controller_data)[:4000],
    }
    # This APK stores the runtime state graph in ControllerConstant rather than
    # the editor-facing m_AnimatorLayers / AnimatorStateMachine object graph.
    controller_constant = get(controller_data, "m_Controller")

    visited_machines = set()
    visited_states = set()
    visited_transitions = set()
    def transition_row(owner_file, value, source_state=None, kind="state"):
        obj, status = resolve(owner_file, value, "AnimatorStateTransition")
        if obj is None:
            return {"pointer": ptr(value), "resolution": status}
        key = (str(get(get(obj, "assets_file"), "name", "")), int(get(obj, "path_id", 0)))
        if key in visited_transitions:
            return {"pointer": ptr(value), "target": list(key), "resolution": status, "duplicate": True}
        visited_transitions.add(key)
        data = read(obj)
        if data is None:
            return {"pointer": ptr(value), "target": list(key), "resolution": "read-error"}
        fields = {}
        for field in ("m_Conditions", "m_DstState", "m_DstStateMachine", "m_TransitionDuration",
                      "m_TransitionOffset", "m_ExitTime", "m_HasExitTime", "m_HasFixedDuration",
                      "m_InterruptionSource", "m_OrderedInterruption", "m_CanTransitionToSelf",
                      "m_Mute", "m_Solo", "m_Name"):
            v = get(data, field)
            if v is not None:
                fields[field] = plain(v)
        dst_state, dst_state_status = resolve(key[0], get(data, "m_DstState"), "AnimatorState")
        dst_machine, dst_machine_status = resolve(key[0], get(data, "m_DstStateMachine"), "AnimatorStateMachine")
        return {"target": list(key), "type": "AnimatorStateTransition", "source_state": source_state,
                "transition_kind": kind, "resolution": status, "fields": fields,
                "destination_state": object_row(dst_state), "destination_state_resolution": dst_state_status,
                "destination_state_machine": object_row(dst_machine),
                "destination_state_machine_resolution": dst_machine_status}

    def state_row(owner_file, value):
        obj, status = resolve(owner_file, value, "AnimatorState")
        if obj is None:
            return {"pointer": ptr(value), "resolution": status}
        key = (str(get(get(obj, "assets_file"), "name", "")), int(get(obj, "path_id", 0)))
        if key in visited_states:
            return {"target": list(key), "resolution": status, "duplicate": True}
        visited_states.add(key)
        data = read(obj)
        if data is None:
            return {"target": list(key), "resolution": "read-error"}
        transitions = [transition_row(key[0], x, str(get(data, "m_Name", "") or ""))
                       for x in seq(get(data, "m_Transitions"))]
        motion, motion_status = resolve(key[0], get(data, "m_Motion"))
        fields = {}
        for field in ("m_Name", "m_Speed", "m_CycleOffset", "m_IKOnFeet", "m_WriteDefaultValues",
                      "m_SpeedParameterActive", "m_Mirror", "m_MirrorParameterActive",
                      "m_CycleOffsetParameterActive", "m_TimeParameterActive", "m_Tag"):
            v = get(data, field)
            if v is not None:
                fields[field] = plain(v)
        return {"target": list(key), "type": "AnimatorState", "resolution": status,
                "fields": fields, "motion": object_row(motion), "motion_resolution": motion_status,
                "transitions": transitions}

    def machine_row(owner_file, value, depth=0):
        obj, status = resolve(owner_file, value, "AnimatorStateMachine")
        if obj is None:
            return {"pointer": ptr(value), "resolution": status}
        key = (str(get(get(obj, "assets_file"), "name", "")), int(get(obj, "path_id", 0)))
        if key in visited_machines:
            return {"target": list(key), "resolution": status, "duplicate": True}
        if depth > MAX_DEPTH:
            return {"target": list(key), "resolution": "depth-limit"}
        visited_machines.add(key)
        data = read(obj)
        if data is None:
            return {"target": list(key), "resolution": "read-error"}
        children = []
        for child in seq(get(data, "m_ChildStates")):
            child_state = get(child, "m_State")
            children.append({"position": plain(get(child, "m_Position")),
                             "state": state_row(key[0], child_state)})
        submachines = []
        for child in seq(get(data, "m_ChildStateMachines")):
            submachines.append({"position": plain(get(child, "m_Position")),
                                "state_machine": machine_row(key[0], get(child, "m_StateMachine"), depth + 1)})
        any_transitions = [transition_row(key[0], x, kind="any-state")
                           for x in seq(get(data, "m_AnyStateTransitions"))]
        entry_transitions = [transition_row(key[0], x, kind="entry")
                             for x in seq(get(data, "m_EntryTransitions"))]
        default_state, default_status = resolve(key[0], get(data, "m_DefaultState"), "AnimatorState")
        return {"target": list(key), "type": "AnimatorStateMachine", "resolution": status,
                "name": str(get(data, "m_Name", "") or ""),
                "default_state": object_row(default_state), "default_state_resolution": default_status,
                "child_states": children, "child_state_machines": submachines,
                "any_state_transitions": any_transitions, "entry_transitions": entry_transitions}

    def unwrap(value):
        # UnityPy stores serialized constant arrays as OffsetPtr(data=...).
        current = value
        for _ in range(4):
            if current is None:
                return None
            data = get(current, "data")
            if data is None:
                return current
            current = data
        return current

    def items(value):
        return [unwrap(x) for x in seq(value)]

    def tos_map(value):
        result = {}
        for pair in items(value):
            pair = unwrap(pair)
            if pair is None:
                continue
            vals = seq(pair) if not isinstance(pair, dict) else []
            if len(vals) >= 2:
                try:
                    result[int(vals[0])] = str(vals[1])
                except (TypeError, ValueError):
                    pass
            else:
                raw = attrs(pair)
                if len(raw) >= 2:
                    vals = list(raw.values())
                    try:
                        result[int(vals[0])] = str(vals[1])
                    except (TypeError, ValueError):
                        pass
        return result

    constant = unwrap(get(controller_data, "m_Controller"))
    names = tos_map(get(controller_data, "m_TOS"))
    runtime_layers = []
    runtime_counts = Counter()
    if constant is not None:
        for layer_index, layer_value in enumerate(items(get(constant, "m_LayerArray"))):
            layer = unwrap(layer_value)
            if layer is None:
                continue
            sm_index = get(layer, "m_StateMachineIndex", 0)
            machines = items(get(constant, "m_StateMachineArray"))
            if not isinstance(sm_index, int) or sm_index < 0 or sm_index >= len(machines):
                runtime_layers.append({"index": layer_index, "state_machine_index": sm_index,
                                       "resolution": "invalid-state-machine-index"})
                continue
            machine = unwrap(machines[sm_index])
            state_rows = []
            state_constants = items(get(machine, "m_StateConstantArray"))
            for state_index, state_value in enumerate(state_constants):
                state = unwrap(state_value)
                if state is None:
                    continue
                state_id = get(state, "m_FullPathID", get(state, "m_PathID"))
                state_name = names.get(int(state_id), f"hash:{state_id}") if state_id is not None else f"state-index:{state_index}"
                transition_rows = []
                for transition_value in items(get(state, "m_TransitionConstantArray")):
                    transition = unwrap(transition_value)
                    if transition is None:
                        continue
                    transition_id = get(transition, "m_FullPathID", get(transition, "m_ID"))
                    transition_name = names.get(int(transition_id), f"hash:{transition_id}") if transition_id is not None else "unnamed"
                    conditions = []
                    for condition_value in items(get(transition, "m_ConditionConstantArray")):
                        condition = unwrap(condition_value)
                        if condition is None:
                            continue
                        event_id = get(condition, "m_EventID")
                        conditions.append({
                            "event_id": event_id,
                            "event_name": names.get(int(event_id), f"hash:{event_id}") if event_id is not None else None,
                            "mode": get(condition, "m_ConditionMode"),
                            "event_threshold": get(condition, "m_EventThreshold"),
                            "exit_time": get(condition, "m_ExitTime")
                        })
                    destination = get(transition, "m_DestinationState")
                    transition_rows.append({
                        "name": transition_name, "id": transition_id,
                        "destination_state_index": destination,
                        "destination_state_name": (names.get(int(get(state_constants[destination], "m_FullPathID")),
                            f"hash:{get(state_constants[destination], 'm_FullPathID')}") if isinstance(destination, int) and 0 <= destination < len(state_constants) else None),
                        "duration": get(transition, "m_TransitionDuration"),
                        "offset": get(transition, "m_TransitionOffset"),
                        "exit_time": get(transition, "m_ExitTime"),
                        "has_exit_time": get(transition, "m_HasExitTime"),
                        "has_fixed_duration": get(transition, "m_HasFixedDuration"),
                        "interruption_source": get(transition, "m_InterruptionSource"),
                        "ordered_interruption": get(transition, "m_OrderedInterruption"),
                        "can_transition_to_self": get(transition, "m_CanTransitionToSelf"),
                        "conditions": conditions
                    })
                    runtime_counts["transitions"] += 1
                blend_trees = items(get(state, "m_BlendTreeConstantArray"))
                clip_indices = []
                for tree_value in blend_trees:
                    tree = unwrap(tree_value)
                    for node_value in items(get(tree, "m_NodeArray")):
                        node = unwrap(node_value)
                        clip_indices.append(get(node, "m_ClipID"))
                state_rows.append({
                    "index": state_index, "name": state_name, "full_path_id": state_id,
                    "loop": get(state, "m_Loop"), "speed": get(state, "m_Speed"),
                    "write_default_values": get(state, "m_WriteDefaultValues"),
                    "clip_indices": clip_indices, "transitions": transition_rows
                })
                runtime_counts["states"] += 1
            runtime_layers.append({
                "index": layer_index, "name_hash": get(layer, "m_Binding"),
                "name": names.get(int(get(layer, "m_Binding", -1)), "unknown"),
                "state_machine_index": sm_index,
                "default_state_index": get(machine, "m_DefaultState"),
                "states": state_rows
            })
            runtime_counts["state_machines"] += 1

    layers = []
    for i, layer in enumerate(seq(get(controller_data, "m_AnimatorLayers"))):
        layer_name = str(get(layer, "m_Name", "") or "")
        machine, machine_status = resolve(CONTROLLER_FILE, get(layer, "m_StateMachine"), "AnimatorStateMachine")
        layers.append({"index": i, "name": layer_name, "state_machine_resolution": machine_status,
                       "state_machine": machine_row(CONTROLLER_FILE, get(layer, "m_StateMachine"))})
    report = {
        "title": "Camera AnimatorController exact state-machine and transition graph",
        "source_controller": {"serialized_file": CONTROLLER_FILE, "path_id": CONTROLLER_PATH_ID,
                               "name": str(get(controller_data, "m_Name", "") or "")},
        "controller_layers": layers,
        "controller_debug": controller_debug,
        "controller_constant_graph": plain(controller_constant, depth=24),
        "controller_tos": plain(get(controller_data, "m_TOS"), depth=24),
        "runtime_state_machine_graph": runtime_layers,
        "runtime_graph_counts": dict(runtime_counts),
        "counts": {"state_machines": len(visited_machines), "states": len(visited_states),
                   "transitions": len(visited_transitions)},
        "read_errors": dict(errors),
        "limitations": [
            "Only exact PPtr file_id table mappings are used; no global path_id guessing.",
            "Transition parameter and condition fields are serialized values; runtime parameter semantics require separate script analysis.",
            "Missing fields are omitted rather than inferred."
        ]
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"controller": report["source_controller"], "counts": report["counts"],
                      "layer_names": [x["name"] for x in layers], "read_errors": dict(errors),
                      "report": str(OUT)}, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
