#!/usr/bin/env python3
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
CALL_CHAIN = ROOT / "ios-port/docs/CAMERA_CONTROL_INPUT_CALL_CHAIN.json"
ANIMATOR = ROOT / "ios-port/docs/CAMERA_ANIMATOR_STATE_MACHINE.json"
INVENTORY = ROOT / "ios-port/docs/SCENE_RESOURCE_DEPENDENCY_INVENTORY.json"
CONTRACT = ROOT / "ios-port/docs/NEWPVZ_CAMERA_INPUT_INTEGRATION_CONTRACT.md"

class NewPVZCameraInputContractTests(unittest.TestCase):
    def test_camera_control_call_chain_and_fields(self):
        data = json.loads(CALL_CHAIN.read_text(encoding="utf-8"))
        camera = data["camera_control"]
        fields = {field["name"]: field["type"] for field in camera["fields"]}
        self.assertEqual(fields["anim"], "Animator")
        self.assertEqual(fields["parent"], "Transform")
        self.assertEqual(fields["cancellationTokenSource"], "CancellationTokenSource")
        self.assertEqual(camera["direct_callers"]["managed_method"], "LevelManager.LevelStart(Board)")
        self.assertEqual(camera["direct_callers"]["order"], "Selecting is called first; Idle is called later in the same async level-start state machine.")

    def test_animator_conditions_and_states(self):
        data = json.loads(ANIMATOR.read_text(encoding="utf-8"))
        self.assertEqual(data["counts"]["states"], 4)
        transitions = [state["transition"] for state in data["states"]]
        conditions = {item["condition"]["parameter"]: item["condition"]["mode_name"]
                      for item in transitions if "condition" in item}
        self.assertEqual(conditions, {"selecting": "If", "idle": "If"})
        self.assertTrue(all(item["duration"] == 0.0 for item in transitions))

    def test_scene_controller_reference_is_resolved_from_external_file_id(self):
        data = json.loads(INVENTORY.read_text(encoding="utf-8"))
        dependency = data["scene_animator_dependency"]
        controller = dependency["controller_candidate"]
        self.assertEqual(dependency["animator"]["game_object"], "Main Camera")
        self.assertEqual(controller["resolution_status"], "resolved")
        self.assertEqual(controller["serialized_file"], "sharedassets1.assets")
        self.assertEqual(controller["path_id"], 6)
        self.assertEqual(controller["name"], "Camera")
        self.assertEqual(dependency["animator"]["controller_pointer"]["file_id"], 2)
        self.assertIn("fileID=2 is one-based", controller["resolution_basis"])

    def test_contract_documents_recovered_parameter_writer_and_remaining_unknowns(self):
        text = CONTRACT.read_text(encoding="utf-8")
        self.assertIn("Selecting() writes selecting=true, idle=false", text)
        self.assertIn("Idle() writes selecting=false, idle=true", text)
        self.assertIn("ResetAnim(Board) clears both", text)
        self.assertIn("cancellation-token lifecycle", text)
        self.assertIn("pointer-to-highlight", text)
        self.assertIn("Plant placement is a separate", text)

if __name__ == "__main__":
    unittest.main()
