#!/usr/bin/env python3
"""Validate scene UI ownership and Animator dependency evidence."""
import json
from pathlib import Path

data = json.loads(Path("ios-port/docs/SCENE_RESOURCE_DEPENDENCY_INVENTORY.json").read_text(encoding="utf-8"))
assert data["schema_version"] == 1
ui = data["ui_inventory"]
assert ui["total_components"] == 83
assert ui["scene_components"] == {"level0": 15, "level1": 9}
assert ui["scene_monoscript_components"] == 24
assert ui["image_sprite_references_resolved"] == 47
assert ui["owner_resolution"] == {"resolved": 81, "null_or_missing": 2}
unresolved = {(x["serialized_file"], x["path_id"]) for x in ui["unresolved_owner_records"]}
assert unresolved == {("sharedassets0.assets", "9"), ("resources.assets", "212352")}
assert all(x["serialized_file"] not in ("level0", "level1") for x in ui["unresolved_owner_records"])
anim = data["scene_animator_dependency"]
assert anim["animator"]["scene"] if "scene" in anim["animator"] else True
assert anim["animator"]["path_id"] == 12
assert anim["animator"]["game_object"] == "Main Camera"
assert anim["controller_candidate"]["name"] == "Camera"
assert anim["controller_candidate"]["resolution_status"] == "resolved"
assert "fileID=2 is one-based" in anim["controller_candidate"]["resolution_basis"]
assert "ambiguous" not in anim["controller_candidate"]["resolution_basis"].lower()
assert "clip binding paths" in anim["next_validation"]
assert [(x["path_id"], x["name"]) for x in anim["clips"]] == [(2, "idle"), (4, "selecting"), (3, "idleToSelecting"), (5, "selectingToIdle")]
inventory = data["project_wide_animation_inventory"]
assert inventory["animators"] == 1587
assert inventory["resolved_controller_clip_links"] == 2985
atlas = data["atlas_inventory"]
assert atlas["atlas_count"] == 73
assert sum(atlas["atlas_sprite_png_match_counts"].values()) == 1854
print(json.dumps({"status": "passed", "scene_ui_components": 24, "resolved_image_sprites": 47, "non_scene_unresolved_owner_records": 2, "camera_controller_clips": 4, "sprite_atlases": 73}, indent=2))
