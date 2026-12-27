#!/usr/bin/env python3
import unittest
from extract_unity_camera_animator_state_machine import ptr, plain, seq

class CameraAnimatorStateMachineTests(unittest.TestCase):
    def test_pointer_fields(self):
        self.assertEqual(ptr({"m_FileID": 2, "m_PathID": 6}),
                         {"file_id": 2, "path_id": 6})

    def test_null_pointer_is_preserved_for_explicit_null_handling(self):
        self.assertEqual(ptr({"m_FileID": 0, "m_PathID": 0}),
                         {"file_id": 0, "path_id": 0})

    def test_transition_condition_values_are_preserved(self):
        value = {"m_Conditions": [{"m_ConditionMode": 1, "m_EventTreshold": 0.5,
                                   "m_ConditionEvent": "selecting"}],
                 "m_HasExitTime": True, "m_ExitTime": 0.75,
                 "m_TransitionDuration": 0.12, "m_HasFixedDuration": True}
        out = plain(value)
        self.assertEqual(out["m_Conditions"]["0"]["m_ConditionEvent"], "selecting")
        self.assertEqual(out["m_ExitTime"], 0.75)
        self.assertTrue(out["m_HasExitTime"])
        self.assertEqual(out["m_TransitionDuration"], 0.12)

    def test_sequence_is_bounded_and_safe(self):
        self.assertEqual(seq(None), [])
        self.assertEqual(len(plain(list(range(510)))), 501)
        self.assertEqual(plain(list(range(510)))["__truncated_items__"], 10)

if __name__ == "__main__":
    unittest.main()
