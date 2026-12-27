#!/usr/bin/env python3
import unittest
from parse_unity_build_settings import parse_scene_paths


class BuildSettingsSceneListTests(unittest.TestCase):
    def test_two_length_prefixed_scene_paths(self):
        paths = [b"Assets/Scenes/Main.unity", b"Assets/ANewPVZ/NewPVZ.unity"]
        raw = len(paths).to_bytes(4, "little")
        for path in paths:
            raw += len(path).to_bytes(4, "little") + path
        parsed, consumed = parse_scene_paths(raw)
        self.assertEqual(parsed, [p.decode() for p in paths])
        self.assertEqual(consumed, len(raw))

    def test_rejects_truncated_path(self):
        raw = (1).to_bytes(4, "little") + (24).to_bytes(4, "little") + b"short"
        with self.assertRaises(ValueError):
            parse_scene_paths(raw)

    def test_rejects_non_scene_path(self):
        path = b"not-a-scene"
        raw = (1).to_bytes(4, "little") + len(path).to_bytes(4, "little") + path
        with self.assertRaises(ValueError):
            parse_scene_paths(raw)


if __name__ == "__main__":
    unittest.main()
