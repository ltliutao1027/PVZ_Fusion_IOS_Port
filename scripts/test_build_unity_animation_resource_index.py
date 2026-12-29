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

    def test_name_is_never_used_as_sprite_join_key(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            payloads = {
                mod.DIRECT: {"direct_sprite_records": [{"sprite_object": {"assets_file": "a.assets", "path_id": 1}, "sprite_name": "Same", "status": "cropped_direct_texture", "output_file": "direct.png"}]},
                mod.ATLAS: {"atlas_reports": [{"file": "atlas.json", "name": "Atlas", "sprite_entries": [{"index": 0, "sprite_name": "Same", "packed_sprite_entry": {"m_Collection": "b.assets", "m_PathID": 2}}]}]},
                mod.ATLAS_CROPS: {"sprite_records": [{"atlas_file": "atlas.json", "sprite_index": 0, "status": "cropped", "output_file": "atlas.png"}]},
                mod.PPTR: {"clips": [{"clip_key": ["c.assets", 3], "clip_name": "clip", "streamed_pptr_curves": [{"keyframes": [{"time": 0, "mapping_index": 0, "sprite_key": ["z.assets", 99], "sprite_name": "Same", "resolution": "same-file"}]}]}]},
                mod.BINDINGS: {"rows": []},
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
            self.assertEqual(report["clips"][0]["sprite_objects"][0]["assets"], [])


if __name__ == "__main__":
    unittest.main()
