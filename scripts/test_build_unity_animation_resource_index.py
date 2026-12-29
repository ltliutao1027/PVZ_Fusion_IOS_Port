import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import build_unity_animation_resource_index as mod


class ResourceIndexTests(unittest.TestCase):
    def test_key_requires_exact_non_null_identity(self):
        self.assertEqual(mod.key(["Assets\\Shared.assets", 12]), ("assets/shared.assets", "12"))
        self.assertIsNone(mod.key(["Assets/a", 0]))
        self.assertIsNone(mod.key(["", 12]))
        self.assertIsNone(mod.key(["only-one"]))

    def test_tight_mesh_atlas_crop_is_usable(self):
        self.assertTrue(mod.atlas_crop_is_usable({
            "status": "cropped_tight_mesh", "output_file": "tight.png"
        }))
        self.assertTrue(mod.atlas_crop_is_usable({
            "status": "cropped", "output_file": "rect.png"
        }))
        self.assertFalse(mod.atlas_crop_is_usable({
            "status": "cropped_tight_mesh", "output_file": None
        }))
        self.assertFalse(mod.atlas_crop_is_usable({
            "status": "tight_mesh_error", "output_file": "bad.png"
        }))

    def test_crop_status_counts_each_sprite_once_across_direct_and_atlas_routes(self):
        counts = mod.classify_animated_sprite_crop_status(
            {("a.assets", "1"), ("b.assets", "2"), ("c.assets", "3"), ("d.assets", "4")},
            {
                ("a.assets", "1"): [{"status": "cropped_direct_texture", "output_file": "direct.png"}],
                ("b.assets", "2"): [{"status": "decoded_png_missing"}],
                ("c.assets", "3"): [{"status": "missing_texture_record"}],
            },
            {
                ("b.assets", "2"): [{"atlas_file": "atlas", "crop_status": "crop_record_missing", "crop_file": None}],
                ("c.assets", "3"): [{"atlas_file": "atlas", "crop_status": "cropped", "crop_file": "atlas.png"}],
            },
        )
        self.assertEqual(counts, {
            "has_crop": 2,
            "no_crop_link": 1,
            "crop_unavailable:crop_record_missing|decoded_png_missing": 1,
        })
        self.assertEqual(sum(counts.values()), 4)

    def test_name_is_never_used_as_sprite_join_key(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            payloads = {
                mod.DIRECT: {"direct_sprite_records": [{"sprite_object": {"assets_file": "a.assets", "path_id": 1}, "sprite_name": "Same", "status": "cropped_direct_texture", "output_file": "direct.png"}]},
                mod.ATLAS: {"atlas_reports": [{"file": "atlas.json", "name": "Atlas", "sprite_entries": [{"index": 0, "sprite_name": "Same", "packed_sprite_entry": {"m_Collection": "b.assets", "m_PathID": 2}}]}]},
                mod.ATLAS_CROPS: {"sprite_records": [{"atlas_file": "atlas.json", "sprite_index": 0, "status": "cropped", "output_file": "atlas.png"}]},
                mod.PPTR: {"clips": [{"clip_key": ["c.assets", 3], "clip_name": "clip", "streamed_pptr_curves": [{"keyframes": [{"time": 0, "mapping_index": 0, "sprite_key": ["z.assets", 99], "sprite_name": "Same", "resolution": "same-file"}]}]}]},
                mod.BINDINGS: {"rows": [{"clip_key": ["c.assets", 3], "controller_name": "ZombieController", "state_name": "Walk", "animator_path_id": "42", "animator_game_object_name": "Zombie", "hierarchy_coverage": 0.75, "generic_binding_index": 4, "path_hash": 123, "candidate_relative_paths": ["Root/Body"], "candidate_component_types": ["SpriteRenderer"], "mapping_index": 0, "initial_sprite_name": "Same", "initial_sprite_object_key": ["z.assets", 99], "initial_frame_indices": {"0": [0]}, "initial_resolution": "same-file"}]},
                mod.STATES: {"controllers": []},
            }
            for path, data in payloads.items():
                actual = root / path.name
                actual.write_text(json.dumps(data), encoding="utf-8")
                payloads[path] = actual
            with patch.object(mod, "DIRECT", payloads[mod.DIRECT]), patch.object(mod, "ATLAS", payloads[mod.ATLAS]), patch.object(mod, "ATLAS_CROPS", payloads[mod.ATLAS_CROPS]), patch.object(mod, "PPTR", payloads[mod.PPTR]), patch.object(mod, "BINDINGS", payloads[mod.BINDINGS]), patch.object(mod, "STATES", payloads[mod.STATES]), patch.object(mod, "OUT", root / "out.json"):
                report = mod.build_index()
            frame = report["clips"][0]["keyframes"][0]
            self.assertEqual(frame["sprite_key"], ["z.assets", "99"])
            self.assertEqual(report["summary"]["animated_sprite_objects_without_crop"], 1)
            self.assertEqual(report["summary"]["animated_sprite_objects_with_crop"], 0)
            self.assertEqual(report["summary"]["animated_sprite_crop_status_counts"], {"no_crop_link": 1})
            self.assertEqual(report["clips"][0]["sprite_objects"][0]["assets"], [])
            evidence = report["clips"][0]["binding_evidence"][0]
            self.assertEqual(evidence["candidate_relative_paths"], ["Root/Body"])
            self.assertEqual(evidence["candidate_component_types"], ["SpriteRenderer"])
            self.assertEqual(evidence["generic_binding_index"], 4)
            self.assertEqual(evidence["initial_sprite_object_key"], ["z.assets", "99"])
            self.assertEqual(evidence["initial_frame_indices"], {"0": [0]})
            self.assertEqual(evidence["initial_frame_indices_json"], '{"0": [0]}')


if __name__ == "__main__":
    unittest.main()
