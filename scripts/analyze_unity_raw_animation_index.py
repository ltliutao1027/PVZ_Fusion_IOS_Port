#!/usr/bin/env python3
"""Index Unity AnimationClip, Animator, and controller objects and their PPtrs."""
from collections import Counter
from pathlib import Path
import json

INPUT = Path("work/unity-input/data.unity3d")
OUT = Path("unity-raw-animation-index-report.json")
TARGET_TYPES = {"AnimationClip", "Animator", "AnimatorController", "AnimatorOverrideController"}
MAX_DEPTH = 8

def safe(value):
    try:
        return str(value)
    except Exception:
        return "<unprintable>"

def attrs(value):
    try:
        return vars(value)
    except Exception:
        return {}

def file_name(obj):
    af = getattr(obj, "assets_file", None)
    return safe(getattr(af, "name", "<unknown>"))

def ptr_record(value):
    cls = type(value).__name__
    d = attrs(value)
    path_id = d.get("m_PathID", d.get("path_id", getattr(value, "m_PathID", None)))
    file_id = d.get("m_FileID", d.get("file_id", getattr(value, "m_FileID", None)))
    if path_id is not None and ("PPtr" in cls or file_id is not None):
        return {"class": cls, "file_id": safe(file_id) if file_id is not None else None,
                "path_id": safe(path_id)}
    return None

def walk(value, path="$", depth=0, seen=None, out=None):
    if seen is None:
        seen = set()
    if out is None:
        out = []
    if depth > MAX_DEPTH or len(out) >= 500:
        return out
    ident = id(value)
    if ident in seen:
        return out
    if isinstance(value, (dict, list, tuple)) or hasattr(value, "__dict__"):
        seen.add(ident)
    ptr = ptr_record(value)
    if ptr:
        ptr["field_path"] = path
        out.append(ptr)
        return out
    if isinstance(value, dict):
        for k, v in list(value.items())[:500]:
            walk(v, f"{path}.{k}", depth + 1, seen, out)
    elif isinstance(value, (list, tuple)):
        for i, v in enumerate(value[:500]):
            walk(v, f"{path}[{i}]", depth + 1, seen, out)
    else:
        for k, v in list(attrs(value).items())[:500]:
            if k.startswith("_") or isinstance(v, (str, int, float, bool, type(None), bytes, bytearray)):
                continue
            walk(v, f"{path}.{k}", depth + 1, seen, out)
    return out

def compact(value):
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, (bytes, bytearray)):
        return {"kind": type(value).__name__, "length": len(value)}
    if isinstance(value, (list, tuple, dict)):
        return {"kind": type(value).__name__, "length": len(value)}
    d = attrs(value)
    result = {"kind": type(value).__name__}
    for k, v in list(d.items())[:60]:
        if k == "object_reader" or k.startswith("_"):
            continue
        if isinstance(v, (str, int, float, bool)) or v is None:
            result[k] = v
        elif isinstance(v, (bytes, bytearray, list, tuple, dict)):
            result[k] = {"kind": type(v).__name__, "length": len(v)}
        else:
            p = ptr_record(v)
            result[k] = p if p else {"kind": type(v).__name__}
    return result

if not INPUT.is_file():
    raise SystemExit(f"Missing original Unity bundle: {INPUT}")

try:
    import UnityPy
except Exception as exc:
    raise SystemExit(f"UnityPy import failed: {exc}")

env = UnityPy.load(str(INPUT))
objects = list(env.objects)
type_counts = Counter()
file_counts = Counter()
targets = []
read_errors = Counter()

for obj in objects:
    typ = safe(getattr(getattr(obj, "type", None), "name", getattr(obj, "type", "unknown")))
    fn = file_name(obj)
    type_counts[typ] += 1
    file_counts[fn] += 1
    if typ not in TARGET_TYPES:
        continue
    row = {"type": typ, "path_id": safe(getattr(obj, "path_id", None)),
           "assets_file": fn, "byte_size": getattr(obj, "byte_size", None)}
    try:
        data = obj.read()
        row["data_class"] = type(data).__name__
        row["top_level_fields"] = {}
        for k, v in list(attrs(data).items())[:160]:
            if k.startswith("_") or k == "object_reader":
                continue
            row["top_level_fields"][k] = compact(v)
        if typ == "AnimationClip":
            events = getattr(data, "m_Events", []) or []
            row["animation_event_details"] = []
            for index, event in enumerate(events):
                event_row = {"index": index}
                for field, value in list(attrs(event).items())[:40]:
                    if field.startswith("_") or field == "object_reader":
                        continue
                    event_row[field] = compact(value)
                row["animation_event_details"].append(event_row)
            binding_constant = getattr(data, "m_ClipBindingConstant", None)
            if binding_constant is not None:
                binding_row = {}
                for field, value in list(attrs(binding_constant).items())[:80]:
                    if field.startswith("_") or field == "object_reader":
                        continue
                    if isinstance(value, (list, tuple)):
                        binding_row[field] = {
                            "kind": type(value).__name__,
                            "length": len(value),
                            "sample": [compact(item) for item in value[:5]]
                        }
                    else:
                        binding_row[field] = compact(value)
                row["clip_binding_constant_details"] = binding_row
            muscle_clip = getattr(data, "m_MuscleClip", None)
            if muscle_clip is not None:
                muscle_row = {}
                for field, value in list(attrs(muscle_clip).items())[:80]:
                    if field.startswith("_") or field == "object_reader":
                        continue
                    muscle_row[field] = compact(value)
                row["muscle_clip_structure"] = muscle_row
        row["pointer_refs"] = walk(data)
    except Exception as exc:
        read_errors[typ] += 1
        row["read_error"] = safe(exc)[:300]
    targets.append(row)

targets.sort(key=lambda x: (x["type"], x["assets_file"],
                            int(x["path_id"]) if str(x["path_id"]).lstrip("-").isdigit() else 0))
report = {
    "input": str(INPUT),
    "unitypy_version": getattr(UnityPy, "__version__", "unknown"),
    "environment_object_count": len(objects),
    "serialized_file_count": len(file_counts),
    "serialized_files": [{"name": k, "object_count": v} for k, v in file_counts.most_common()],
    "object_type_counts": [{"type": k, "count": v} for k, v in type_counts.most_common()],
    "animation_object_counts": dict(Counter(x["type"] for x in targets)),
    "animation_object_total": len(targets),
    "animation_objects": targets,
    "read_errors": dict(read_errors),
    "limitations": [
        "PPtr file_id values are recorded as serialized; resolution requires mapping file_id to the owning serialized-file table.",
        "The report inventories serialized animation objects and references; it does not execute animation or prove runtime state-machine behavior.",
        "Some curve or binding payloads may be represented by UnityPy-specific structures not fully expanded by this compact report."
    ]
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "unitypy_version": report["unitypy_version"],
    "environment_object_count": len(objects),
    "animation_object_counts": report["animation_object_counts"],
    "animation_object_total": len(targets),
    "read_errors": dict(read_errors),
    "report": str(OUT)
}, ensure_ascii=False, indent=2))
