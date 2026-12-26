#!/usr/bin/env python3
"""Inspect nested Unity animation payloads and state-machine structures."""
from collections import Counter
from pathlib import Path
import json

INPUT = Path("work/unity-input/data.unity3d")
OUT = Path("unity-animation-nested-report.json")
TARGET_TYPES = {"AnimationClip", "Animator", "AnimatorController", "AnimatorOverrideController"}
FOCUS = {
    "AnimationClip": ["m_MuscleClip", "m_ClipBindingConstant", "m_Events"],
    "Animator": ["m_Controller", "m_Avatar"],
    "AnimatorController": ["m_Controller", "m_AnimationClips", "m_TOS",
                           "m_StateMachineBehaviourVectorDescription", "m_StateMachineBehaviours"],
    "AnimatorOverrideController": ["m_Controller", "m_Clips"],
}
MAX_DEPTH = 6
MAX_ITEMS = 8

def attrs(v):
    result = {}
    try:
        result.update(vars(v))
    except Exception:
        pass
    # UnityPy generated structures often use __slots__ or properties, not __dict__.
    try:
        for name in dir(v):
            if name.startswith("_") or name in result or name == "object_reader":
                continue
            try:
                value = getattr(v, name)
            except Exception:
                continue
            if callable(value):
                continue
            result[name] = value
    except Exception:
        pass
    return result

def safe(v):
    try:
        return str(v)
    except Exception:
        return "<unprintable>"

def ptr(v):
    d = attrs(v)
    cls = type(v).__name__
    pid = d.get("m_PathID", d.get("path_id", getattr(v, "m_PathID", None)))
    fid = d.get("m_FileID", d.get("file_id", getattr(v, "m_FileID", None)))
    if pid is not None and ("PPtr" in cls or fid is not None):
        return {"kind": cls, "file_id": safe(fid) if fid is not None else None,
                "path_id": safe(pid)}
    return None

class Stats:
    def __init__(self):
        self.classes = Counter()
        self.fields = Counter()
        self.list_lengths = Counter()
        self.ptrs = Counter()
        self.errors = Counter()

stats = Stats()

def summarize(v, depth=0, seen=None):
    if seen is None:
        seen = set()
    if depth > MAX_DEPTH:
        return {"kind": type(v).__name__, "truncated": "max_depth"}
    if v is None or isinstance(v, (str, int, float, bool)):
        return v
    if isinstance(v, (bytes, bytearray)):
        return {"kind": type(v).__name__, "length": len(v)}
    p = ptr(v)
    if p:
        stats.ptrs[(p["file_id"], p["path_id"])] += 1
        return p
    ident = id(v)
    if ident in seen:
        return {"kind": type(v).__name__, "cycle": True}
    seen.add(ident)
    stats.classes[type(v).__name__] += 1
    if isinstance(v, dict):
        items = list(v.items())
        stats.list_lengths[f"dict:{len(items)}"] += 1
        return {"kind": "dict", "length": len(items),
                "items": {safe(k): summarize(x, depth+1, seen) for k,x in items[:MAX_ITEMS]}}
    if isinstance(v, (list, tuple)):
        stats.list_lengths[f"{type(v).__name__}:{len(v)}"] += 1
        return {"kind": type(v).__name__, "length": len(v),
                "items": [summarize(x, depth+1, seen) for x in v[:MAX_ITEMS]]}
    d = attrs(v)
    result = {"kind": type(v).__name__, "fields": {}}
    for k, x in list(d.items())[:100]:
        if k.startswith("_") or k == "object_reader":
            continue
        stats.fields[(type(v).__name__, k)] += 1
        result["fields"][k] = summarize(x, depth+1, seen)
    return result

if not INPUT.is_file():
    raise SystemExit(f"Missing original Unity bundle: {INPUT}")
try:
    import UnityPy
except Exception as exc:
    raise SystemExit(f"UnityPy import failed: {exc}")

env = UnityPy.load(str(INPUT))
rows = []
type_counts = Counter()
for obj in env.objects:
    typ = safe(getattr(getattr(obj, "type", None), "name", getattr(obj, "type", "unknown")))
    if typ not in TARGET_TYPES:
        continue
    type_counts[typ] += 1
    row = {"type": typ, "path_id": safe(getattr(obj, "path_id", None)),
           "assets_file": safe(getattr(getattr(obj, "assets_file", None), "name", "<unknown>"))}
    try:
        data = obj.read()
        d = attrs(data)
        row["name"] = safe(d.get("m_Name", ""))
        row["nested"] = {}
        for field in FOCUS.get(typ, []):
            if field in d:
                row["nested"][field] = summarize(d[field])
    except Exception as exc:
        stats.errors[typ] += 1
        row["read_error"] = safe(exc)[:300]
    rows.append(row)

report = {
    "unitypy_version": getattr(UnityPy, "__version__", "unknown"),
    "environment_object_count": len(env.objects),
    "target_counts": dict(type_counts),
    "target_total": len(rows),
    "nested_objects": rows,
    "nested_class_counts": dict(stats.classes),
    "nested_field_counts": [
        {"class": k[0], "field": k[1], "count": v}
        for k,v in stats.fields.most_common()
    ],
    "list_length_signatures": dict(stats.list_lengths),
    "pointer_reference_counts": [
        {"file_id": k[0], "path_id": k[1], "count": v}
        for k,v in stats.ptrs.most_common(500)
    ],
    "read_errors": dict(stats.errors),
    "limitations": [
        "Nested structures are summarized with bounded depth and list samples; not every element is expanded.",
        "UnityPy slot/property-backed fields are enumerated through public attributes; inaccessible properties are skipped.",
        "Serialized PPtr file_id values still require mapping through each serialized file's external reference table.",
        "A serialized state-machine structure does not prove which states are reached at runtime."
    ]
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"target_counts": dict(type_counts), "target_total": len(rows),
                  "nested_class_count": len(stats.classes),
                  "nested_field_count": sum(stats.fields.values()),
                  "pointer_reference_count": sum(stats.ptrs.values()),
                  "read_errors": dict(stats.errors), "report": str(OUT)},
                 ensure_ascii=False, indent=2))
