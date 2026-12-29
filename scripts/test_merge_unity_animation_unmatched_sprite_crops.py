import unittest
from scripts.merge_unity_animation_unmatched_sprite_crops import merge


class MergeUnmatchedSpriteCropsTests(unittest.TestCase):
    def test_exact_identity_links_crop_and_recounts_unique_sprites(self):
        index = {"summary": {}, "clips": [
            {"sprite_objects": [
                {"sprite_key": ["resources.assets", "12"], "assets": []},
                {"sprite_key": ["resources.assets", "13"], "assets": []},
            ]},
            {"sprite_objects": [
                {"sprite_key": ["RESOURCES.assets", 12], "assets": []},
            ]},
        ]}
        report = {"sprite_records": [
            {"sprite_object": {"assets_file": "resources.assets", "path_id": 12},
             "status": "cropped_unmatched_sprite", "output_file": "12.png",
             "texture_ref": {"path_id": 4}, "sprite_rect": {"x": 0},
             "link_basis": "exact PPtr"},
        ]}
        result = merge(index, report)
        self.assertEqual(result["unique_sprites_linked"], 1)
        self.assertEqual(result["merged_assets"], 2)
        self.assertEqual(index["summary"]["animated_sprite_objects_with_crop"], 1)
        self.assertEqual(index["summary"]["animated_sprite_objects_without_crop"], 1)
        self.assertEqual(index["clips"][0]["sprite_objects"][0]["assets"][0]["crop_file"], "12.png")

    def test_same_name_does_not_join(self):
        index = {"summary": {}, "clips": [{"sprite_objects": [
            {"sprite_key": ["a.assets", "1"], "sprite_name": "same", "assets": []}
        ]}]}
        report = {"sprite_records": [
            {"sprite_object": {"assets_file": "b.assets", "path_id": 1},
             "sprite_name": "same", "status": "cropped_unmatched_sprite", "output_file": "x.png"}
        ]}
        result = merge(index, report)
        self.assertEqual(result["unique_sprites_linked"], 0)
        self.assertEqual(index["clips"][0]["sprite_objects"][0]["assets"], [])


if __name__ == "__main__":
    unittest.main()
