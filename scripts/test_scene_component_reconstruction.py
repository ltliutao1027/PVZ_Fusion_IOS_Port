#!/usr/bin/env python3
"""Validate serialized transform and scene-component reconstruction evidence."""
import json
from pathlib import Path

data = json.loads(Path("ios-port/docs/SCENE_COMPONENT_RECONSTRUCTION.json").read_text(encoding="utf-8"))
assert data["schema_version"] == 1
summary = data["summary"]
assert summary["scenes"] == 2
assert summary["gameobjects"] == summary["transforms"] == 13
assert summary["serialized_scene_objects"] == 73
assert summary["scene_monobehaviours"] == summary["il2cpp_type_matches"] == 24
assert summary["field_schema_matches"] == 24
assert summary["custom_field_objects"] == 17
assert summary["ui_components"] == 83
assert summary["ui_owner_resolved"] == 81
assert summary["ui_image_sprites_resolved"] == 47
transforms = data["transforms"]
assert len(transforms) == 13
keys = {(x["scene"], x["transform_path_id"]) for x in transforms}
assert len(keys) == 13
for item in transforms:
    assert len(item["position"]) == 3 and len(item["scale"]) == 3
    assert item["parent"] is None or (item["scene"], item["parent"]) in keys
old_mask = next(x for x in transforms if x["scene"] == "level0" and x["gameobject"] == "BlackMask")
assert old_mask["parent"] == 12 and old_mask["scale"] == [100, 100, 1]
new_camera = next(x for x in transforms if x["scene"] == "level1" and x["gameobject"] == "Main Camera")
assert new_camera["parent"] == 6 and new_camera["position"] == [5, -2.5, -10]
classes = {scene: set(row["classes"]) for scene, row in ((x["scene"], x) for x in data["scene_scripts"])}
assert {"GameAPP", "CheatKey", "Volume"} <= classes["level0"]
assert {"GameAPP", "GridManager", "InputManager"} <= classes["level1"]
assert "Two UI component owners are null or missing; all 47 Image sprite references resolved." in data["limitations"]
print(json.dumps({"status": "passed", "transforms": len(transforms), "scene_scripts": summary["scene_monobehaviours"], "checks": ["serialized transform positions/scales", "parent references", "legacy/new manager composition", "component and UI evidence counts"]}, indent=2))
