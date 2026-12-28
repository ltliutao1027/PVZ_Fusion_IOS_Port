#!/usr/bin/env python3
"""Regression checks for the evidence-backed GridManager field analysis."""
import json
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "docs/evidence/unity-scene-evidence-manifest.json"
ANALYSIS = ROOT / "docs/evidence/gridmanager-il2cpp-field-analysis.json"


class GridManagerEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        cls.analysis = json.loads(ANALYSIS.read_text(encoding="utf-8"))
        component = next(
            item for item in cls.manifest["scenes"]["level1"]["mono_behaviours"]
            if item["script"] == "GridManager"
        )
        cls.raw = bytes.fromhex(component["raw_hex"])

    def test_source_identity_and_raw_payload_are_preserved(self):
        source = self.analysis["source"]
        self.assertEqual(source["scene"], "level1")
        self.assertEqual(source["mono_behaviour_path_id"], 24)
        self.assertEqual(source["script_path_id"], 3994)
        self.assertEqual(source["raw_payload_bytes"], 196)
        self.assertEqual(len(self.raw), 196)

    def test_ten_by_five_dimensions_are_supported_by_two_evidence_paths(self):
        # Raw Unity payload little-endian words at 0x50 and 0x54.
        self.assertEqual(struct.unpack_from("<II", self.raw, 0x50), (10, 5))
        dimension = next(
            item for item in self.analysis["native_layout_observations"]
            if item["native_offset"] == "0x5c"
        )
        self.assertIn("0x000000050000000A", dimension["operation"])
        self.assertEqual(dimension["confidence"], "high")
        # Keep the mapping caveat: IL2CPP object offsets are not payload offsets.
        self.assertTrue(any(
            "must not be copied directly" in note
            for note in self.analysis["limitations"]
        ))

    def test_grid_scalar_candidates_match_raw_little_endian_values(self):
        self.assertAlmostEqual(struct.unpack_from("<f", self.raw, 0x58)[0], 1.0)
        self.assertAlmostEqual(struct.unpack_from("<f", self.raw, 0x5c)[0], 1.2, places=6)
        self.assertEqual(struct.unpack_from("<I", self.raw, 0x60)[0], 4)

    def test_grid_api_surface_is_recorded(self):
        methods = set(self.analysis["methods_confirmed"])
        self.assertTrue({
            "GetColumnFromX", "GetRowFromY", "GetPositionFromGrid",
            "GetGridFromPosition", "TryGetGridFromScreenPoint",
            "SetTerrain", "ClearTerrain", "RefreshGridView"
        }.issubset(methods))

    def test_unknown_field_names_are_not_fabricated(self):
        limitations = " ".join(self.analysis["limitations"])
        self.assertIn("No exact managed field names", limitations)
        grid = next(\n            item for item in self.manifest["scenes"]["level1"]["mono_behaviours"]\n            if item["script"] == "GridManager"\n        )\n        self.assertEqual(grid["read_status"], "read_check_disabled")\n        self.assertIn("read_check_disabled", limitations)


if __name__ == "__main__":
    unittest.main()
