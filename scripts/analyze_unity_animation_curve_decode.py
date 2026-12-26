#!/usr/bin/env python3
"""Decode Unity StreamedClip word streams and correlate them with clip bindings."""
from collections import Counter
from pathlib import Path
import json
import math
import struct

INPUT = Path("work/unity-input/data.unity3d")
OUT = Path("unity-animation-curve-decode-report.json")
TARGET = "AnimationClip"
MAX_KEYS_PER_FRAME = 1 << 20
SAMPLE_LIMIT = 12


def attrs(value):
    result = {}
    if value is None:
        return result
    try:
        result.update(vars(value))
    except Exception:
        pass
    try:
        for name in dir(value):
            if name.startswith("_") or name in result or name == "object_reader":
                continue
            try:
                item = getattr(value, name)
            except Exception:
                continue
            if not callable(item):
                result[name] = item
    except Exception:
        pass
    return result


def get(value, name, default=None):
    if isinstance(value, dict):
        return value.get(name, default)
    try:
        return getattr(value, name)
    except Exception:
        return default


def unwrap_offset(value):
    seen = set()
    while value is not None and id(value) not in seen:
        seen.add(id(value))
        if "OffsetPtr" not in type(value).__name__:
            break
        nxt = get(value, "data")
        if nxt is None:
            break
        value = nxt
    return value


def as_list(value):
    if value is None:
        return []
    try:
        return list(value)
    except Exception:
        return []


def decode_stream(words, declared_curve_count, declared_discrete_count):
    raw = bytearray()
    for word in words:
        try:
            raw.extend(struct.pack("<I", int(word) & 0xFFFFFFFF))
        except Exception:
            return {"error": "non_integer_word", "word_count": len(words)}
    result = {
        "word_count": len(words), "byte_count": len(raw), "frame_count": 0,
        "finite_frame_count": 0, "sentinel_frame_count": 0,
        "key_count": 0, "curve_indices": [], "out_of_range_index_count": 0,
        "non_finite_coefficient_count": 0, "malformed": False,
        "malformed_reason": None, "frames": []
    }
    curve_indices = set()
    offset = 0
    while offset < len(raw):
        if len(raw) - offset < 8:
            result["malformed"] = True
            result["malformed_reason"] = "trailing_bytes_before_frame_header"
            break
        frame_time, key_count = struct.unpack_from("<fi", raw, offset)
        offset += 8
        result["frame_count"] += 1
        if key_count < 0 or key_count > MAX_KEYS_PER_FRAME:
            result["malformed"] = True
            result["malformed_reason"] = "implausible_key_count"
            break
        required = key_count * 20
        if len(raw) - offset < required:
            result["malformed"] = True
            result["malformed_reason"] = "truncated_frame_keys"
            break
        frame_indices = []
        frame_coefficients = []
        for _ in range(key_count):
            curve_index = struct.unpack_from("<i", raw, offset)[0]
            coeff = struct.unpack_from("<4f", raw, offset + 4)
            offset += 20
            frame_indices.append(curve_index)
            curve_indices.add(curve_index)
            if any(not math.isfinite(x) for x in coeff):
                result["non_finite_coefficient_count"] += 1
            frame_coefficients.append(coeff)
            if curve_index < 0 or curve_index >= declared_curve_count + declared_discrete_count:
                result["out_of_range_index_count"] += 1
        result["key_count"] += key_count
        if math.isfinite(frame_time):
            result["finite_frame_count"] += 1
        else:
            result["sentinel_frame_count"] += 1
        if len(result["frames"]) < SAMPLE_LIMIT:
            result["frames"].append({
                "time": frame_time if math.isfinite(frame_time) else str(frame_time),
                "key_count": key_count,
                "curve_indices_sample": frame_indices[:SAMPLE_LIMIT],
                "coefficient_sample": [list(x) for x in frame_coefficients[:2]]
            })
    result["curve_indices"] = sorted(curve_indices)[:500]
    result["unique_curve_index_count"] = len(curve_indices)
    result["remaining_byte_count"] = len(raw) - offset
    return result



def sample_stream_curves(words, target_indices, limit=12):
    targets = set(target_indices)
    if not targets:
        return {}
    raw = bytearray()
    for word in words:
        raw.extend(struct.pack("<I", int(word) & 0xFFFFFFFF))
    found = {index: [] for index in targets}
    offset = 0
    while offset + 8 <= len(raw):
        frame_time, key_count = struct.unpack_from("<fi", raw, offset)
        offset += 8
        if key_count < 0 or key_count > MAX_KEYS_PER_FRAME or offset + key_count * 20 > len(raw):
            break
        for _ in range(key_count):
            curve_index = struct.unpack_from("<i", raw, offset)[0]
            coeff = struct.unpack_from("<4f", raw, offset + 4)
            offset += 20
            if curve_index in targets and len(found[curve_index]) < limit:
                found[curve_index].append({
                    "time": frame_time if math.isfinite(frame_time) else str(frame_time),
                    "coefficients": list(coeff)
                })
    return {str(index): samples for index, samples in found.items() if samples}


def summarize_binding(binding):
    fields = attrs(binding)
    output = {}
    for key in ("path", "attribute", "typeID", "classID", "customType",
                "isPPtrCurve", "isIntCurve", "isSerializeReferenceCurve", "metaData"):
        if key in fields:
            value = fields[key]
            if isinstance(value, (str, int, float, bool)) or value is None:
                output[key] = value
            else:
                output[key] = str(value)[:160]
    script = fields.get("script")
    if script is not None:
        sd = attrs(script)
        output["script"] = {
            "file_id": sd.get("m_FileID", sd.get("file_id")),
            "path_id": sd.get("m_PathID", sd.get("path_id"))
        }
    return output


if not INPUT.is_file():
    raise SystemExit(f"Missing original Unity bundle: {INPUT}")
try:
    import UnityPy
except Exception as exc:
    raise SystemExit(f"UnityPy import failed: {exc}")

env = UnityPy.load(str(INPUT))
rows = []
counts = Counter()
curve_count_dist = Counter()
binding_count_dist = Counter()
dense_curve_dist = Counter()
constant_value_count_dist = Counter()
index_array_length_dist = Counter()
index_array_active_count_dist = Counter()
value_delta_length_dist = Counter()
index_stream_overlap_dist = Counter()
active_muscle_samples = []
active_muscle_clip_count = 0
error_counts = Counter()

for obj in env.objects:
    typ = getattr(getattr(obj, "type", None), "name", str(getattr(obj, "type", "")))
    if typ != TARGET:
        continue
    try:
        data = obj.read()
        name = str(get(data, "m_Name", "") or "")
        muscle = get(data, "m_MuscleClip")
        clip_ptr = get(muscle, "m_Clip")
        clip = unwrap_offset(clip_ptr)
        stream = get(clip, "m_StreamedClip")
        dense = get(clip, "m_DenseClip")
        constant = get(clip, "m_ConstantClip")
        binding = get(data, "m_ClipBindingConstant")

        stream_words = as_list(get(stream, "data"))
        stream_curve_count = int(get(stream, "curveCount", 0) or 0)
        discrete_curve_count = int(get(stream, "discreteCurveCount", 0) or 0)
        dense_curve_count = int(get(dense, "m_CurveCount", 0) or 0)
        dense_samples = as_list(get(dense, "m_SampleArray"))
        constant_values = as_list(get(constant, "data"))
        index_array = as_list(get(muscle, "m_IndexArray"))
        value_array_delta = as_list(get(muscle, "m_ValueArrayDelta"))
        value_array_reference_pose = as_list(get(muscle, "m_ValueArrayReferencePose"))
        active_indices = [int(x) for x in index_array if isinstance(x, int) and x >= 0]
        delta_samples = []
        for item in value_array_delta[:SAMPLE_LIMIT]:
            delta_samples.append({"start": get(item, "m_Start"), "stop": get(item, "m_Stop")})
        delta_pose = get(muscle, "m_DeltaPose")
        dof_array = as_list(get(delta_pose, "m_DoFArray"))
        tdof_array = as_list(get(delta_pose, "m_TDoFArray"))
        goal_array = as_list(get(delta_pose, "m_GoalArray"))
        active_value_delta_details = []
        for index in active_indices:
            if 0 <= index < len(value_array_delta):
                item = value_array_delta[index]
                active_value_delta_details.append({
                    "index": index,
                    "fields": {key: get(item, key) for key in ("m_Start", "m_Stop")}
                })

        def compact_value(value, depth=0):
            if value is None or isinstance(value, (str, int, float, bool)):
                return value
            if isinstance(value, (list, tuple)):
                return [compact_value(x, depth + 1) for x in value[:32]]
            if depth >= 4:
                return type(value).__name__
            fields = attrs(value)
            compact = {}
            for field_name, field_value in list(fields.items())[:40]:
                if field_name.startswith("_") or callable(field_value) or field_name == "object_reader":
                    continue
                if field_value is None or isinstance(field_value, (str, int, float, bool)):
                    compact[field_name] = field_value
                elif isinstance(field_value, (list, tuple)):
                    compact[field_name] = [compact_value(x, depth + 1) for x in field_value[:32]]
                elif hasattr(field_value, "m_FileID") or hasattr(field_value, "m_PathID"):
                    compact[field_name] = {
                        "file_id": get(field_value, "m_FileID"),
                        "path_id": get(field_value, "m_PathID")
                    }
                else:
                    nested = attrs(field_value)
                    compact[field_name] = compact_value(field_value, depth + 1) if nested else type(field_value).__name__
            return compact

        index_positions = [{"position": i, "value": int(x)} for i, x in enumerate(index_array)
                           if isinstance(x, int) and x >= 0]
        dof_numeric = [float(x) for x in dof_array if isinstance(x, (int, float))]
        dof_nonzero = [{"position": i, "value": float(x)} for i, x in enumerate(dof_array)
                       if isinstance(x, (int, float)) and math.isfinite(float(x)) and abs(float(x)) > 1e-8]
        tdof_nonzero = []
        tdof_components = []
        for i, item in enumerate(tdof_array):
            xyz = {axis: get(item, axis) for axis in ("x", "y", "z")}
            tdof_components.append(xyz)
            if any(isinstance(v, (int, float)) and math.isfinite(float(v)) and abs(float(v)) > 1e-8
                   for v in xyz.values()):
                tdof_nonzero.append({"position": i, **xyz})
        delta_nonzero = []
        for i, item in enumerate(value_array_delta):
            start, stop = get(item, "m_Start"), get(item, "m_Stop")
            if any(isinstance(v, (int, float)) and math.isfinite(float(v)) and abs(float(v)) > 1e-8
                   for v in (start, stop)):
                delta_nonzero.append({"position": i, "start": start, "stop": stop})
        muscle_index_delta_samples = []
        muscle_index_delta_out_of_range = []
        for position, index in enumerate(active_indices):
            if 0 <= index < len(value_array_delta):
                item = value_array_delta[index]
                muscle_index_delta_samples.append({
                    "index_array_position": position,
                    "delta_index": index,
                    "start": get(item, "m_Start"),
                    "stop": get(item, "m_Stop")
                })
            else:
                muscle_index_delta_out_of_range.append(index)
        generic_bindings = as_list(get(binding, "genericBindings"))
        pptr_mapping = as_list(get(binding, "pptrCurveMapping"))

        decoded = decode_stream(stream_words, stream_curve_count, discrete_curve_count)
        stream_indices = set(decoded.get("curve_indices", []))
        muscle_indices = set(active_indices)
        active_index_stream_key_samples = sample_stream_curves(
            stream_words, sorted(stream_indices & muscle_indices), limit=24
        )
        overlap_count = len(stream_indices & muscle_indices)
        index_stream_overlap_dist[str(overlap_count)] += 1
        if active_indices:
            active_muscle_clip_count += 1
        muscle_field_types = {key: type(value).__name__ for key, value in attrs(muscle).items()
                              if not key.startswith("_") and key != "object_reader"}
        delta_pose_field_types = {key: type(value).__name__ for key, value in attrs(delta_pose).items()
                                  if not key.startswith("_") and key != "object_reader"}
        delta_value_type_counts = Counter(type(item).__name__ for item in value_array_delta)
        active_delta_nonzero = []
        for index in active_indices:
            if 0 <= index < len(value_array_delta):
                item = value_array_delta[index]
                start, stop = get(item, "m_Start"), get(item, "m_Stop")
                if any(isinstance(v, (int, float)) and math.isfinite(float(v)) and abs(float(v)) > 1e-8
                       for v in (start, stop)):
                    active_delta_nonzero.append({"index": index, "start": start, "stop": stop})
        if active_indices and len(active_muscle_samples) < 80:
            active_muscle_samples.append({
                "clip": name,
                "path_id": str(get(obj, "path_id", "")),
                "assets_file": str(get(get(obj, "assets_file"), "name", "")),
                "stream_curve_count": stream_curve_count,
                "stream_curve_indices": sorted(stream_indices)[:100],
                "index_array_active_count": len(active_indices),
                "index_array_active_indices": active_indices[:200],
                "index_array_active_positions": index_positions[:200],
                "index_delta_in_range_count": len(muscle_index_delta_samples),
                "index_delta_out_of_range": muscle_index_delta_out_of_range,
                "index_delta_value_samples": muscle_index_delta_samples[:200],
                "active_index_stream_key_samples": active_index_stream_key_samples,
                "active_index_nonzero_delta_count": len(active_delta_nonzero),
                "active_index_nonzero_delta_values": active_delta_nonzero[:200],
                "muscle_field_types": muscle_field_types,
                "delta_pose_field_types": delta_pose_field_types,
                "goal_array_count": len(goal_array),
                "goal_array_element_types": dict(Counter(type(x).__name__ for x in goal_array)),
                "goal_array_sample": [compact_value(x) for x in goal_array[:80]],
                "root_transform": compact_value(get(delta_pose, "m_RootX")),
                "look_at_position": compact_value(get(delta_pose, "m_LookAtPosition")),
                "look_at_weight": compact_value(get(delta_pose, "m_LookAtWeight")),
                "left_hand_pose": compact_value(get(delta_pose, "m_LeftHandPose")),
                "right_hand_pose": compact_value(get(delta_pose, "m_RightHandPose")),
                "active_value_delta_details": active_value_delta_details[:200],
                "value_delta_element_type_counts": dict(delta_value_type_counts),
                "delta_pose_dof_nonzero_count": len(dof_nonzero),
                "delta_pose_dof_nonzero_sample": dof_nonzero[:100],
                "delta_pose_dof_min": min(dof_numeric) if dof_numeric else None,
                "delta_pose_dof_max": max(dof_numeric) if dof_numeric else None,
                "delta_pose_tdof_nonzero_count": len(tdof_nonzero),
                "delta_pose_tdof_nonzero_sample": tdof_nonzero[:100],
                "value_array_delta_nonzero_count": len(delta_nonzero),
                "value_array_delta_nonzero_sample": delta_nonzero[:100],
                "delta_pose_dof_sample": [compact_value(x) for x in dof_array[:24]],
                "delta_pose_tdof_sample": [compact_value(x) for x in tdof_array[:24]],
                "index_array_length": len(index_array),
                "value_array_delta_count": len(value_array_delta),
                "value_array_delta": delta_samples,
                "reference_pose_count": len(value_array_reference_pose),
                "generic_binding_count": len(generic_bindings),
                "generic_binding_rows": active_binding_rows
            })
        binding_rows = [summarize_binding(x) for x in generic_bindings[:SAMPLE_LIMIT]]
        active_binding_rows = []
        if active_indices:
            for binding_index, binding_item in enumerate(generic_bindings):
                binding_row = summarize_binding(binding_item)
                binding_row["binding_index"] = binding_index
                active_binding_rows.append(binding_row)
        row = {
            "path_id": str(get(obj, "path_id", "")),
            "assets_file": str(get(get(obj, "assets_file"), "name", "")),
            "name": name,
            "start_time": get(muscle, "m_StartTime"),
            "stop_time": get(muscle, "m_StopTime"),
            "sample_rate": get(muscle, "m_SampleRate"),
            "streamed": {
                "curve_count": stream_curve_count,
                "discrete_curve_count": discrete_curve_count,
                "decode": decoded
            },
            "dense": {
                "curve_count": dense_curve_count,
                "frame_count": get(dense, "m_FrameCount"),
                "sample_rate": get(dense, "m_SampleRate"),
                "sample_count": len(dense_samples)
            },
            "constant_value_count": len(constant_values),
            "muscle_data": {
                "index_array_length": len(index_array),
                "index_array_active_count": len(active_indices),
                "index_array_unique_active_count": len(set(active_indices)),
                "index_array_active_indices_sample": active_indices[:SAMPLE_LIMIT],
                "index_array_active_positions": index_positions[:80],
                "index_delta_in_range_count": len(muscle_index_delta_samples),
                "index_delta_out_of_range": muscle_index_delta_out_of_range,
                "index_delta_value_samples": muscle_index_delta_samples[:200],
                "active_index_stream_key_samples": active_index_stream_key_samples,
                "index_array_min": min(index_array) if index_array else None,
                "index_array_max": max(index_array) if index_array else None,
                "value_array_delta_count": len(value_array_delta),
                "value_array_delta_sample": delta_samples,
                "value_array_reference_pose_count": len(value_array_reference_pose),
                "delta_pose_dof_count": len(dof_array),
                "delta_pose_tdof_count": len(tdof_array),
                "delta_pose_dof_sample": [compact_value(x) for x in dof_array[:12]],
                "delta_pose_dof_nonzero_count": len(dof_nonzero),
                "delta_pose_dof_nonzero_sample": dof_nonzero[:40],
                "delta_pose_dof_min": min(dof_numeric) if dof_numeric else None,
                "delta_pose_dof_max": max(dof_numeric) if dof_numeric else None,
                "delta_pose_tdof_nonzero_count": len(tdof_nonzero),
                "delta_pose_tdof_nonzero_sample": tdof_nonzero[:40],
                "value_array_delta_nonzero_count": len(delta_nonzero),
                "value_array_delta_nonzero_sample": delta_nonzero[:40],
                "delta_pose_tdof_sample": [compact_value(x) for x in tdof_array[:12]],
                "constant_clip_values_sample": constant_values[:SAMPLE_LIMIT]
            },
            "binding": {
                "generic_binding_count": len(generic_bindings),
                "pptr_curve_mapping_count": len(pptr_mapping),
                "sample": binding_rows,
                "active_muscle_index_binding_rows": active_binding_rows
            }
        }
        rows.append(row)
        counts["clips"] += 1
        curve_count_dist[str(stream_curve_count)] += 1
        binding_count_dist[str(len(generic_bindings))] += 1
        dense_curve_dist[str(dense_curve_count)] += 1
        constant_value_count_dist[str(len(constant_values))] += 1
        index_array_length_dist[str(len(index_array))] += 1
        index_array_active_count_dist[str(len(active_indices))] += 1
        value_delta_length_dist[str(len(value_array_delta))] += 1
        if decoded.get("malformed"):
            counts["malformed_streams"] += 1
            error_counts[decoded.get("malformed_reason", "unknown")] += 1
        if decoded.get("key_count", 0):
            counts["clips_with_streamed_keys"] += 1
        if decoded.get("finite_frame_count", 0):
            counts["clips_with_finite_stream_frames"] += 1
        counts["streamed_keys_total"] += decoded.get("key_count", 0)
        counts["streamed_frames_total"] += decoded.get("finite_frame_count", 0)
        counts["streamed_curve_indices_total"] += decoded.get("unique_curve_index_count", 0)
        counts["out_of_range_curve_indices"] += decoded.get("out_of_range_index_count", 0)
        counts["non_finite_coefficients"] += decoded.get("non_finite_coefficient_count", 0)
    except Exception as exc:
        error_counts[type(exc).__name__ + ": " + str(exc)[:160]] += 1

report = {
    "unitypy_version": getattr(UnityPy, "__version__", "unknown"),
    "environment_object_count": len(env.objects),
    "summary": dict(counts),
    "stream_curve_count_distribution": dict(curve_count_dist),
    "generic_binding_count_distribution": dict(binding_count_dist),
    "dense_curve_count_distribution": dict(dense_curve_dist),
    "constant_value_count_distribution": dict(constant_value_count_dist),
    "muscle_index_array_length_distribution": dict(index_array_length_dist),
    "muscle_index_array_active_count_distribution": dict(index_array_active_count_dist),
    "muscle_value_array_delta_length_distribution": dict(value_delta_length_dist),
    "muscle_stream_index_overlap_distribution": dict(index_stream_overlap_dist),
    "note": "Nested Unity structs are recursively expanded to expose numeric transform, quaternion, vector, and pose values; recursion and collection sizes are capped.",
    "clips_with_active_muscle_index_arrays": active_muscle_clip_count,
    "active_muscle_index_samples": active_muscle_samples,
    "decode_errors": dict(error_counts),
    "clips": rows,
    "format_notes": [
        "StreamedClip.data is interpreted as little-endian uint32 words and decoded as repeated frame headers (float time, int32 key count) followed by key records (int32 curve index and four float coefficients).",
        "Non-finite frame times are retained as sentinel-frame counts and are not treated as playable timeline samples.",
        "Curve-index range checks are provisional because Unity's serialized curve-index space and GenericBinding records are not necessarily one-to-one.",
        "DenseClip and ConstantClip are reported separately; this report does not yet evaluate curves into final GameObject transforms.",
        "ClipMuscleConstant index/value arrays are compared with decoded StreamedClip curve indices as a diagnostic only; overlap does not prove identical index semantics.",
        "Active muscle-index clips are sampled with their StreamedClip indices, delta values, reference-pose count, and binding count for follow-up mapping."
    ]
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "summary": dict(counts),
    "stream_curve_count_distribution": dict(curve_count_dist.most_common(20)),
    "decode_errors": dict(error_counts),
    "report": str(OUT)
}, ensure_ascii=False, indent=2))
