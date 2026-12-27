#!/usr/bin/env python3
"""Validate the evidence-derived Unity scene hierarchy baseline."""
import json
from pathlib import Path

data = json.loads(Path("ios-port/docs/SCENE_RECONSTRUCTION_BASELINE.json").read_text(encoding="utf-8"))
assert data["schema_version"] == 1
assert data["source"]["run_id"] == 52107708449
for scene_name, scene in data["scenes"].items():
    nodes = scene["nodes"]
    assert len(nodes) == scene["gameobject_count"], scene_name
    gameobjects = [node["gameobject_path_id"] for node in nodes]
    transforms = {node["transform_path_id"] for node in nodes}
    assert len(gameobjects) == len(set(gameobjects)), scene_name
    assert len(transforms) == len(nodes), scene_name
    for node in nodes:
        parent = node["parent_transform_path_id"]
        assert parent is None or parent in transforms, (scene_name, node["path"])
        component_ids = [component["path_id"] for component in node["components"]]
        assert len(component_ids) == len(set(component_ids)), (scene_name, node["path"])
        assert any(component["type"] in ("Transform", "RectTransform") for component in node["components"])
    assert scene["unvisited_transform_count"] == 0, scene_name

legacy = next(node for node in data["scenes"]["level0"]["nodes"] if node["name"] == "GameAPP")
assert {c.get("script_class") for c in legacy["components"]} >= {"GameAPP", "CheatKey", "Volume"}
new = next(node for node in data["scenes"]["level1"]["nodes"] if node["name"] == "GameAPP")
assert {c.get("script_class") for c in new["components"]} >= {"GameAPP", "GridManager", "InputManager"}
assert all(c["script_assembly"] == "NewPVZ" for c in new["components"] if c["type"] == "MonoBehaviour")
print(json.dumps({"status": "passed", "scenes": len(data["scenes"]), "gameobjects": sum(s["gameobject_count"] for s in data["scenes"].values()), "transforms": sum(s["transform_count"] for s in data["scenes"].values()), "checks": ["unique object IDs", "valid parent transform references", "component IDs unique per scene", "all transforms traversed", "legacy/new GameAPP composition"]}, indent=2))
