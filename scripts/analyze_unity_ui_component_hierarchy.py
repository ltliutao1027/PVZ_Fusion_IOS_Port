#!/usr/bin/env python3
"""Join PPtr-referenced MonoBehaviour UI components to GameObjects and Transform ancestry."""
from collections import Counter
from pathlib import Path
import json

INPUT = Path("work/unity-input/data.unity3d")
COMPONENTS = Path("unity-monobehaviour-pptr-components-report.json")
OUT = Path("unity-ui-component-hierarchy-report.json")
OBJECTS = {}

def attrs(value):
    if isinstance(value, dict): return value
    result = {}
    try: result.update(vars(value))
    except Exception: pass
    for cls in type(value).__mro__:
        slots = getattr(cls, "__slots__", ())
        if isinstance(slots, str): slots = (slots,)
        for name in slots:
            if name not in ("__dict__", "__weakref__") and name not in result:
                try: result[name] = getattr(value, name)
                except Exception: pass
    return result

def get(value, key, default=None): return attrs(value).get(key, default)

def object_type_name(obj):
    """Read UnityPy's ClassIDType enum as well as dict/record-style type wrappers."""
    if obj is None: return ""
    value = getattr(obj, "type", None)
    name = getattr(value, "name", None)
    if name: return str(name)
    name = get(value, "name", None)
    if name: return str(name)
    return str(value or "").rsplit(".", 1)[-1]

def ptr(value):
    if value is None: return None
    d = attrs(value)
    path_id = d.get("m_PathID", d.get("path_id"))
    if path_id is None:
        path_id = getattr(value, "m_PathID", getattr(value, "path_id", None))
    if path_id is None: return None
    file_id = d.get("m_FileID", d.get("file_id", None))
    if file_id is None:
        file_id = getattr(value, "m_FileID", getattr(value, "file_id", 0))
    try: return {"file_id": int(file_id or 0), "path_id": int(path_id)}
    except (TypeError, ValueError): return None

def primitive(value, depth=0):
    if depth > 4: return "<depth-limit>"
    if value is None or isinstance(value, (str, int, float, bool)): return value
    p = ptr(value)
    if p: return {"kind": "PPtr", **p}
    if isinstance(value, (list, tuple)): return [primitive(x, depth + 1) for x in list(value)[:100]]
    d = attrs(value)
    if d: return {str(k): primitive(v, depth + 1) for k, v in list(d.items())[:80]
                  if not str(k).startswith("_") and k != "object_reader"}
    return type(value).__name__

def resolve_key(source_file, pointer, file_objects):
    p = ptr(pointer)
    if not p or p["path_id"] == 0: return None
    if p["file_id"] == 0: return (source_file, str(p["path_id"]))
    source = file_objects.get(source_file)
    externals = getattr(source, "externals", []) if source is not None else []
    index = p["file_id"] - 1
    if 0 <= index < len(externals):
        ext = externals[index]
        for attr in ("name", "path", "file_path"):
            value = getattr(ext, attr, None)
            if value:
                raw = str(value).replace("\\", "/")
                for candidate in (raw, raw.rsplit("/", 1)[-1]):
                    key = (candidate, str(p["path_id"]))
                    if key in OBJECTS: return key
    return None

def classify_component(fields):
    names = {x.get("name") for x in fields}
    if "m_FillMethod" in names and "m_Sprite" in names: return "Image"
    if "m_text" in names: return "TMP_Text"
    if "healthSlider" in names: return "BoardHealthSlider"
    if "m_Content" in names and "m_Viewport" in names: return "ScrollRect"
    return "MonoBehaviour"

def serialized_pointer(fields, name):
    field = next((x for x in fields if x.get("name") == name), None)
    if not field: return None
    children = {x.get("name"): x.get("value") for x in field.get("children", [])}
    if "m_PathID" not in children: return None
    try: return {"file_id": int(children.get("m_FileID", "0")), "path_id": int(children["m_PathID"])}
    except (TypeError, ValueError): return None

def build_report(component_report, env_objects):
    global OBJECTS
    OBJECTS, file_objects = {}, {}
    for obj in env_objects:
        af = getattr(obj, "assets_file", None)
        fn = str(getattr(af, "name", "<unknown>"))
        OBJECTS[(fn, str(getattr(obj, "path_id", "")))] = obj
        file_objects[fn] = af

    rows = []
    for component in component_report.get("objects", []):
        fn, fields = component.get("assets_file", "resources.assets"), component.get("fields", [])
        go, sprite = serialized_pointer(fields, "m_GameObject"), serialized_pointer(fields, "m_Sprite")
        owner_key = (fn, str(go["path_id"])) if go and go["file_id"] == 0 and go["path_id"] else None
        sprite_key = (fn, str(sprite["path_id"])) if sprite and sprite["file_id"] == 0 and sprite["path_id"] else None
        rows.append({"assets_file": fn, "path_id": str(component.get("path_id")),
                     "component_kind": classify_component(fields), "component_status": component.get("status"),
                     "owner_key": owner_key, "sprite_key": sprite_key,
                     "serialized_field_names": [x.get("name") for x in fields]})

    cache, errors = {}, []
    def object_data(key):
        if not key: return None
        if key in cache: return cache[key]
        obj = OBJECTS.get(key)
        if obj is None: cache[key] = None; return None
        try: cache[key] = (obj, obj.read())
        except Exception as exc:
            errors.append({"key": list(key), "error": type(exc).__name__ + ": " + str(exc)[:240]})
            cache[key] = None
        return cache[key]
    def object_name(key):
        item = object_data(key)
        return str(get(item[1], "m_Name", "")) if item else None
    def component_refs(data):
        refs = []
        for entry in (get(data, "m_Component", []) or []):
            p = ptr(get(entry, "component", entry))
            if p: refs.append(p)
        return refs
    def transform_for_game_object(fn, data):
        for p in component_refs(data):
            key = resolve_key(fn, p, file_objects)
            obj = OBJECTS.get(key) if key else None
            typ = object_type_name(obj)
            if typ in ("Transform", "RectTransform"): return key
        return None
    def transform_chain(key, max_depth=40):
        chain, seen, current = [], set(), key
        while current and current not in seen and len(chain) < max_depth:
            seen.add(current)
            item = object_data(current)
            if not item:
                chain.append({"key": list(current), "status": "unreadable_or_missing"})
                break
            obj, data = item
            _, go_key = (None, resolve_key(current[0], get(data, "m_GameObject"), file_objects))
            row = {"transform_path_id": current[1],
                   "transform_type": object_type_name(obj) or "unknown",
                   "game_object_path_id": go_key[1] if go_key else None,
                   "game_object_name": object_name(go_key)}
            for name in ("m_LocalPosition", "m_LocalRotation", "m_LocalScale", "m_AnchoredPosition",
                         "m_SizeDelta", "m_AnchorMin", "m_AnchorMax", "m_Pivot", "m_OffsetMin", "m_OffsetMax"):
                value = get(data, name)
                if value is not None: row[name] = primitive(value)
            current = resolve_key(current[0], get(data, "m_Father"), file_objects)
            chain.append(row)
        return chain

    for row in rows:
        key = row["owner_key"]
        item = object_data(key)
        owner = None
        if item:
            _, data = item
            transform_key = transform_for_game_object(key[0], data)
            owner = {"path_id": key[1], "name": str(get(data, "m_Name", "")),
                     "active": bool(get(data, "m_IsActive", True)), "layer": get(data, "m_Layer"),
                     "component_refs": component_refs(data),
                     "transform_path_id": transform_key[1] if transform_key else None,
                     "hierarchy_chain": transform_chain(transform_key) if transform_key else []}
        row["owner_game_object"] = owner
        sprite_item = object_data(row["sprite_key"])
        row["sprite"] = ({"path_id": row["sprite_key"][1], "name": str(get(sprite_item[1], "m_Name", "")),
                          "rect": primitive(get(sprite_item[1], "m_Rect"))}
                         if sprite_item and row["sprite_key"] else None)
        row["owner_status"] = "resolved" if owner else ("null_or_missing" if not key else "unresolved")
        row["sprite_status"] = "resolved" if row["sprite"] else ("null_or_missing" if not row["sprite_key"] else "unresolved")

    kinds = Counter(x["component_kind"] for x in rows)
    owners = Counter(x["owner_status"] for x in rows)
    sprites = Counter(x["sprite_status"] for x in rows if x["component_kind"] == "Image")
    return {"title": "PPtr-referenced UI component to GameObject and Transform hierarchy",
            "component_report_reader": component_report.get("reader"),
            "component_inventory_count": len(rows), "component_kind_counts": dict(kinds),
            "owner_resolution_counts": dict(owners), "image_sprite_resolution_counts": dict(sprites),
            "resolved_owner_count": sum(x["owner_status"] == "resolved" for x in rows),
            "resolved_image_sprite_count": sum(x["component_kind"] == "Image" and x["sprite_status"] == "resolved" for x in rows),
            "components": rows, "object_read_error_count": len(errors), "object_read_errors": errors[:100],
            "limitations": ["Only PPtr-targeted MonoBehaviour components and their direct owner GameObjects are included.",
                            "Transform ancestry follows m_Father; sibling order and Canvas sorting are not inferred.",
                            "Sprite texture and atlas extraction remain represented by separate SpriteAtlas reports."]}

def main():
    if not INPUT.is_file() or not COMPONENTS.is_file(): raise SystemExit("Missing Unity bundle or PPtr component report")
    import UnityPy
    env = UnityPy.load(str(INPUT))
    report = build_report(json.loads(COMPONENTS.read_text(encoding="utf-8")), list(env.objects))
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    keys = ("component_inventory_count", "component_kind_counts", "owner_resolution_counts",
            "image_sprite_resolution_counts", "resolved_owner_count", "resolved_image_sprite_count",
            "object_read_error_count")
    print(json.dumps({k: report[k] for k in keys} | {"report": str(OUT)}, ensure_ascii=False))

if __name__ == "__main__": main()
