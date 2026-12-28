#!/usr/bin/env python3
import unittest
from export_unity_scene_serialized_objects import (
    external_reference_for_file_id, external_reference_rows, pointer, primitive, raw_payload_fields
)


class SerializedSceneObjectExportTests(unittest.TestCase):
    def test_pointer_from_unity_style_fields(self):
        class PPtr:
            __slots__ = ("m_FileID", "m_PathID")
            def __init__(self):
                self.m_FileID = 2
                self.m_PathID = 1234
        self.assertEqual(pointer(PPtr()), {"file_id": 2, "path_id": 1234})

    def test_pointer_from_dict(self):
        self.assertEqual(pointer({"m_FileID": 0, "m_PathID": 9}),
                         {"file_id": 0, "path_id": 9})

    def test_external_reference_rows_preserve_file_id_order(self):
        rows = external_reference_rows([
            {"name": "sharedassets0.assets", "guid": "abc", "type": 0},
            {"name": "sharedassets1.assets", "guid": "def", "type": 0},
        ])
        self.assertEqual([row["file_id"] for row in rows], [1, 2])
        self.assertEqual(external_reference_for_file_id(2, rows)["name"], "sharedassets1.assets")

    def test_external_reference_mapping_rejects_invalid_indices(self):
        rows = external_reference_rows([{"path": "resources.assets"}])
        self.assertIsNone(external_reference_for_file_id(0, rows))
        self.assertIsNone(external_reference_for_file_id(2, rows))

    def test_raw_payload_fields_preserve_exact_bytes(self):
        class RawObject:
            def get_raw_data(self):
                return b"\\x01\\x02\\xFE"
        self.assertEqual(raw_payload_fields(RawObject()), {
            "raw_size_bytes": 3, "raw_hex": "0102fe"
        })

    def test_primitive_preserves_pointer_marker(self):
        self.assertEqual(primitive({"ref": {"m_FileID": 1, "m_PathID": 7}}),
                         {"ref": {"kind": "PPtr", "file_id": 1, "path_id": 7}})

    def test_primitive_bounds_large_lists(self):
        value = primitive(list(range(130)))
        self.assertEqual(len(value), 121)
        self.assertEqual(value[-1], {"__truncated_items__": 10})

    def test_primitive_bounds_depth(self):
        value = primitive({"a": {"b": {"c": {"d": {"e": {"f": 1}}}}}})
        self.assertEqual(value["a"]["b"]["c"]["d"]["e"]["kind"], "truncated")


if __name__ == "__main__":
    unittest.main()
