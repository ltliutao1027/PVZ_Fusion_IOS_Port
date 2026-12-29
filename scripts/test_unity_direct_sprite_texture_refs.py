import unittest
from scripts.analyze_unity_direct_sprite_texture_refs import identity


class DirectSpriteTextureIdentityTests(unittest.TestCase):
    def test_exact_local_identity_normalizes_slashes_and_case(self):
        self.assertEqual(identity("Resources\\assets", 328), ("resources/assets", "328"))

    def test_null_path_id_is_rejected(self):
        self.assertIsNone(identity("resources.assets", 0))
        self.assertIsNone(identity("resources.assets", None))

    def test_collection_and_path_id_both_participate(self):
        self.assertNotEqual(
            identity("resources.assets", 328),
            identity("sharedassets0.assets", 328),
        )


if __name__ == "__main__":
    unittest.main()
