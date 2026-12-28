#!/usr/bin/env python3
"""Behavior tests for bounded Unity Texture2D stream range validation."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from unity_texture_stream_ranges import classify_stream_range


class TextureStreamRangeTests(unittest.TestCase):
    def test_valid_range_including_exact_end(self):
        self.assertEqual(classify_stream_range(0, 1, 1), "valid_range")
        self.assertEqual(classify_stream_range(8, 2, 10), "valid_range")
        self.assertEqual(classify_stream_range(10, 1, 10), "out_of_bounds")

    def test_rejects_negative_and_zero_values(self):
        self.assertEqual(classify_stream_range(-1, 1, 10), "invalid_negative_offset")
        self.assertEqual(classify_stream_range(0, -1, 10), "invalid_negative_size")
        self.assertEqual(classify_stream_range(0, 0, 10), "zero_size")

    def test_rejects_ranges_beyond_container(self):
        self.assertEqual(classify_stream_range(11, 1, 10), "out_of_bounds")
        self.assertEqual(classify_stream_range(9, 2, 10), "out_of_bounds")
        self.assertEqual(classify_stream_range(0, 11, 10), "out_of_bounds")

    def test_unknown_and_invalid_container_lengths_are_distinct(self):
        self.assertEqual(classify_stream_range(2, 3, None), "unknown_length")
        self.assertEqual(classify_stream_range(2, 3, -1), "invalid_container_size")

    def test_rejects_non_integer_inputs(self):
        self.assertEqual(classify_stream_range("0", 1, 10), "invalid_offset_type")
        self.assertEqual(classify_stream_range(0, 1.5, 10), "invalid_size_type")
        self.assertEqual(classify_stream_range(True, 1, 10), "invalid_offset_type")


if __name__ == "__main__":
    unittest.main()
