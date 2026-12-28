#!/usr/bin/env python3
"""Export bounded serialized fields and PPtr links for the recovered Unity scenes."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import os

INPUT = Path("work/unity-input/data.unity3d")
OUT = Path("unity-scene-serialized-object-report.json")
SCENE_FILES = ("level0", "level1")
MAX_DEPTH = 5
MAX_ITEMS = 120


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


def external_reference_rows(externals):
    """Preserve the SerializedFile external table with its 1-based PPtr file_id."""
    rows = []
    for index, external in enumerate(externals or [], start=1):
        data = attrs(external)
        row = {"file_id": index}
        for field in ("name", "path", "guid", "type"):
            value = data.get(field, get(external, field))
            if value is not None:
                row[field] = primitive(value)
        rows.append(row)
    return rows


def external_reference_for_file_id(file_id, external_references):
    """Resolve a non-zero PPtr file_id strictly by its SerializedFile table index."""
    if not file_id:
        return None
    if file_id < 1 or file_id > len(external_references):
        return None
    row = external_references[file_id - 1]
    if row.get("file_id") != file_id:
        return None
    return row


def object_type(obj):
    value = get(obj, "type")
    return str(get(value, "name", value or "unknown")).rsplit(".", 1)[-1]


def raw_payload_fields(obj):
    """Return the exact serialized payload bytes for a selected MonoBehaviour."""
    raw = obj.get_raw_data()
    return {"raw_size_bytes": len(raw), "raw_hex": raw.hex()}


def pointer(value):
    if value is None or isinstance(value, (str, bytes, int, float, bool)):
        return None
    data = attrs(value)
    path_id = data.get("m_PathID", data.get("path_id"))
    file_id = data.get("m_FileID", data.get("file_id", 0))
    if path_id is None:
        path_id = get(value, "m_PathID", get(value, "path_id"))
    if path_id is None:
        return None
    if file_id == 0:
        file_id = get(value, "m_FileID", get(value, "file_id", 0))
    try:
        return {"file_id": int(file_id or 0), "path_id": int(path_id)}
    except (TypeError, ValueError):
        return None


def primitive(value, depth=0):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, bytes):
        return {"kind": "bytes", "size": len(value), "prefix_hex": value[:64].hex()}
    p = pointer(value)
    if p is not None:
        return {"kind": "PPtr", **p}
    if depth >= MAX_DEPTH:
        return {"kind": "truncated", "type": type(value).__name__}
    if isinstance(value, dict):
        items = list(value.items())
        result = {str(k): primitive(v, depth + 1) for k, v in items[:MAX_ITEMS]}
        if len(items) > MAX_ITEMS:
            result["__truncated_items__"] = len(items) - MAX_ITEMS
        return result
    if isinstance(value, (list, tuple)):
        values = list(value)
        result = [primitive(v, depth + 1) for v in values[:MAX_ITEMS]]
        if len(values) > MAX_ITEMS:
            result.append({"__truncated_items__": len(values) - MAX_ITEMS})
        return result
    data = {str(k): v for k, v in attrs(value).items()
            if not str(k).startswith("_") and k not in ("object_reader", "assets_file", "reader")}
    if data:
        return primitive(data, depth + 1)
    return {"kind": "unsupported", "type": type(value).__name__}


def main():
    if not INPUT.is_file():
        raise SystemExit(f"Missing Unity input: {INPUT}")
    import UnityPy

    env = UnityPy.load(str(INPUT))
    all_objects = list(env.objects)
    object_index = {}
    file_objects = {}
    for obj in all_objects:
        filename = str(get(get(obj, "assets_file"), "name", "<unknown>"))
        path_id = int(get(obj, "path_id", 0))
        object_index[(filename, path_id)] = obj
        file_objects[filename] = get(obj, "assets_file")

    def resolve_pointer(owner_file, ptr):
        if not ptr or ptr["path_id"] == 0:
            return None
        target_file = owner_file
        if ptr["file_id"]:
            source = file_objects.get(owner_file)
            externals = get(source, "externals", []) or []
            idx = ptr["file_id"] - 1
            if idx < 0 or idx >= len(externals):
                return None
            external = externals[idx]
            external_row = external_reference_for_file_id(ptr["file_id"], external_reference_rows(externals))
            if external_row is None:
                return {"file_id": ptr["file_id"], "path_id": ptr["path_id"],
                        "status": "invalid_external_file_id"}
            external_name = str(external_row.get("name") or external_row.get("path") or "").replace("\\", "/")
            target_file = external_name
        target = object_index.get((target_file, ptr["path_id"]))
        if target is None:
            return {"serialized_file": target_file, "path_id": ptr["path_id"], "status": "unresolved",
                    "resolution_basis": "exact SerializedFile external-reference name only"}
        row = {"serialized_file": target_file, "path_id": ptr["path_id"],
               "type": object_type(target), "status": "resolved"}
        try:
            target_data = target.read()
            target_name = get(target_data, "m_Name")
            if target_name is not None:
                row["name"] = str(target_name)
        except Exception:
            pass
        return row

    scenes = {}
    global_counts = Counter()
    global_status = Counter()
    reference_count = 0
    for scene_file in SCENE_FILES:
        rows = []
        type_counts = Counter()
        source_file = file_objects.get(scene_file)
        external_references = external_reference_rows(get(source_file, "externals", []) or [])
        for obj in all_objects:
            filename = str(get(get(obj, "assets_file"), "name", "<unknown>"))
            if filename != scene_file:
                continue
            kind = object_type(obj)
            path_id = int(get(obj, "path_id", 0))
            row = {"serialized_file": filename, "path_id": path_id, "type": kind}
            data = None
            try:
                data = obj.read()
                row["read_status"] = "read"
            except Exception as first_error:
                if kind == "MonoBehaviour":
                    try:
                        data = obj.read(check_read=False)
                        row["read_status"] = "read_check_disabled"
                        row["initial_read_error"] = type(first_error).__name__ + ": " + str(first_error)[:180]
                    except Exception as second_error:
                        row["read_status"] = "unreadable"
                        row["error"] = type(second_error).__name__ + ": " + str(second_error)[:240]
                else:
                    row["read_status"] = "unreadable"
                    row["error"] = type(first_error).__name__ + ": " + str(first_error)[:240]
            if data is not None:
                fields = attrs(data)
                clean = {str(k): v for k, v in fields.items()
                         if not str(k).startswith("_") and k not in ("object_reader", "assets_file", "reader")}
                row["fields"] = primitive(clean)
                refs = []
                def collect(value, field_path="$", depth=0):
                    if depth > MAX_DEPTH or len(refs) >= 500:
                        return
                    p = pointer(value)
                    if p is not None:
                        refs.append({"field": field_path, **p,
                                     "target": resolve_pointer(filename, p)})
                        return
                    if isinstance(value, dict):
                        for key, child in list(value.items())[:MAX_ITEMS]:
                            collect(child, field_path + "." + str(key), depth + 1)
                    elif isinstance(value, (list, tuple)):
                        for index, child in enumerate(list(value)[:MAX_ITEMS]):
                            collect(child, field_path + f"[{index}]", depth + 1)
                    else:
                        for key, child in attrs(value).items():
                            if not str(key).startswith("_") and key not in ("object_reader", "assets_file", "reader"):
                                collect(child, field_path + "." + str(key), depth + 1)
                collect(clean)
                row["references"] = refs
                reference_count += len(refs)
            else:
                try:
                    raw = obj.get_raw_data()
                    row["raw_size_bytes"] = len(raw)
                    row["raw_prefix_hex"] = raw[:128].hex()
                except Exception as raw_error:
                    row["raw_data_error"] = type(raw_error).__name__ + ": " + str(raw_error)[:180]
            if (os.environ.get("PVZ_EXPORT_RAW_MONOBEHAVIOURS") == "1"
                    and kind == "MonoBehaviour" and scene_file == "level1"
                    and path_id in (23, 24)):
                try:
                    row.update(raw_payload_fields(obj))
                except Exception as raw_error:
                    row["raw_data_error"] = type(raw_error).__name__ + ": " + str(raw_error)[:180]
            rows.append(row)
            type_counts[kind] += 1
            global_counts[kind] += 1
            global_status[row["read_status"]] += 1
        file_id_usage = Counter(
            ref["file_id"]
            for row in rows
            for ref in row.get("references", [])
            if ref["file_id"] != 0
        )
        scenes[scene_file] = {
            "object_count": len(rows),
            "external_references": external_references,
            "external_reference_count": len(external_references),
            "file_id_usage": [
                {
                    "file_id": file_id,
                    "reference_count": count,
                    "external_reference": external_reference_for_file_id(file_id, external_references),
                    "status": "mapped" if external_reference_for_file_id(file_id, external_references) else "out_of_range",
                }
                for file_id, count in sorted(file_id_usage.items())
            ],
            "type_counts": dict(type_counts.most_common()),
            "read_status_counts": dict(Counter(r["read_status"] for r in rows)),
            "objects": rows,
        }

    report = {
        "title": "Unity scene serialized object fields and PPtr references",
        "unitypy_version": getattr(UnityPy, "__version__", "unknown"),
        "source": str(INPUT),
        "scene_files": list(SCENE_FILES),
        "scene_object_count": sum(x["object_count"] for x in scenes.values()),
        "object_type_counts": dict(global_counts.most_common()),
        "read_status_counts": dict(global_status),
        "pptr_reference_count": reference_count,
        "scenes": scenes,
        "limitations": [
            "Only objects stored in level0 and level1 SerializedFiles are exported.",
            "Field values are bounded to depth 5 and 120 collection entries; byte arrays are represented by size and a 64-byte prefix.",
            "PPtr targets are resolved to identity metadata only; target object graphs are not recursively expanded.",
            "Successful field extraction is not itself a valid Unity YAML scene serialization.",
            "External references are mapped only by the SerializedFile's 1-based externals table index; matching filenames and path IDs alone are not proof of a valid PPtr target."
        ],
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "report": str(OUT),
        "scene_object_count": report["scene_object_count"],
        "object_type_counts": report["object_type_counts"],
        "read_status_counts": report["read_status_counts"],
        "pptr_reference_count": reference_count,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
