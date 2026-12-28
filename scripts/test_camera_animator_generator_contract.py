from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "ios-port/Assets/Editor/IOSPortCameraAnimatorGenerator.cs"
EVIDENCE = ROOT / "ios-port/docs/CAMERA_ANIMATOR_STATE_MACHINE.json"


class CameraAnimatorGeneratorContracts(unittest.TestCase):
    def test_generator_recreates_recovered_four_state_graph(self):
        source = GENERATOR.read_text(encoding="utf-8")
        for token in (
            'controller.AddParameter("selecting", AnimatorControllerParameterType.Bool)',
            'controller.AddParameter("idle", AnimatorControllerParameterType.Bool)',
            'machine.AddState("idle")',
            'machine.AddState("selecting")',
            'machine.AddState("idleToSelecting")',
            'machine.AddState("selectingToIdle")',
            'idleState.AddTransition(idleToSelectingState)',
            'selectingState.AddTransition(selectingToIdleState)',
            'idleToSelectingState.AddTransition(selectingState)',
            'selectingToIdleState.AddTransition(idleState)',
            'idleToTransition.AddCondition(AnimatorConditionMode.If, 0f, "selecting")',
            'selectingToTransition.AddCondition(AnimatorConditionMode.If, 0f, "idle")',
            'enteringSelecting.exitTime = 1f',
            'returningIdle.exitTime = 1f',
            'machine.defaultState = idleState',
        ):
            with self.subTest(token=token):
                self.assertIn(token, source)

    def test_generator_marks_curve_binding_as_candidate_and_assigns_board_camera(self):
        source = GENERATOR.read_text(encoding="utf-8")
        self.assertIn('"m_LocalPosition.x"', source)
        self.assertIn('"m_LocalPosition.y"', source)
        self.assertIn('"m_LocalPosition.z"', source)
        self.assertIn("pending Unity sampling", source)
        self.assertIn("animator.runtimeAnimatorController = controller", source)
        self.assertIn('private const string BoardScenePath = "Assets/ANewPVZ/NewPVZ.unity";', source)


    def test_generator_preserves_recovered_camera_clip_timing_and_positions(self):
        source = GENERATOR.read_text(encoding="utf-8")
        for token in (
            'new Vector3(5f, -2.5f, -10f), true',
            'new Vector3(9f, -2.5f, -10f), true',
            'SetVectorCurves(clip, value, value, 0f, 0.5f)',
            'SetVectorCurves(clip, from, to, 0f, 1f)',
            'SetLoop(clip, false)',
            'clip.frameRate = 60f',
            'idleToTransition.hasExitTime = false',
            'selectingToTransition.hasExitTime = false',
            'idleToTransition.duration = 0f',
            'selectingToTransition.duration = 0f',
        ):
            with self.subTest(token=token):
                self.assertIn(token, source)


    def test_serialized_camera_evidence_matches_generator_transition_semantics(self):
        import json
        evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        states = {state["name"].split(".")[-1]: state for state in evidence["states"]}
        self.assertEqual(evidence["counts"]["states"], 4)
        self.assertEqual(evidence["counts"]["transitions"], 4)
        self.assertEqual(states["idle"]["transition"]["condition"]["parameter"], "selecting")
        self.assertFalse(states["idle"]["transition"]["has_exit_time"])
        self.assertEqual(states["selecting"]["transition"]["condition"]["parameter"], "idle")
        self.assertFalse(states["selecting"]["transition"]["has_exit_time"])
        self.assertTrue(states["idleToSelecting"]["transition"]["has_exit_time"])
        self.assertEqual(states["idleToSelecting"]["transition"]["exit_time"], 1.0)
        self.assertTrue(states["selectingToIdle"]["transition"]["has_exit_time"])
        self.assertEqual(states["selectingToIdle"]["transition"]["exit_time"], 1.0)
        for state in states.values():
            self.assertEqual(state["transition"]["duration"], 0.0)

    def test_generator_clip_constants_match_binding_inventory(self):
        import json
        import re

        inventory_path = ROOT / "ios-port/docs/CAMERA_ANIMATION_BINDING_INVENTORY.json"
        inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
        source = GENERATOR.read_text(encoding="utf-8")
        clips = {clip["name"]: clip for clip in inventory["clips"]}

        self.assertEqual(inventory["summary"]["expected_clips"], 4)
        self.assertEqual(inventory["summary"]["found_clips"], 4)
        self.assertEqual(inventory["summary"]["missing_clips"], 0)
        self.assertEqual(
            inventory["curve_property_candidate"]["property"],
            "Transform.localPosition (x, y, z)",
        )
        self.assertIn("not yet Unity Editor verified", inventory["curve_property_candidate"]["confidence"])

        constant_specs = {
            "idle": ("5f, -2.5f, -10f", True),
            "selecting": ("9f, -2.5f, -10f", True),
        }
        for name, (vector, loop) in constant_specs.items():
            clip = clips[name]
            self.assertEqual(clip["state_duration_seconds"], 0.5)
            self.assertEqual(clip["loop"], loop)
            pattern = rf'CreateConstantClip\\("{name}", new Vector3\\({re.escape(vector)}\\), {str(loop).lower()}\\)'
            with self.subTest(clip=name):
                self.assertRegex(source, pattern)

        transition_specs = {
            "idleToSelecting": ("5f, -2.5f, -10f", "9f, -2.5f, -10f"),
            "selectingToIdle": ("9f, -2.5f, -10f", "5f, -2.5f, -10f"),
        }
        for name, (from_vector, to_vector) in transition_specs.items():
            clip = clips[name]
            self.assertEqual(clip["state_duration_seconds"], 1)
            self.assertFalse(clip["loop"])
            pattern = (
                rf'CreateTransitionClip\\("{name}",\\s*'
                rf'new Vector3\\({re.escape(from_vector)}\\),\\s*'
                rf'new Vector3\\({re.escape(to_vector)}\\)\\)'
            )
            with self.subTest(clip=name):
                self.assertRegex(source, pattern)

    def test_state_machine_evidence_mentions_expected_states_and_parameters(self):
        source = EVIDENCE.read_text(encoding="utf-8")
        for token in ('"idle"', '"selecting"', '"idleToSelecting"', '"selectingToIdle"', '"selecting"', '"idle"'):
            with self.subTest(token=token):
                self.assertIn(token, source)


if __name__ == "__main__":
    unittest.main()
