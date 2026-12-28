from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "ios-port/Assets/Editor/IOSPortSceneEvidenceValidator.cs"
GENERATOR = ROOT / "ios-port/Assets/Editor/IOSPortSceneShellGenerator.cs"


class IOSSceneEvidenceValidatorContracts(unittest.TestCase):
    def test_validator_checks_both_scene_paths_and_build_order(self):
        source = VALIDATOR.read_text(encoding="utf-8")
        self.assertIn('private const string MainPath = "Assets/Scenes/Main.unity";', source)
        self.assertIn('private const string BoardPath = "Assets/ANewPVZ/NewPVZ.unity";', source)
        self.assertIn("ValidateBuildSettings(issues)", source)
        self.assertIn("OpenSceneMode.Single", source)
        self.assertIn("RestoreSceneManagerSetup(setup)", source)

    def test_validator_checks_recovered_hierarchy_and_components(self):
        source = VALIDATOR.read_text(encoding="utf-8")
        for token in (
            '"EventSystem"', '"Prelude"', '"Main Camera"', '"ScreenShine"',
            '"BlackMask"', '"CanvasUp"', '"Camera"', '"GameAPP"',
            "StandaloneInputModule", "PVZBoardRuntimeHost", "Animator",
            "UniversalAdditionalCameraData", "CanvasGroup",
            "new Vector3(5f, -2.5f, -10f)",
            "ValidateGridConfiguration(board, issues)",
            "new Vector2Int(10, 5)",
            'RequireFloat(serialized, "columnWidth", 1f',
            'RequireFloat(serialized, "rowWidth", 1.2f',
            "PVZBoardToolInputDispatcher",
            "PVZGloveInputRuntime",
            "RequireRootNames(scene, issues, \"EventSystem\", \"Prelude\"",
            "ParticleSystemRenderer",
            "ScreenShine local position differs from serialized evidence.",
            "BlackMask local scale differs from serialized evidence.",
            "RequireComponent<Rigidbody2D>(mainApp, \"GameAPP\"",
            "Unexpected scene root:",
            'RequireSerializedReference(toolInput, "board", board',
            'RequireSerializedReference(gloveInput, "worldCamera"'
        ):
            with self.subTest(token=token):
                self.assertIn(token, source)

    def test_generator_keeps_unknown_original_scripts_unfabricated(self):
        source = GENERATOR.read_text(encoding="utf-8")
        self.assertIn("PVZBoardRuntimeHost", source)
        self.assertIn("Unknown game scripts and unresolved", source)
        self.assertIn("new EditorBuildSettingsScene(MainPath, true)", source)
        self.assertIn("new EditorBuildSettingsScene(BoardPath, true)", source)


if __name__ == "__main__":
    unittest.main()
