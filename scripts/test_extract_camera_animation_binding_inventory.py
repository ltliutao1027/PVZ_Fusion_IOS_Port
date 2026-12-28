#!/usr/bin/env python3
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "camera_binding_inventory", ROOT / "scripts/extract_camera_animation_binding_inventory.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

class CameraAnimationBindingInventoryTests(unittest.TestCase):
    def fixtures(self):
        camera = {
            "source": {"serialized_file": "sharedassets1.assets", "controller_path_id": 6, "controller_name": "Camera"},
            "states": [
                {"name": "Base Layer.idle", "clip_index": 0, "clip": {"serialized_file": "sharedassets1.assets", "path_id": 2, "name": "idle"}},
                {"name": "Base Layer.selecting", "clip_index": 1, "clip": {"serialized_file": "sharedassets1.assets", "path_id": 4, "name": "selecting"}},
                {"name": "Base Layer.idleToSelecting", "clip_index": 2, "clip": {"serialized_file": "sharedassets1.assets", "path_id": 3, "name": "idleToSelecting"}},
                {"name": "Base Layer.selectingToIdle", "clip_index": 3, "clip": {"serialized_file": "sharedassets1.assets", "path_id": 5, "name": "selectingToIdle"}},
            ],
        }
        hierarchy = {"clips": [
            {"assets_file": "sharedassets1.assets", "path_id": pid, "binding_count": 1,
             "bindings": [{"binding_index": 0, "path_hash": pid * 10, "attribute": 1, "type_id": 4,
                           "class_id": 4, "crc32_path_candidates": [{"path": "Main Camera/Camera"}]}]}
            for pid in (2, 3, 4, 5)
        ]}
        return camera, hierarchy

    def test_only_four_exact_camera_controller_clips_are_selected(self):
        camera, hierarchy = self.fixtures()
        report = MODULE.build(camera, hierarchy)
        self.assertEqual(report["clip_count_expected"], 4)
        self.assertEqual(report["clip_count_found"], 4)
        self.assertEqual([x["path_id"] for x in report["clips"]], [2, 4, 3, 5])
        self.assertEqual([x["state"] for x in report["clips"]],
                         ["idle", "selecting", "idleToSelecting", "selectingToIdle"])

    def test_crc32_matches_are_never_claimed_as_exact_paths(self):
        camera, hierarchy = self.fixtures()
        report = MODULE.build(camera, hierarchy)
        binding = report["clips"][0]["bindings"][0]
        self.assertEqual(binding["hierarchy_path_resolution"], "single-crc32-candidate")
        self.assertIn("candidates", report["interpretation"]["hierarchy_candidates"])
        self.assertIn("not proof", report["interpretation"]["hierarchy_candidates"])

    def test_missing_camera_clip_is_reported(self):
        camera, hierarchy = self.fixtures()
        hierarchy["clips"] = hierarchy["clips"][:-1]
        report = MODULE.build(camera, hierarchy)
        self.assertEqual(report["clip_count_found"], 3)
        self.assertEqual(report["missing_clips"][0]["path_id"], 5)

if __name__ == "__main__":
    unittest.main()
