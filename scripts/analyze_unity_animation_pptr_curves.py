#!/usr/bin/env python3
"""Decode AnimationClip PPtr curve metadata and Sprite object references.

This report deliberately keeps generic-binding rows, pptrCurveMapping entries,
and serialized m_PPtrCurves keyframes as separate evidence sets. It only joins a
PPtrCurve to a GenericBinding when path/attribute/class identifiers agree.
"""
from collections import Counter, defaultdict
from pathlib import Path
import json
import math
import struct
import UnityPy

INPUT = Path("work/unity-input/data.unity3d")
STATE_REPORT = Path("unity-plant-animation-state-graph-report.json")
RELATIVE_REPORT = Path("unity-animation-relative-path-report.json")
OUT = Path("unity-animation-pptr-curve-report.json")
SAMPLE_LIMIT = 80

def get(v, n, default=None):
    if isinstance(v, dict):
        return v.get(n, default)
    try:
        return getattr(v, n)
    except Exception:
        return default

def attrs(v):
    if v is None:
        return {}
    if isinstance(v, dict):
        return v
    out = {}
    try:
        out.update(vars(v))
    except Exception:
        pass
    try:
        for n in dir(v):
            if n.startswith("_") or n in out or n == "object_reader":
                continue
            try:
                x = getattr(v, n)
                if not callable(x):
                    out[n] = x
            except Exception:
                pass
    except Exception:
        pass
    return out

def seq(v):
    try:
        return list(v) if v is not None else []
    except Exception:
        return []

def obj_type(o):
    return str(get(get(o, "type"), "name", get(o, "type", "unknown")))

def obj_key(o):
    return (str(get(get(o, "assets_file"), "name", "<unknown>")), int(get(o, "path_id", 0)))

def ptr(v):
    if v is None:
        return None
    d = attrs(v)
    pid = d.get("m_PathID", d.get("path_id", get(v, "m_PathID")))
    fid = d.get("m_FileID", d.get("file_id", get(v, "m_FileID", 0)))
    if pid is None:
        return None
    try:
        return {"file_id": int(fid or 0), "path_id": int(pid)}
    except Exception:
        return None

def scalar(v):
    if v is None or isinstance(v, (str, int, float, bool)):
        return v
    try:
        return int(v)
    except Exception:
        return str(v)[:160]

def ptr_resolver(objects):
    by_key = {obj_key(o): o for o in objects}
    by_path = defaultdict(list)
    for o in objects:
        by_path[int(get(o, "path_id", 0))].append(o)
    def resolve(p, owner_file, expected=None):
        if not p or p["path_id"] == 0:
            return None, "null"
        if p["file_id"] == 0:
            candidate = by_key.get((owner_file, p["path_id"]))
            if candidate is not None and (expected is None or obj_type(candidate) == expected):
                return obj_key(candidate), "same-file"
            return None, "same-file-unresolved"
        candidates = [o for o in by_path.get(p["path_id"], [])
                      if expected is None or obj_type(o) == expected]
        if len(candidates) == 1:
            return obj_key(candidates[0]), "unique-external-path-id-candidate"
        return None, "external-ambiguous" if candidates else "external-unresolved"
    return by_key, resolve

def unwrap_offset(value):
    seen = set()
    while value is not None and id(value) not in seen and "OffsetPtr" in type(value).__name__:
        seen.add(id(value))
        nxt = get(value, "data")
        if nxt is None:
            break
        value = nxt
    return value

def decode_streamed_pptr_curves(muscle_clip, generic_bindings, mapping_rows, owner_file, resolve, sprite_name):
    """Decode streamed discrete curves using Unity's GenericBinding slot layout."""
    clip = unwrap_offset(get(muscle_clip, "m_Clip"))
    stream = get(clip, "m_StreamedClip")
    words = seq(get(stream, "data"))
    result = []
    if not words:
        return result, {"word_count": 0, "frame_count": 0, "record_count": 0, "malformed": False}
    raw = bytearray()
    for word in words:
        try:
            raw.extend(struct.pack("<I", int(word) & 0xFFFFFFFF))
        except Exception:
            return result, {"word_count": len(words), "frame_count": 0, "record_count": 0,
                            "malformed": True, "reason": "non-integer-word"}

    # Streamed curve indices address flattened curve slots, not GenericBinding
    # array positions. Transform bindings occupy 3/4 slots; other bindings 1.
    slot_to_binding = {}
    slot = 0
    for binding_index, binding in enumerate(generic_bindings):
        bd = attrs(binding)
        type_id = bd.get("typeID")
        attribute = bd.get("attribute")
        dimensions = 1
        if type_id == 4:
            if attribute in (1, 3, 4):
                dimensions = 3
            elif attribute == 2:
                dimensions = 4
        for _ in range(dimensions):
            slot_to_binding[slot] = binding_index
            slot += 1

    # Preserve the exact flattened-slot layout so clips with PPtr mappings
    # but no decoded curves can be diagnosed without guessing dimensions.
    binding_slot_ranges = []
    slot_cursor = 0
    pptr_slots = set()
    for binding_index, binding in enumerate(generic_bindings):
        bd = attrs(binding)
        type_id = bd.get("typeID")
        attribute = bd.get("attribute")
        dimensions = 1
        if type_id == 4:
            if attribute in (1, 3, 4):
                dimensions = 3
            elif attribute == 2:
                dimensions = 4
        start_slot = slot_cursor
        end_slot = slot_cursor + dimensions - 1
        is_pptr = bool(get(binding, "isPPtrCurve", False))
        binding_slot_ranges.append({
            "generic_binding_index": binding_index,
            "slot_start": start_slot,
            "slot_end": end_slot,
            "slot_count": dimensions,
            "is_pptr_curve": is_pptr,
            "path_hash": scalar(bd.get("path")),
            "attribute": scalar(attribute),
            "type_id": scalar(type_id),
            "class_id": scalar(bd.get("classID"))
        })
        if is_pptr:
            pptr_slots.update(range(start_slot, end_slot + 1))
        slot_cursor += dimensions

    frames = []
    offset = 0
    record_count = 0
    malformed = False
    reason = None
    stream_slot_counts = Counter()
    stream_slot_samples = []
    stream_value_samples = []
    pptr_slot_value_counts = defaultdict(Counter)
    pptr_slot_nonintegral_counts = Counter()
    pptr_slot_frame_samples = defaultdict(list)
    frame_index = 0
    while offset < len(raw):
        if len(raw) - offset < 8:
            malformed, reason = True, "trailing-frame-header"
            break
        frame_time, key_count = struct.unpack_from("<fi", raw, offset)
        offset += 8
        if key_count < 0 or key_count > (1 << 20) or offset + key_count * 20 > len(raw):
            malformed, reason = True, "invalid-or-truncated-frame"
            break
        records = []
        for _ in range(key_count):
            curve_slot = struct.unpack_from("<i", raw, offset)[0]
            coeff = struct.unpack_from("<4f", raw, offset + 4)
            offset += 20
            record_count += 1
            stream_slot_counts[curve_slot] += 1
            if curve_slot in pptr_slots:
                raw_value = float(coeff[3])
                pptr_slot_value_counts[curve_slot][raw_value] += 1
                pptr_slot_frame_samples[curve_slot].append({
                    "frame_index": frame_index,
                    "frame_time": scalar(frame_time),
                    "key_count_in_frame": key_count,
                    "coefficients": [scalar(x) for x in coeff]
                })
                if not math.isfinite(raw_value) or abs(raw_value - round(raw_value)) > 1e-4:
                    pptr_slot_nonintegral_counts[curve_slot] += 1
            if len(stream_slot_samples) < 160:
                binding_index_for_sample = slot_to_binding.get(curve_slot)
                binding_sample = attrs(generic_bindings[binding_index_for_sample]) if binding_index_for_sample is not None else {}
                stream_slot_samples.append({
                    "curve_slot": curve_slot,
                    "occurrences_so_far": stream_slot_counts[curve_slot],
                    "mapped_binding_index": binding_index_for_sample,
                    "mapped_is_pptr": bool(get(generic_bindings[binding_index_for_sample], "isPPtrCurve", False)) if binding_index_for_sample is not None else None,
                    "mapped_path_hash": scalar(binding_sample.get("path")) if binding_sample else None,
                    "coefficients": [scalar(x) for x in coeff]
                })
            if len(stream_value_samples) < 160:
                stream_value_samples.append({
                    "curve_slot": curve_slot,
                    "coefficients": [scalar(x) for x in coeff],
                    "value_coeff_3": scalar(coeff[3])
                })
            binding_index = slot_to_binding.get(curve_slot)
            if binding_index is None:
                continue
            binding = generic_bindings[binding_index]
            if not bool(get(binding, "isPPtrCurve", False)):
                continue
            records.append((binding_index, coeff[3]))
        frames.append((frame_time, records))
        frame_index += 1

    # Unity streamed data has a leading slope frame and a trailing +Infinity
    # sentinel. Only middle frames contain playable PPtr keyframes.
    curves = {}
    for frame_index in range(1, max(1, len(frames) - 1)):
        frame_time, records = frames[frame_index]
        if not math.isfinite(frame_time):
            continue
        for binding_index, raw_value in records:
            if not math.isfinite(raw_value):
                continue
            mapping_index = int(raw_value)
            if abs(raw_value - mapping_index) > 1e-4:
                continue
            keys = curves.setdefault(binding_index, [])
            if not keys:
                initial_index = mapping_index - 1
                if 0 <= initial_index < len(mapping_rows):
                    keys.append({"time": 0.0, "mapping_index": initial_index,
                                 "inferred_initial": True})
            if 0 <= mapping_index < len(mapping_rows):
                keys.append({"time": frame_time, "mapping_index": mapping_index,
                             "inferred_initial": False})

    for binding_index, keys in sorted(curves.items()):
        bd = attrs(generic_bindings[binding_index])
        enriched = []
        for key in keys:
            mapping = mapping_rows[key["mapping_index"]]
            enriched.append({**key,
                "sprite_name": mapping.get("resolved_sprite_name"),
                "sprite_key": mapping.get("resolved_object_key"),
                "resolution": mapping.get("resolution")})
        result.append({
            "generic_binding_index": binding_index,
            "path_hash": scalar(bd.get("path")),
            "attribute": scalar(bd.get("attribute")),
            "type_id": scalar(bd.get("typeID")),
            "class_id": scalar(bd.get("classID")),
            "keyframe_count": len(enriched),
            "keyframes": enriched
        })
    # Keep per-slot frame locations and resolve the leading-frame value against
    # pptrCurveMapping. This distinguishes initial Sprite assignment from
    # actual animated changes in subsequent frames.
    slot_frame_counts = defaultdict(Counter)
    for slot_id, samples in pptr_slot_frame_samples.items():
        for sample in samples:
            slot_frame_counts[slot_id][sample["frame_index"]] += 1
    pptr_slot_initial_values = []
    for slot_id, value_counts in sorted(pptr_slot_value_counts.items()):
        binding_index = slot_to_binding.get(slot_id)
        for value, occurrences in value_counts.most_common():
            mapping_index = int(value) if math.isfinite(value) and abs(value - round(value)) <= 1e-4 else None
            mapping_row = mapping_rows[mapping_index] if mapping_index is not None and 0 <= mapping_index < len(mapping_rows) else None
            pptr_slot_initial_values.append({
                "curve_slot": slot_id,
                "generic_binding_index": binding_index,
                "mapping_index": mapping_index,
                "occurrences": occurrences,
                "frame_indices": dict(sorted(slot_frame_counts[slot_id].items())),
                "resolved_sprite_name": mapping_row.get("resolved_sprite_name") if mapping_row else None,
                "resolved_object_key": mapping_row.get("resolved_object_key") if mapping_row else None,
                "resolution": mapping_row.get("resolution") if mapping_row else "mapping-index-out-of-range-or-noninteger"
            })
    return result, {"word_count": len(words), "frame_count": len(frames),
                    "record_count": record_count, "malformed": malformed,
                    "malformed_reason": reason, "remaining_byte_count": len(raw) - offset,
                    "flattened_curve_slot_count": slot,
                    "stream_curve_slot_unique_count": len(stream_slot_counts),
                    "stream_curve_slot_frequency": [
                        {"curve_slot": k, "occurrences": v,
                         "mapped_binding_index": slot_to_binding.get(k),
                         "mapped_is_pptr": bool(get(generic_bindings[slot_to_binding[k]], "isPPtrCurve", False)) if k in slot_to_binding else None}
                        for k, v in sorted(stream_slot_counts.items())
                    ],
                    "pptr_binding_slot_ranges": [r for r in binding_slot_ranges if r["is_pptr_curve"]],
                    "pptr_slot_initial_values": pptr_slot_initial_values,
                    "all_binding_slot_ranges": binding_slot_ranges,
                    "stream_slot_samples": stream_slot_samples,
                    "stream_value_samples": stream_value_samples,
                    "pptr_slot_value_statistics": [
                        {
                            "curve_slot": curve_slot,
                            "record_count": sum(value_counts.values()),
                            "distinct_coeff_3_values": len(value_counts),
                            "minimum_coeff_3": min(value_counts) if value_counts else None,
                            "maximum_coeff_3": max(value_counts) if value_counts else None,
                            "nonintegral_or_nonfinite_count": pptr_slot_nonintegral_counts[curve_slot],
                            "coeff_3_value_frequency": [
                                {"value": value, "occurrences": count}
                                for value, count in value_counts.most_common(64)
                            ],
                            "frame_index_frequency": [
                                {"frame_index": frame, "occurrences": count}
                                for frame, count in Counter(
                                    sample["frame_index"] for sample in pptr_slot_frame_samples[curve_slot]
                                ).most_common(64)
                            ],
                            "first_frame_samples": pptr_slot_frame_samples[curve_slot][:8],
                            "last_frame_samples": pptr_slot_frame_samples[curve_slot][-8:]
                        }
                        for curve_slot, value_counts in sorted(pptr_slot_value_counts.items())
                    ]}

def inspect_muscle_clip_payload(muscle_clip):
    """Expose DenseClip/ConstantClip payload shapes beside StreamedClip."""
    clip = unwrap_offset(get(muscle_clip, "m_Clip"))
    if clip is None:
        return {"available": False}
    result = {"available": True, "clip_type": type(clip).__name__}
    for field_name in ("m_StreamedClip", "m_DenseClip", "m_ConstantClip"):
        value = get(clip, field_name)
        if value is None:
            result[field_name] = {"present": False}
            continue
        fields = attrs(value)
        summary = {"present": True, "python_type": type(value).__name__}
        for key, item in fields.items():
            if key.startswith("m_") or key in ("data", "curve", "time", "beginTime", "sampleRate", "frameCount"):
                try:
                    length = len(item)
                except Exception:
                    length = None
                entry = {"python_type": type(item).__name__, "length": length}
                if isinstance(item, (list, tuple)):
                    entry["samples"] = [repr(x)[:180] for x in item[:4]]
                elif length is None:
                    entry["sample"] = repr(item)[:240]
                summary[key] = entry
        result[field_name] = summary
    return result

def compact_keyframe(kf, owner_file, resolve):
    kd = attrs(kf)
    value = kd.get("value", kd.get("m_Value"))
    p = ptr(value)
    target, status = resolve(p, owner_file, "Sprite") if p else (None, "not-a-pointer")
    return {
        "time": scalar(kd.get("time", kd.get("m_Time"))),
        "value_pointer": p,
        "resolved_sprite_key": list(target) if target else None,
        "resolved_sprite_name": None,
        "resolution": status
    }

if not INPUT.is_file():
    raise SystemExit(f"Missing Unity input: {INPUT}")
env = UnityPy.load(str(INPUT))
objects = list(env.objects)
by_key, resolve = ptr_resolver(objects)
read_cache = {}
read_errors = Counter()
def read(o):
    k = obj_key(o)
    if k not in read_cache:
        try:
            read_cache[k] = o.read()
        except Exception as exc:
            read_cache[k] = None
            read_errors[type(exc).__name__] += 1
    return read_cache[k]

sprite_name_cache = {}
def sprite_name(k):
    if not k:
        return None
    cache_key = tuple(k)
    if cache_key not in sprite_name_cache:
        o = by_key.get(cache_key)
        d = read(o) if o is not None and obj_type(o) == "Sprite" else None
        sprite_name_cache[cache_key] = str(get(d, "m_Name", "") or "") if d else None
    return sprite_name_cache[cache_key]

state_refs = defaultdict(list)
if STATE_REPORT.is_file():
    state_doc = json.loads(STATE_REPORT.read_text(encoding="utf-8"))
    for controller in state_doc.get("controllers", []):
        for machine in controller.get("state_machines", []):
            for state in machine.get("states", []):
                for clip in state.get("resolved_motion_clip_references", []):
                    ck = clip.get("clip_key")
                    if isinstance(ck, list) and len(ck) == 2:
                        state_refs[(str(ck[0]), int(ck[1]))].append({
                            "controller_key": controller.get("key"),
                            "controller_name": controller.get("name"),
                            "state_name": state.get("m_FullPathID_name") or state.get("m_NameID_name"),
                            "blend_tree_index": clip.get("blend_tree_index"),
                            "node_index": clip.get("node_index")
                        })

relative_candidates = defaultdict(list)
if RELATIVE_REPORT.is_file():
    relative_doc = json.loads(RELATIVE_REPORT.read_text(encoding="utf-8"))
    for row in relative_doc.get("plant_state_clip_binding_candidates", []):
        ck = row.get("clip_key")
        if isinstance(ck, list) and len(ck) == 2:
            relative_candidates[(str(ck[0]), int(ck[1]))] = row.get("top_candidates", [])

clip_rows = []
diagnostic_rows = []
counts = Counter()
pptr_binding_total = 0
mapping_total = 0
keyframe_total = 0
resolved_sprite_keyframes = 0
matched_binding_curve_pairs = 0
for obj in objects:
    if obj_type(obj) != "AnimationClip":
        continue
    d = read(obj)
    if d is None:
        continue
    ck = obj_key(obj)
    binding_root = get(d, "m_ClipBindingConstant")
    generic = seq(get(binding_root, "genericBindings"))
    mapping = seq(get(binding_root, "pptrCurveMapping"))
    pptr_binding_rows = []
    for index, binding in enumerate(generic):
        bd = attrs(binding)
        is_pptr = bool(bd.get("isPPtrCurve", False))
        if not is_pptr:
            continue
        pptr_binding_rows.append({
            "generic_binding_index": index,
            "path_hash": scalar(bd.get("path")),
            "attribute": scalar(bd.get("attribute")),
            "type_id": scalar(bd.get("typeID")),
            "class_id": scalar(bd.get("classID")),
            "is_pptr_curve": is_pptr
        })
    mapping_rows = []
    for index, item in enumerate(mapping):
        p = ptr(item)
        target, status = resolve(p, ck[0], "Sprite") if p else (None, "not-a-pointer")
        mapping_rows.append({
            "mapping_index": index,
            "pointer": p,
            "resolved_object_key": list(target) if target else None,
            "resolved_object_type": obj_type(by_key[target]) if target else None,
            "resolved_sprite_name": sprite_name(list(target)) if target else None,
            "resolution": status
        })
    muscle_clip = get(d, "m_MuscleClip")
    streamed_pptr_curves, streamed_pptr_diagnostics = decode_streamed_pptr_curves(
        muscle_clip, generic, mapping_rows, ck[0], resolve, sprite_name
    )
    muscle_clip_payload_diagnostics = inspect_muscle_clip_payload(muscle_clip)
    clip_fields = attrs(d)
    pptr_curves_value = clip_fields.get("m_PPtrCurves")
    pptr_curves = seq(pptr_curves_value)
    if (pptr_binding_rows or mapping_rows) and len(diagnostic_rows) < 12:
        related = {}
        for field_name, field_value in clip_fields.items():
            if any(token in str(field_name).lower() for token in ("pptr", "curve", "binding")):
                try:
                    field_length = len(field_value)
                except Exception:
                    field_length = None
                related[str(field_name)] = {
                    "python_type": type(field_value).__name__,
                    "length": field_length,
                    "repr": repr(field_value)[:240]
                }
        diagnostic_rows.append({
            "clip_key": list(ck),
            "clip_name": str(get(d, "m_Name", "") or ""),
            "data_python_type": type(d).__name__,
            "related_fields": related
        })
    curve_rows = []
    for curve_index, curve in enumerate(pptr_curves):
        cd = attrs(curve)
        curve_path = scalar(cd.get("path"))
        curve_attribute = scalar(cd.get("attribute"))
        curve_class = scalar(cd.get("classID", cd.get("classId")))
        keyframes = seq(cd.get("curve", cd.get("m_Curve")))
        frame_rows = []
        for frame_index, keyframe in enumerate(keyframes):
            frame = compact_keyframe(keyframe, ck[0], resolve)
            frame["keyframe_index"] = frame_index
            if frame["resolved_sprite_key"]:
                frame["resolved_sprite_name"] = sprite_name(frame["resolved_sprite_key"])
                resolved_sprite_keyframes += 1
            frame_rows.append(frame)
        possible_bindings = [
            b for b in pptr_binding_rows
            if b["path_hash"] == curve_path
            and (curve_attribute is None or b["attribute"] == curve_attribute)
            and (curve_class is None or b["class_id"] == curve_class)
        ]
        if possible_bindings:
            matched_binding_curve_pairs += 1
        curve_rows.append({
            "pptr_curve_index": curve_index,
            "path_hash": curve_path,
            "attribute": curve_attribute,
            "class_id": curve_class,
            "script": ptr(cd.get("script")),
            "keyframe_count": len(frame_rows),
            "keyframes": frame_rows,
            "matching_generic_bindings": possible_bindings,
            "binding_match_status": "matched-by-path-attribute-class" if possible_bindings else "unmatched"
        })
        keyframe_total += len(frame_rows)
    pptr_binding_total += len(pptr_binding_rows)
    mapping_total += len(mapping_rows)
    counts["clips_with_pptr_bindings"] += bool(pptr_binding_rows)
    counts["clips_with_pptr_mapping"] += bool(mapping_rows)
    counts["clips_with_pptr_curve_payload"] += bool(pptr_curves)
    counts["pptr_curve_payload_without_binding"] += bool(pptr_curves and not pptr_binding_rows)
    counts["mapping_entries_resolved_as_sprite"] += sum(
        row["resolved_object_type"] == "Sprite" for row in mapping_rows
    )
    counts["mapping_entries_unresolved_or_other"] += sum(
        row["resolved_object_type"] != "Sprite" for row in mapping_rows
    )
    counts["pptr_keyframes_with_sprite_reference"] += sum(
        bool(frame["resolved_sprite_key"])
        for curve in curve_rows for frame in curve["keyframes"]
    )
    counts["pptr_curve_rows_matched_to_generic_binding"] += sum(
        row["binding_match_status"] == "matched-by-path-attribute-class" for row in curve_rows
    )
    if pptr_binding_rows or mapping_rows or curve_rows or ck in state_refs:
        clip_rows.append({
            "clip_key": list(ck),
            "clip_name": str(get(d, "m_Name", "") or ""),
            "state_references": state_refs.get(ck, []),
            "generic_binding_count": len(generic),
            "pptr_generic_bindings": pptr_binding_rows,
            "pptr_curve_mapping_count": len(mapping_rows),
            "pptr_curve_mapping": mapping_rows,
            "serialized_pptr_curve_count": len(curve_rows),
            "serialized_pptr_curves": curve_rows,
            "streamed_pptr_curve_count": len(streamed_pptr_curves),
            "streamed_pptr_curves": streamed_pptr_curves,
            "streamed_pptr_diagnostics": streamed_pptr_diagnostics,
            "muscle_clip_payload_diagnostics": muscle_clip_payload_diagnostics,
            "hierarchy_candidates": relative_candidates.get(ck, [])[:10]
        })

report = {
    "environment_object_count": len(objects),
    "animation_clip_count": sum(1 for o in objects if obj_type(o) == "AnimationClip"),
    "clips_with_state_references": len(state_refs),
    "clips_with_pptr_evidence": len(clip_rows),
    "pptr_generic_binding_total": pptr_binding_total,
    "pptr_curve_mapping_entry_total": mapping_total,
    "serialized_pptr_keyframe_total": keyframe_total,
    "resolved_sprite_keyframe_total": resolved_sprite_keyframes,
    "matched_pptr_curve_to_generic_binding_total": matched_binding_curve_pairs,
    "streamed_pptr_curve_total": sum(len(row.get("streamed_pptr_curves", [])) for row in clip_rows),
    "streamed_pptr_keyframe_total": sum(curve["keyframe_count"] for row in clip_rows for curve in row.get("streamed_pptr_curves", [])),
    "counts": dict(counts),
    "clips": clip_rows,
    "diagnostics": diagnostic_rows,
    "read_errors": dict(read_errors),
    "interpretation_notes": [
        "pptrCurveMapping entries, GenericBinding rows, and m_PPtrCurves keyframes are preserved as separate serialized structures.",
        "A PPtrCurve is joined to a GenericBinding only when path hash, attribute, and class identifier agree; no positional zip is assumed.",
        "A resolved Sprite PPtr proves the serialized object reference, not that the Sprite is visible in every runtime state.",
        "External PPtrs resolved by a unique PathID are candidates because Unity file identity may be ambiguous across serialized files.",
        "A path hash match is a hierarchy candidate and may collide; it is not treated as semantic proof.",
        "Unity streamed discrete PPtr curves are decoded from StreamedClip.data. Stream curve indices address flattened binding slots (Transform bindings occupy 3 or 4 slots); the fourth coefficient (StreamedCurveKey.Value) is the PPtr mapping index. Leading slope and trailing infinity sentinel frames are excluded, and initial mapping index (current index minus one) is inferred per uTinyRipper convention."
    ]
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: report[k] for k in (
    "animation_clip_count", "clips_with_state_references", "clips_with_pptr_evidence",
    "pptr_generic_binding_total", "pptr_curve_mapping_entry_total",
    "serialized_pptr_keyframe_total", "resolved_sprite_keyframe_total",
    "matched_pptr_curve_to_generic_binding_total", "counts", "read_errors"
)}, ensure_ascii=False, indent=2))
