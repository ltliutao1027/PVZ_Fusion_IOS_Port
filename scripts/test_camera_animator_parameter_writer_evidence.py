#!/usr/bin/env python3
"""Contract tests for recovered Camera Animator bool parameter writers."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "ios-port/docs/CAMERA_ANIMATOR_PARAMETER_WRITER_EVIDENCE.json"

class CameraAnimatorParameterWriterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(EVIDENCE.read_text(encoding="utf-8"))

    def test_unity_set_bool_api_is_resolved(self):
        api = self.data["unity_api"]
        self.assertEqual(api["method"], "UnityEngine.Animator.SetBool(string name, bool value)")
        self.assertEqual(api["rva"], "0x494794C")
        self.assertTrue(api["declaration_confirmed_in_dump"])

    def test_selecting_and_idle_write_opposite_parameter_values(self):
        methods = self.data["methods"]
        selecting = methods["selecting_move_next"]["writes"]
        idle = methods["idle_move_next"]["writes"]
        self.assertEqual([(x["parameter"], x["value"]) for x in selecting], [("selecting", True), ("idle", False)])
        self.assertEqual([(x["parameter"], x["value"]) for x in idle], [("selecting", False), ("idle", True)])
        self.assertEqual(selecting[0]["string_cache_slot"], idle[0]["string_cache_slot"])
        self.assertEqual(selecting[1]["string_cache_slot"], idle[1]["string_cache_slot"])

    def test_reset_anim_clears_both_parameters(self):
        writes = self.data["methods"]["reset_anim"]["writes"]
        self.assertEqual({x["parameter"]: x["value"] for x in writes}, {"selecting": False, "idle": False})
        self.assertEqual(self.data["methods"]["reset_anim"]["rva"], "0x3F09410")

    def test_level_start_await_order_is_preserved(self):
        caller = self.data["caller_order"]
        self.assertEqual(caller["selecting_callsite"], "0x3F461B4")
        self.assertEqual(caller["idle_callsite"], "0x3F469C8")
        self.assertIn("first", caller["order"])

    def test_camera_local_position_curve_candidate_is_evidence_backed(self):
        inventory = json.loads((ROOT / "ios-port/docs/CAMERA_ANIMATION_BINDING_INVENTORY.json").read_text(encoding="utf-8"))
        candidate = inventory["curve_property_candidate"]
        self.assertEqual(candidate["property"], "Transform.localPosition (x, y, z)")
        self.assertEqual(candidate["mapping_candidate"], {"curve_index_0": "localPosition.x", "curve_index_1": "localPosition.y", "curve_index_2": "localPosition.z"})
        self.assertIn("not yet Unity Editor verified", candidate["confidence"])
        self.assertTrue(any("serialized level1 Camera/Main Camera local position" in item for item in candidate["basis"]))

    def test_android_rvas_are_not_ios_addresses(self):
        self.assertIn("not iOS addresses", self.data["source"]["note"])

    def test_selecting_and_idle_wait_one_second_with_linked_token(self):
        timing = self.data["async_timing"]
        self.assertEqual(timing["api"]["rva"], "0x4500654")
        for method in ("selecting", "idle"):
            delay = timing[method]["delay_arguments"]
            self.assertEqual(delay["millisecondsDelay"], 1000)
            self.assertFalse(delay["ignoreTimeScale"])
            self.assertEqual(delay["playerLoopTiming_raw"], 8)
            self.assertEqual(delay["cancellationToken"], "CameraControl.cancellationTokenSource.Token")
            self.assertFalse(delay["cancelImmediately"])

    def test_reset_anim_replaces_linked_cancellation_source(self):
        lifecycle = self.data["methods"]["reset_anim"]["cancellation_lifecycle"]
        self.assertEqual(lifecycle["old_source_cancel"]["rva"], "0x3ED0E10")
        self.assertEqual(lifecycle["old_source_dispose"]["rva"], "0x3ED1204")
        self.assertEqual(lifecycle["board_destroy_token"]["rva"], "0x44FED30")
        self.assertEqual(lifecycle["linked_source_create"]["rva"], "0x3ED1F54")
        self.assertEqual(lifecycle["new_source_stored_field_offset"], "0x30")

if __name__ == "__main__":
    unittest.main()
