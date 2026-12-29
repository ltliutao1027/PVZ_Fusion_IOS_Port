import unittest
from scripts.extract_unity_animation_direct_sprite_crops import identity, crop_bounds, build_index

class DirectSpriteCropTests(unittest.TestCase):
    def test_unity_rect_bottom_left_conversion(self):
        self.assertEqual(crop_bounds({"x": 4, "y": 882, "width": 117, "height": 117}, 512, 1024),
                         (4, 25, 121, 142))
    def test_out_of_bounds_rejected(self):
        with self.assertRaises(ValueError):
            crop_bounds({"x": 500, "y": 900, "width": 20, "height": 20}, 512, 1024)
    def test_identity_normalizes_slashes_and_case(self):
        self.assertEqual(identity("Resources\\assets", "328"), identity("resources/assets", "328"))
    def test_null_identity_rejected(self):
        self.assertIsNone(identity("resources.assets", 0))
    def test_duplicate_texture_identity_is_preserved(self):
        idx = build_index([{"assets_file":"resources.assets","path_id":"1"},
                           {"assets_file":"resources.assets","path_id":"1"}])
        self.assertEqual(len(idx[("resources.assets","1")]), 2)

if __name__ == "__main__":
    unittest.main()
