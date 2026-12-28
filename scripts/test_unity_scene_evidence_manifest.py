#!/usr/bin/env python3
"""Validate the committed evidence snapshot from the original Unity scene files."""
import json
from pathlib import Path

path = Path("docs/evidence/unity-scene-evidence-manifest.json")
data = json.loads(path.read_text(encoding="utf-8"))
assert data["schema"] == "pvz-fusion-unity-scene-evidence/v1"
assert data["provenance"]["apk"] == "PVZ_Fusion_4.2_AZ.apk"
assert data["provenance"]["archive_member"] == "assets/bin/Data/data.unity3d"
assert data["scene_files"] == ["level0", "level1"]
assert data["scene_object_count"] == 73
assert data["pptr_reference_count"] == 203
assert sum(data["object_type_counts"].values()) == 73

legacy = data["scenes"]["level0"]
board = data["scenes"]["level1"]
assert legacy["object_count"] == 47 and len(legacy["game_objects"]) == 8
assert board["object_count"] == 26 and len(board["game_objects"]) == 5
assert {x["name"] for x in legacy["game_objects"]} >= {
    "EventSystem", "Prelude", "Main Camera", "GameAPP", "BlackMask", "Canvas", "CanvasUp"
}
assert {x["name"] for x in board["game_objects"]} == {
    "Camera", "EventSystem", "Main Camera", "GameAPP", "Canvas"
}
grid = next(x for x in board["mono_behaviours"] if x["script"] == "GridManager")
payload = bytes.fromhex(grid["raw_hex"])
assert grid["path_id"] == 24
assert grid["script_path_id"] == 3994
assert grid["raw_size_bytes"] == 196
assert len(payload) == 196
assert grid["read_status"] == "read_check_disabled"
assert data["limitations"], "Evidence limitations must remain explicit"
print(json.dumps({
    "status": "passed",
    "scenes": 2,
    "serialized_objects": data["scene_object_count"],
    "pptr_references": data["pptr_reference_count"],
    "grid_manager_payload_bytes": len(payload),
    "checks": ["source provenance", "scene inventory", "GameObject identity", "GridManager raw payload integrity", "limitations retained"]
}, indent=2))
