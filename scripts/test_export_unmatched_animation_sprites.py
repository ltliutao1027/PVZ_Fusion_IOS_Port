#!/usr/bin/env python3
"""Regression tests for exact-identity unmatched Sprite diagnostics."""
import unittest

import export_unmatched_animation_sprites as exporter


class UnmatchedSpriteReportTests(unittest.TestCase):
    def test_identity_requires_exact_collection_and_path_id(self):
        self.assertEqual(exporter.identity(["A\\\\B.assets", 12]), ("a/b.assets", "12"))
        self.assertIsNone(exporter.identity(["only-one"]))
        self.assertIsNone(exporter.identity(["collection", 0]))

    def test_report_separates_unlinked_linked_and_usable_sprites(self):
        key_unlinked = ["a.assets", "1"]
        key_linked = ["b.assets", "2"]
        key_cropped = ["c.assets", "3"]
        document = {"clips": [
            {
                "clip_name": "walk",
                "keyframes": [
                    {"sprite_key": key_unlinked, "time": 0.0},
                    {"sprite_key": key_linked, "time": 0.1},
                    {"sprite_key": key_cropped, "time": 0.2},
                ],
                "sprite_objects": [
                    {"sprite_key": key_unlinked, "sprite_name": "NoLink", "assets": []},
                    {"sprite_key": key_linked, "sprite_name": "NoCrop",
                     "assets": [{"kind": "atlas", "crop_status": "crop_error",
                                 "crop_file": None}]},
                    {"sprite_key": key_cropped, "sprite_name": "Ready",
                     "assets": [{"kind": "atlas", "crop_status": "cropped_tight_mesh",
                                 "crop_file": "ready.png"}]},
                ],
            },
            {
                "clip_name": "run",
                "keyframes": [{"sprite_key": key_unlinked, "time": 0.5}],
                "sprite_objects": [
                    {"sprite_key": key_unlinked, "sprite_name": "NoLink", "assets": []},
                ],
            },
        ]}

        report = exporter.build_report(document)
        self.assertEqual(report["summary"], {
            "unmatched_sprite_count": 2,
            "no_crop_link": 1,
            "linked_without_usable_crop": 1,
        })
        by_key = {tuple(item["sprite_key"]): item for item in report["sprites"]}
        self.assertEqual(by_key[("a.assets", "1")]["keyframe_count"], 2)
        self.assertEqual(by_key[("a.assets", "1")]["status"], "no_crop_link")
        self.assertEqual(by_key[("b.assets", "2")]["status"], "linked_without_usable_crop")
        self.assertNotIn(("c.assets", "3"), by_key)

    def test_rejects_document_without_clips_array(self):
        with self.assertRaises(ValueError):
            exporter.build_report({})


if __name__ == "__main__":
    unittest.main()
