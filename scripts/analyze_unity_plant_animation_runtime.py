#!/usr/bin/env python3
"""Correlate plant Animator roots with serialized SpriteRenderer -> Sprite references."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import re
import UnityPy

INPUT = Path("work/unity-input/data.unity3d")
ANIM = Path("unity-animation-controller-links-report.json")
OUT = Path("unity-plant-animation-runtime-report.json")
PLANTS = [
    "Peashooter", "Sunflower", "CherryBomb", "Wallnut", "PotatoMine", "Chomper",
    "PeaSunFlower", "TwinSunflower", "CherryShooter", "PeaNut", "PeaMine",
    "PeaChomper", "SunBomb", "SunNut", "SunMine", "SunChomper", "CherryNut",
    "CherryMine", "CherryChomper", "PotatoNut", "NutChomper", "PotatoChomper",
    "SuperGatling", "SuperChomper", "Repeater", "GatlingPea", "Tallnut",
    "LoonNut", "LoonNut_explode"
]
if not INPUT.is_file() or not ANIM.is_file():
    raise SystemExit("Missing Unity input or animation-controller report")

def get(v, n, d=None):
    if isinstance(v, dict):
        return v.get(n, d)
    try:
        return getattr(v, n)
    except Exception:
        return d

def attrs(v):
    if isinstance(v, dict):
        return v
    try:
        return vars(v)
    except Exception:
        return {}

def seq(v):
    try:
        return list(v) if v is not None else []
    except Exception:
        return []

def typ(o):
    return str(get(get(o, "type"), "name", get(o, "type", "unknown")))

def key(o):
    return (str(get(get(o, "assets_file"), "name", "?")), int(get(o, "path_id", 0)))

def ptr(v):
    d = attrs(v)
    pid = d.get("m_PathID", d.get("path_id"))
    fid = d.get("m_FileID", d.get("file_id", 0))
    if pid is None:
        try:
            pid = object.__getattribute__(v, "m_PathID")
            fid = object.__getattribute__(v, "m_FileID")
        except Exception:
            return None
    try:
        return {"file_id": int(fid or 0), "path_id": int(pid)}
    except Exception:
        return None

def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())

def matches_for(row):
    labels = [row.get("controller_name") or "", row.get("game_object_name") or ""]
    labels.extend(x.get("name", "") for x in row.get("game_object_hierarchy", []))
    hay = " ".join(norm(x) for x in labels)
    return [p for p in PLANTS if norm(p) and norm(p) in hay]

env = UnityPy.load(str(INPUT))
objects = list(env.objects)
bykey = {key(o): o for o in objects}
by_path = defaultdict(list)
for o in objects:
    by_path[int(get(o, "path_id", 0))].append(o)

cache = {}
read_errors = Counter()
def read(o):
    k = key(o)
    if k not in cache:
        try:
            cache[k] = o.read()
        except Exception as exc:
            cache[k] = None
            read_errors[type(exc).__name__] += 1
    return cache[k]

def resolve(p, owner_file, expected=None):
    if not p or p["path_id"] == 0:
        return None, "null"
    if p["file_id"] == 0:
        o = bykey.get((owner_file, p["path_id"]))
        if o is not None and (expected is None or typ(o) == expected):
            return key(o), "same-file"
        return None, "same-file-unresolved"
    candidates = [o for o in by_path.get(p["path_id"], [])
                  if expected is None or typ(o) == expected]
    if len(candidates) == 1:
        return key(candidates[0]), "unique-path-id-candidate"
    return None, "external-ambiguous" if candidates else "external-unresolved"

anim = json.loads(ANIM.read_text(encoding="utf-8"))
selected = []
for row in anim.get("animators", []):
    plants = matches_for(row)
    if plants:
        selected.append((row, plants))

game_object_cache = {}
component_cache = {}
sprite_cache = {}
def components_for_go(go_key):
    if go_key in component_cache:
        return component_cache[go_key]
    go = bykey.get(go_key)
    if go is None or typ(go) != "GameObject":
        component_cache[go_key] = []
        return []
    data = read(go)
    result = []
    if data is not None:
        for entry in seq(get(data, "m_Component")):
            p = ptr(get(entry, "component", entry))
            ck, status = resolve(p, go_key[0])
            if ck and ck in bykey:
                result.append((ck, typ(bykey[ck]), status))
    component_cache[go_key] = result
    return result

def sprite_info(sprite_key):
    if sprite_key in sprite_cache:
        return sprite_cache[sprite_key]
    obj = bykey.get(sprite_key)
    data = read(obj) if obj is not None and typ(obj) == "Sprite" else None
    info = {"key": list(sprite_key), "name": str(get(data, "m_Name", "") or "") if data else None}
    sprite_cache[sprite_key] = info
    return info

plant_rows = []
per_plant = defaultdict(lambda: {
    "animator_count": 0, "unique_animator_roots": set(),
    "sprite_renderer_count": 0, "sprite_link_count": 0,
    "unique_sprite_objects": set(), "sprite_names": Counter()
})
seen_animators = set()
for row, plants in selected:
    animator_key = tuple(row.get("key") or [])
    if not animator_key or animator_key in seen_animators:
        continue
    seen_animators.add(animator_key)
    subtree = row.get("game_object_subtree", [])
    sprite_links = []
    renderer_count = 0
    for node in subtree:
        raw_go_key = node.get("key")
        if not isinstance(raw_go_key, list) or len(raw_go_key) != 2:
            continue
        go_key = (str(raw_go_key[0]), int(raw_go_key[1]))
        for component_key, component_type, resolution in components_for_go(go_key):
            if component_type != "SpriteRenderer":
                continue
            renderer_count += 1
            renderer = read(bykey[component_key])
            sprite_ptr = ptr(get(renderer, "m_Sprite")) if renderer is not None else None
            sprite_key, sprite_resolution = resolve(sprite_ptr, component_key[0], "Sprite")
            info = sprite_info(sprite_key) if sprite_key else None
            sprite_links.append({
                "game_object": {"key": list(go_key), "name": node.get("name")},
                "renderer_key": list(component_key),
                "sprite_pointer": sprite_ptr,
                "sprite_resolution": sprite_resolution,
                "sprite": info
            })
    root = row.get("game_object_name") or ""
    plant_rows.append({
        "animator_key": list(animator_key),
        "game_object_name": root,
        "controller_name": row.get("controller_name"),
        "matched_plant_types": plants,
        "hierarchy": row.get("game_object_hierarchy", []),
        "subtree_node_count": len(subtree),
        "sprite_renderer_count": renderer_count,
        "resolved_sprite_link_count": sum(bool(x["sprite"]) for x in sprite_links),
        "sprite_links": sprite_links
    })
    for plant in plants:
        item = per_plant[plant]
        item["animator_count"] += 1
        item["unique_animator_roots"].add((str(animator_key[0]), int(animator_key[1])))
        item["sprite_renderer_count"] += renderer_count
        for link in sprite_links:
            if link["sprite"]:
                sk = tuple(link["sprite"]["key"])
                item["unique_sprite_objects"].add(sk)
                item["sprite_link_count"] += 1
                if link["sprite"]["name"]:
                    item["sprite_names"][link["sprite"]["name"]] += 1

summary = []
for plant in PLANTS:
    item = per_plant[plant]
    summary.append({
        "plant_type": plant,
        "animator_count": item["animator_count"],
        "unique_animator_roots": len(item["unique_animator_roots"]),
        "sprite_renderer_count": item["sprite_renderer_count"],
        "resolved_sprite_link_count": item["sprite_link_count"],
        "unique_sprite_object_count": len(item["unique_sprite_objects"]),
        "top_sprite_names": [{"name": n, "link_count": c}
                             for n, c in item["sprite_names"].most_common(40)]
    })

report = {
    "environment_object_count": len(objects),
    "source_animator_count": len(anim.get("animators", [])),
    "plant_animator_count": len(plant_rows),
    "plant_types_with_animators": sum(x["animator_count"] > 0 for x in summary),
    "plant_types": summary,
    "animators": plant_rows,
    "read_errors": dict(read_errors),
    "limitations": [
        "Plant matching is based on serialized Animator controller and root GameObject names; aliases and runtime-created objects may be missed.",
        "SpriteRenderer.m_Sprite links are serialized references and do not prove that a renderer is active in every gameplay state.",
        "External nonzero file_id references resolved by path ID remain candidates unless their file identity is independently confirmed."
    ]
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "source_animator_count": report["source_animator_count"],
    "plant_animator_count": report["plant_animator_count"],
    "plant_types_with_animators": report["plant_types_with_animators"],
    "plant_type_summary": summary,
    "report": str(OUT)
}, ensure_ascii=False, indent=2))
