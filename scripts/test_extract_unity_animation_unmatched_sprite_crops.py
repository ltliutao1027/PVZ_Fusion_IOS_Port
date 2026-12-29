import unittest
from scripts.extract_unity_animation_unmatched_sprite_crops import identity, crop_bounds

class UnmatchedSpriteCropTests(unittest.TestCase):
    def test_serialized_rect_y_maps_directly_to_decoded_png_rows(self):
        self.assertEqual(crop_bounds({"x":4,"y":882,"width":117,"height":117},512,1024),(4,882,121,999))
    def test_out_of_bounds_rejected(self):
        with self.assertRaises(ValueError):
            crop_bounds({"x":500,"y":900,"width":20,"height":20},512,1024)
    def test_identity_normalizes_collection(self):
        self.assertEqual(identity("Resources\\assets","42"),identity("resources/assets",42))
    def test_zero_identity_rejected(self):
        self.assertIsNone(identity("resources.assets","0"))

if __name__ == "__main__":
    unittest.main()
