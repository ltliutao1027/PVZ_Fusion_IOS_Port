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

    def test_state_machine_evidence_mentions_expected_states_and_parameters(self):
        source = EVIDENCE.read_text(encoding="utf-8")
        for token in ('"idle"', '"selecting"', '"idleToSelecting"', '"selectingToIdle"', '"selecting"', '"idle"'):
            with self.subTest(token=token):
                self.assertIn(token, source)


if __name__ == "__main__":
    unittest.main()
