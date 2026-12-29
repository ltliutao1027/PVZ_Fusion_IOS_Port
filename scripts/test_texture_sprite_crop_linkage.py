#!/usr/bin/env python3
"""Behavior tests for exact Texture2D-to-Sprite crop linkage."""
import tempfile
import unittest
from pathlib import Path

from scripts.unity_sprite_crop_linkage import build_texture_index, resolve_texture, validate_crop_link


class LinkageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.png = Path(self.temp.name) / "texture.png"
        self.png.write_bytes(b"mock decoded PNG file")
        self.record = {"assets_file": "Assets\\Shared.assets", "path_id": 12,
                       "decoded_image": {"status": "decoded", "path": str(self.png),
                                         "width": 64, "height": 32}}
        self.index = build_texture_index([self.record])

    def tearDown(self):
        self.temp.cleanup()

    def test_exact_identity_resolves_case_and_slash_normalized(self):
        result = resolve_texture(self.index, {"m_Collection": "assets/shared.ASSETS", "m_PathID": "12"})
        self.assertEqual(result["status"], "resolved")
        self.assertIs(result["record"], self.record)

    def test_null_and_name_only_refs_never_resolve(self):
        self.assertEqual(resolve_texture(self.index, {"m_Collection": "Assets/Shared.assets", "m_PathID": 0})["status"],
                         "null_or_incomplete_reference")
        self.assertEqual(resolve_texture(self.index, {"name": "texture"})["status"], "null_or_incomplete_reference")

    def test_duplicate_normalized_identity_is_ambiguous_not_overwritten(self):
        duplicate = dict(self.record)
        result = resolve_texture(build_texture_index([self.record, duplicate]),
                                 {"m_Collection": "assets/shared.assets", "m_PathID": 12})
        self.assertEqual(result["status"], "ambiguous_duplicate_identity")
        self.assertEqual(result["candidate_count"], 2)

    def test_decoded_status_and_file_presence_are_required(self):
        failed = dict(self.record, decoded_image={"status": "decode_error", "path": str(self.png)})
        self.assertEqual(resolve_texture(build_texture_index([failed]),
                         {"m_Collection": "Assets/Shared.assets", "m_PathID": 12})["status"],
                         "texture_not_decoded")
        missing = dict(self.record, decoded_image={"status": "decoded", "path": str(self.png) + ".missing"})
        self.assertEqual(resolve_texture(build_texture_index([missing]),
                         {"m_Collection": "Assets/Shared.assets", "m_PathID": 12})["status"],
                         "decoded_png_missing")

    def test_crop_rect_must_fit_and_source_path_match(self):
        sprite = {"texture_rect": {"m_X": 2, "m_Y": 3, "m_Width": 10, "m_Height": 8}}
        self.assertEqual(validate_crop_link(sprite, self.record, str(self.png)), "valid")
        self.assertEqual(validate_crop_link(sprite, self.record, "wrong.png"), "source_png_mismatch")
        sprite["texture_rect"]["m_X"] = 60
        self.assertEqual(validate_crop_link(sprite, self.record, str(self.png)), "rect_out_of_bounds")


if __name__ == "__main__":
    unittest.main()
