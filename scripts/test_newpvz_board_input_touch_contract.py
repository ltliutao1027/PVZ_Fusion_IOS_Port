#!/usr/bin/env python3
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "ios-port/Assets/Scripts/Core/PVZBoardInputRuntime.cs"
GRID_DOC = ROOT / "ios-port/docs/GRID_SPATIAL_LAYOUT_ADAPTER.md"
PLANT_DOC = ROOT / "ios-port/docs/NEWPVZ_GRID_AND_PLANT_RUNTIME.md"
PLACEMENT_EVIDENCE = ROOT / "ios-port/docs/NEWPVZ_PLANT_PLACEMENT_INPUT_NATIVE_EVIDENCE.md"
CONTRACT = ROOT / "ios-port/docs/NEWPVZ_BOARD_INPUT_TOUCH_DISPATCH_CONTRACT.md"
SCENE_GENERATOR = ROOT / "ios-port/Assets/Editor/IOSPortSceneShellGenerator.cs"
BOARD_HOST = ROOT / "ios-port/Assets/Scripts/Core/PVZBoardRuntimeHost.cs"
ENTITY_HOST = ROOT / "ios-port/Assets/Scripts/Core/PVZGameEntityRuntimeHost.cs"
DISPATCHER = ROOT / "ios-port/Assets/Scripts/Core/PVZBoardToolInputDispatcher.cs"
GLOVE = ROOT / "ios-port/Assets/Scripts/Core/PVZGloveInputRuntime.cs"
PLANT_HOST = ROOT / "ios-port/Assets/Scripts/Core/PVZPlantEntityRuntimeHost.cs"
PLACEMENT_RULES = ROOT / "ios-port/Assets/Scripts/Core/PVZPlantPlacementRules.cs"

class NewPVZBoardInputTouchContractTests(unittest.TestCase):
    def test_port_runtime_does_not_claim_unimplemented_modes(self):
        source = RUNTIME.read_text(encoding="utf-8")
        self.assertIn("Planting = 1", source)
        self.assertIn("FusionShortcut = 6", source)
        self.assertIn("CurrentContext", source)
        self.assertIn("System.Enum.IsDefined", source)
        for mode in ("Planting = 1", "Planting_zombie = 2", "Shovel = 3",
                     "Glove = 4", "Fertilizer = 5", "FusionShortcut = 6"):
            self.assertIn(mode, source)

    def test_shared_tool_dispatcher_preserves_native_target_gates(self):
        source = DISPATCHER.read_text(encoding="utf-8")
        for token in ("IsPointerOverBlockingUI", "RaycastAll", "hit.layer == 5",
                      "TryGetGridFromScreenPoint", "TargetResolver",
                      "TryGetPlantAtCell", "plant.Board == board",
                      "plant.IsDead", "plant.IsRemoved", "CanFertilize",
                      "plant.HasHealthComponent", "CurrentHealth > 0f",
                      "FertilizerUse", "NotifyDeath",
                      "PVZBoardInputType.Shovel", "PVZBoardInputType.Fertilizer"):
            self.assertIn(token, source)
        board = BOARD_HOST.read_text(encoding="utf-8")
        entity = ENTITY_HOST.read_text(encoding="utf-8")
        for token in ("RegisterPlantRuntime", "UnregisterPlantRuntime", "TryGetPlantAtCell"):
            self.assertIn(token, board)
        self.assertIn("_board.RegisterPlantRuntime(plant)", entity)
        self.assertIn("_board.UnregisterPlantRuntime(plant)", entity)

    def test_glove_is_a_distinct_grab_preview_commit_state_machine(self):
        source = GLOVE.read_text(encoding="utf-8")
        for token in ("GloveState", "Idle", "HoldingPlant", "PlacementReady",
                      "TryGrabPlant", "CanResolvePlantMove", "CreatePlacementPreview",
                      "UpdatePlacementPreview", "CommitPlantMove",
                      "HandlePointerMove", "TryCommitPlacement", "HandleCancel",
                      "IsPointerOverBlockingUI", "RaycastAll", "hit.layer == 5",
                      "TryGetGridFromScreenPoint", "TryGetPlantAtCell",
                      "SetBeingGrabbed", "ExitInputModeIfOwned", "CurrentContext", "PVZBoardInputType.Glove"):
            self.assertIn(token, source)
        plant = PLANT_HOST.read_text(encoding="utf-8")
        self.assertIn("public bool SetBeingGrabbed(bool value)", plant)
        scene = SCENE_GENERATOR.read_text(encoding="utf-8")
        self.assertIn("AddComponent<PVZGloveInputRuntime>()", scene)
        self.assertIn("gloveInput.WorldCamera = camera", scene)
        self.assertIn("boardRuntime.SetRuntimeState(PVZBoardStatus.InGame, false)", scene)
        board = BOARD_HOST.read_text(encoding="utf-8")
        for token in ("TryResolvePlantMove", "TryMovePlantToGrid", "(destination.x == plant.TheColumn && destination.y == plant.TheRow)",
                      "plant.IsBeingGrabbed", "plant.IsOffGround", "Status != PVZBoardStatus.InGame", "GridLayout.GetCellCenter",
                      "plant.NotifyMoved"):
            self.assertIn(token, board)
        self.assertIn("UpdateDefaultPlacementPreview", source)
        self.assertIn("board.TryMovePlantToGrid(GrabbedPlant, PreviewGrid)", source)
        self.assertIn("(grid.x == GrabbedPlant.TheColumn && grid.y == GrabbedPlant.TheRow)", source)
        self.assertIn("board.BoardInput.CurrentContext == this", source)

    def test_native_scalar_plant_placement_rules_are_ported(self):
        source = PLACEMENT_RULES.read_text(encoding="utf-8")
        for token in ("GetColumnSpan", "plantType == 47 ? 2 : 1",
                      "PlaceLayer.LilyPad", "PlaceLayer.Water",
                      "PlaceLayer.Pumpkin", "PlaceLayer.Pot",
                      "PlaceLayer.Fly", "IsMushroom",
                      "case 8:", "case 9:", "case 10:", "case 12:",
                      "case 13:", "case 14:", "case 15:",
                      "case 24:", "case 31:", "case 42:", "default:",
                      "GraveBuster (11) is explicitly excluded.",
                      "OccupiesCell", "MatchesLayerOccupant",
                      "MatchesNormalPlantOccupant", "GetFirstSupportLayer",
                      "GetSecondSupportLayer"):
            self.assertIn(token, source)

    def test_native_input_path_separates_hover_and_placement(self):
        grid_source = GRID_DOC.read_text(encoding="utf-8")
        plant_source = PLANT_DOC.read_text(encoding="utf-8")
        self.assertIn("pointer-to-highlight", grid_source)
        for phrase in ("Input_Planting.MouseLeftDown", "PlacementPreview.GetPlacementGrid"):
            self.assertIn(phrase, grid_source)
        for phrase in ("EntityManager.CreatePlant", "OnPointerDown"):
            self.assertIn(phrase, grid_source + plant_source)

    def test_preview_native_evidence_preserves_ui_and_context_gates(self):
        source = PLACEMENT_EVIDENCE.read_text(encoding="utf-8")
        for phrase in ("CanPick()", "CanPlantOn(Grid)", "IsPointerOverUI",
                       "EventSystem.RaycastAll", "layer index 5",
                       "TryResolvePlantMove", "TryResolvePlantPlacement",
                       "worldCamera", "cached plane"):
            self.assertIn(phrase, source)

    def test_touch_contract_preserves_independent_modes_and_plane_uncertainty(self):
        source = CONTRACT.read_text(encoding="utf-8")
        for phrase in ("Planting_zombie", "FusionShortcut", "Shovel", "Glove",
                       "Fertilizer", "cached board plane", "remain unimplemented", "partial Shovel/Fertilizer"):
            self.assertIn(phrase, source)

if __name__ == "__main__":
    unittest.main()
