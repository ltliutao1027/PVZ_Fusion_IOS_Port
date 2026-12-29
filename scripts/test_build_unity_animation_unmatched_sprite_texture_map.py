import unittest
from scripts.build_unity_animation_unmatched_sprite_texture_map import identity, rect_values, nested_fields

class UnmatchedSpriteTextureMapTests(unittest.TestCase):
    def test_identity_normalizes_path_and_case(self):
        self.assertEqual(identity("Resources\\assets", "123"), identity("resources/assets", 123))
    def test_zero_identity_rejected(self):
        self.assertIsNone(identity("resources.assets", "0"))
    def test_rect_from_texture_rect_fields(self):
        sprite = {"sprite_render_data": {"fields": {"texture_rect": {"kind": "Rect", "fields": {
            "x": 1, "y": 2, "width": 3, "height": 4
        }}}}}
        self.assertEqual(rect_values(sprite), {"x": 1, "y": 2, "width": 3, "height": 4})
    def test_rect_from_serialized_identity(self):
        sprite = {"sprite_serialized_identity": {"m_Rect": {"x": 5, "y": 6, "width": 7, "height": 8}}}
        self.assertEqual(rect_values(sprite), {"x": 5, "y": 6, "width": 7, "height": 8})
    def test_nested_fields_non_object(self):
        self.assertEqual(nested_fields(None), {})

if __name__ == "__main__":
    unittest.main()
