#!/usr/bin/env python3
"""Correlate Unity animation bindings with GameObject/Transform hierarchies."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import zlib

INPUT = Path("work/unity-input/data.unity3d")
OUT = Path("unity-animation-hierarchy-report.json")
MAX_SAMPLES = 40
MAX_BINDINGS_PER_CLIP = 10000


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


def safe(value):
    try:
        return str(value)
    except Exception:
        return "<unprintable>"


def seq(value):
    if value is None:
        return []
    try:
        return list(value)
    except Exception:
        return []


def file_name(obj):
    return safe(get(get(obj, "assets_file"), "name", "<unknown>"))


def ptr(value):
    if value is None:
        return None
    d = attrs(value)
    cls = type(value).__name__
    pid = d.get("m_PathID", d.get("path_id", get(value, "m_PathID")))
    fid = d.get("m_FileID", d.get("file_id", get(value, "m_FileID")))
    if pid is None:
        return None
    if "PPtr" not in cls and fid is None:
        return None
    try:
        return {"file_id": int(fid or 0), "path_id": int(pid)}
    except Exception:
        return None


def resolve(p, owner_file, object_map):
    if not p:
        return None
    # file_id=0 means the serialized file that owns the PPtr.
    if p["file_id"] == 0:
        return object_map.get((owner_file, p["path_id"]))
    return None


def name_of(data):
    return safe(get(data, "m_Name", "") or "")


if not INPUT.is_file():
    raise SystemExit(f"Missing original Unity bundle: {INPUT}")
try:
    import UnityPy
except Exception as exc:
    raise SystemExit(f"UnityPy import failed: {exc}")

env = UnityPy.load(str(INPUT))
objects = list(env.objects)
object_map = {}
type_counts = Counter()
read_cache = {}
read_errors = Counter()

for obj in objects:
    typ = safe(get(get(obj, "type"), "name", get(obj, "type", "unknown")))
    type_counts[typ] += 1
    object_map[(file_name(obj), int(get(obj, "path_id", 0)))] = obj

def read(obj):
    key = (file_name(obj), int(get(obj, "path_id", 0)))
    if key not in read_cache:
        try:
            read_cache[key] = obj.read()
        except Exception as exc:
            read_cache[key] = None
            read_errors[type(exc).__name__] += 1
    return read_cache[key]


# First pass: identify GameObjects, Transforms and Animators.
game_objects = {}
transforms = {}
animators = []
for obj in objects:
    typ = safe(get(get(obj, "type"), "name", get(obj, "type", "unknown")))
    if typ not in ("GameObject", "Transform", "RectTransform", "Animator"):
        continue
    data = read(obj)
    if data is None:
        continue
    key = (file_name(obj), int(get(obj, "path_id", 0)))
    if typ == "GameObject":
        game_objects[key] = {
            "key": key, "name": name_of(data),
            "layer": get(data, "m_Layer"),
            "tag": get(data, "m_Tag"),
            "active": get(data, "m_IsActive"),
            "component_ptrs": [ptr(get(x, "component")) for x in seq(get(data, "m_Component"))]
        }
    elif typ in ("Transform", "RectTransform"):
        transforms[key] = {
            "key": key, "type": typ,
            "game_object_ptr": ptr(get(data, "m_GameObject")),
            "father_ptr": ptr(get(data, "m_Father")),
            "children_ptrs": [ptr(x) for x in seq(get(data, "m_Children"))]
        }
    elif typ == "Animator":
        animators.append({
            "key": key, "name": name_of(data),
            "game_object_ptr": ptr(get(data, "m_GameObject")),
            "controller_ptr": ptr(get(data, "m_Controller")),
            "avatar_ptr": ptr(get(data, "m_Avatar"))
        })


# Resolve component ownership and transform relationships.
component_owner = {}
for gkey, grow in game_objects.items():
    for p in grow["component_ptrs"]:
        target = resolve(p, gkey[0], object_map)
        if target is not None:
            component_owner[(file_name(target), int(get(target, "path_id", 0)))] = gkey

transform_by_game_object = {}
for tkey, trow in transforms.items():
    target = resolve(trow["game_object_ptr"], tkey[0], object_map)
    if target is not None:
        gkey = (file_name(target), int(get(target, "path_id", 0)))
        transform_by_game_object[gkey] = tkey
        component_owner[tkey] = gkey


def transform_parent(tkey):
    row = transforms.get(tkey)
    if not row:
        return None
    target = resolve(row["father_ptr"], tkey[0], object_map)
    if target is None:
        return None
    return (file_name(target), int(get(target, "path_id", 0)))


def hierarchy_path(tkey):
    parts = []
    seen = set()
    current = tkey
    while current and current not in seen and len(parts) < 128:
        seen.add(current)
        grow = game_objects.get(component_owner.get(current))
        if grow:
            parts.append(grow["name"])
        current = transform_parent(current)
    if current in seen:
        return "/".join(reversed(parts)), True
    return "/".join(reversed(parts)), False


paths = {}
path_hash_index = defaultdict(list)
for tkey in transforms:
    path, cycle = hierarchy_path(tkey)
    gkey = component_owner.get(tkey)
    paths[tkey] = {"path": path, "cycle": cycle, "game_object": gkey}
    if path:
        # CRC32 is a diagnostic candidate only; Unity's internal hash must be verified.
        crc = zlib.crc32(path.encode("utf-8")) & 0xFFFFFFFF
        path_hash_index[crc].append({"transform": tkey, "path": path, "game_object": gkey})


animator_rows = []
for row in animators:
    target = resolve(row["game_object_ptr"], row["key"][0], object_map)
    gkey = (file_name(target), int(get(target, "path_id", 0))) if target else None
    tkey = transform_by_game_object.get(gkey) if gkey else None
    row["resolved_game_object"] = {
        "path_id": gkey[1], "assets_file": gkey[0],
        "name": game_objects[gkey]["name"]
    } if gkey in game_objects else None
    row["hierarchy_path"] = paths.get(tkey, {}).get("path") if tkey else None
    row["controller"] = row.pop("controller_ptr")
    row["avatar"] = row.pop("avatar_ptr")
    animator_rows.append(row)


# Second pass: correlate each clip's GenericBinding.path hash with known hierarchy paths.
clip_rows = []
binding_counts = Counter()
attribute_counts = Counter()
type_id_counts = Counter()
class_id_counts = Counter()
path_hash_counts = Counter()
crc_candidate_matches = 0
unmatched_hashes = 0
binding_total = 0

for obj in objects:
    typ = safe(get(get(obj, "type"), "name", get(obj, "type", "unknown")))
    if typ != "AnimationClip":
        continue
    data = read(obj)
    if data is None:
        continue
    binding_root = get(data, "m_ClipBindingConstant")
    bindings = seq(get(binding_root, "genericBindings"))
    clip = {
        "path_id": int(get(obj, "path_id", 0)),
        "assets_file": file_name(obj),
        "name": name_of(data),
        "binding_count": len(bindings),
        "bindings": []
    }
    for index, binding in enumerate(bindings[:MAX_BINDINGS_PER_CLIP]):
        bd = attrs(binding)
        path_hash = bd.get("path")
        attribute = bd.get("attribute")
        type_id = bd.get("typeID")
        class_id = bd.get("classID")
        row = {
            "binding_index": index,
            "path_hash": path_hash,
            "attribute": attribute,
            "type_id": type_id,
            "class_id": class_id,
            "custom_type": bd.get("customType"),
            "is_pptr_curve": bd.get("isPPtrCurve"),
            "is_int_curve": bd.get("isIntCurve")
        }
        if isinstance(path_hash, int):
            unsigned_hash = path_hash & 0xFFFFFFFF
            path_hash_counts[str(unsigned_hash)] += 1
            candidates = path_hash_index.get(unsigned_hash, [])
            if candidates:
                row["crc32_path_candidates"] = [
                    {"path": x["path"], "transform_path_id": x["transform"][1],
                     "assets_file": x["transform"][0]}
                    for x in candidates[:8]
                ]
                crc_candidate_matches += 1
            else:
                unmatched_hashes += 1
        if attribute is not None:
            attribute_counts[str(attribute)] += 1
        if type_id is not None:
            type_id_counts[str(type_id)] += 1
        if class_id is not None:
            class_id_counts[str(class_id)] += 1
        clip["bindings"].append(row)
        binding_total += 1
    clip_rows.append(clip)
    binding_counts[str(len(bindings))] += 1

# Build compact GameObject and hierarchy summaries.
root_count = 0
parent_link_count = 0
resolved_children_count = 0
for tkey, trow in transforms.items():
    parent = transform_parent(tkey)
    if parent:
        parent_link_count += 1
    else:
        root_count += 1
    for child_ptr in trow["children_ptrs"]:
        child = resolve(child_ptr, tkey[0], object_map)
        if child is not None:
            resolved_children_count += 1

report = {
    "unitypy_version": getattr(UnityPy, "__version__", "unknown"),
    "environment_object_count": len(objects),
    "object_type_counts": {
        key: type_counts[key] for key in ("GameObject", "Transform", "RectTransform",
                                           "Animator", "AnimationClip")
    },
    "game_object_count": len(game_objects),
    "transform_count": len(transforms),
    "animator_count": len(animator_rows),
    "hierarchy": {
        "resolved_gameobject_component_links": len(component_owner),
        "transforms_with_gameobject": len(transform_by_game_object),
        "parent_links": parent_link_count,
        "root_transforms": root_count,
        "resolved_child_ptrs": resolved_children_count,
        "path_count": len(path_hash_index),
        "sample_paths": [
            {"path_id": k[1], "assets_file": k[0], **v}
            for k, v in list(paths.items())[:MAX_SAMPLES]
        ]
    },
    "animators": animator_rows[:2000],
    "animation_clip_count": len(clip_rows),
    "generic_binding_total": binding_total,
    "generic_binding_distributions": {
        "per_clip": dict(binding_counts),
        "attribute": dict(attribute_counts.most_common(200)),
        "type_id": dict(type_id_counts.most_common(200)),
        "class_id": dict(class_id_counts.most_common(200))
    },
    "binding_path_hashes": {
        "unique_hash_count": len(path_hash_counts),
        "crc32_candidate_binding_count": crc_candidate_matches,
        "unmatched_binding_count": unmatched_hashes,
        "hash_frequency_top": path_hash_counts.most_common(100)
    },
    "clips": clip_rows,
    "read_errors": dict(read_errors),
    "limitations": [
        "PPtr file_id=0 references are resolved within the owning serialized file; nonzero external file references are retained but not resolved by this pass.",
        "Binding path values are hashes, not strings. CRC32 path matches are exploratory candidates only and are not asserted to be Unity Animator.StringToHash results.",
        "Transform paths are reconstructed from serialized parent links and may omit scene/runtime-generated objects.",
        "Binding attribute and type identifiers are reported numerically; semantic property names require verified Unity class/property metadata.",
        "This report does not execute clips or prove which AnimatorController states are reached at runtime."
    ]
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "object_type_counts": report["object_type_counts"],
    "game_object_count": len(game_objects),
    "transform_count": len(transforms),
    "animator_count": len(animator_rows),
    "hierarchy": report["hierarchy"],
    "animation_clip_count": len(clip_rows),
    "generic_binding_total": binding_total,
    "binding_path_hashes": report["binding_path_hashes"],
    "read_errors": dict(read_errors),
    "report": str(OUT)
}, ensure_ascii=False, indent=2))
