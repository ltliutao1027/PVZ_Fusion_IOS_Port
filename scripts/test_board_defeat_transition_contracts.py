from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "ios-port" / "Assets" / "Scripts" / "Core"
TESTS = ROOT / "ios-port" / "Assets" / "Tests" / "Editor"

board = (CORE / "PVZBoardRuntimeHost.cs").read_text(encoding="utf-8")
effects = (CORE / "PVZBoardDefeatTransitionEffects.cs").read_text(encoding="utf-8")
adapter = (CORE / "PVZBoardDefeatServiceAdapter.cs").read_text(encoding="utf-8")
board_input = (CORE / "PVZBoardInputRuntime.cs").read_text(encoding="utf-8")
level_data = (CORE / "PVZLevelDataRuntime.cs").read_text(encoding="utf-8")
audio = (CORE / "PVZBoardAudioRuntime.cs").read_text(encoding="utf-8")
menu = (CORE / "PVZBoardMenuRuntime.cs").read_text(encoding="utf-8")
lose_menu = (CORE / "PVZLoseMenuRuntime.cs").read_text(encoding="utf-8")
tests = (TESTS / "PVZBoardRuntimeHostTests.cs").read_text(encoding="utf-8")

def require(condition, message):
    if not condition:
        raise AssertionError(message)

host = board[board.index("public bool TryLoseFromZombie"):board.index("protected void OnDestroy")]
require(host.index("Status = PVZBoardStatus.Defeat") < host.index("DefeatEffects.Execute"),
        "Defeat status must be written before side effects")
ordered = [
    "ResetBoardInput", "PauseScaledTime", "DisposeHealthDisplay",
    "PauseMusic", "NotifyLevelDataOfLoss", "PopAllMenus",
    "PushLoseMenu", "BindLoseMenuToBoard", "PlayRollInSound",
]
positions = [effects.index("Invoke(" + name) for name in ordered]
require(positions == sorted(positions), "Native defeat side effects must retain recovered call order")
require("BindDefeatServiceAdapter" in board and "defeatServiceAdapter" in board,
        "Board must expose a serialized scene service adapter binding")
require(board.index("BindDefeatServiceAdapter(defeatServiceAdapter)") < board.index("if (audioRuntime != null)"),
        "Scene adapter must bind before concrete audio/menu runtimes so concrete services take precedence")
require("abstract void PushLoseMenu" in adapter and "abstract void BindLoseMenuToBoard" in adapter,
        "Scene adapter must require concrete LoseMenu operations")
evidence = (ROOT / "ios-port" / "docs" / "BOARD_LOSS_TRANSITION_NATIVE_EVIDENCE.md").read_text(encoding="utf-8")
resource_evidence = (ROOT / "ios-port" / "docs" / "BOARD_HEALTH_DISPLAY_RESOURCE_EVIDENCE.md").read_text(encoding="utf-8")
require("TypeDefIndex 14258" in resource_evidence and "disposed" in resource_evidence,
        "BoardHealthDisplay native field inventory and disposal flag evidence must be documented")
require("LaserUmbrellaPrefab" in resource_evidence and "LanternUmbrellaleafPrefab" in resource_evidence,
        "BoardHealthSlider prefab ownership must not be confused with BoardHealthDisplay")
require("ARM64 body for `Dispose` is present" in resource_evidence and "Target.Hide()" in resource_evidence and "Target.Detach()" in resource_evidence,
        "Recovered BoardHealthDisplay disposal method body and target teardown order must be documented")
health_runtime = (CORE / "PVZBoardHealthDisplayRuntime.cs").read_text(encoding="utf-8")
require("target.Hide();" in health_runtime and "target.Detach();" in health_runtime,
        "Health display disposal must hide and detach each target")
require(health_runtime.index("target.Detach();") < health_runtime.index("target.Hide();") < health_runtime.index("_targets.Clear();"),
        "Health display targets must be detached then hidden before clearing the registry")
require("_dirty.Clear();" in health_runtime and "_plantPool.Clear();" in health_runtime and "_zombiePool.Clear();" in health_runtime,
        "Health display disposal must clear dirty and both view pools")
require("owner.SetActive(false);" in health_runtime and "DestroyOwnedObject(owner);" in health_runtime,
        "Health display UI parent must be deactivated before destruction")
require("BindHealthDisplayRuntime" in board and "runtime.Dispose()" in board,
        "Board must bind the concrete HealthDisplay disposal runtime")
target_runtime = (CORE / "PVZBoardHealthDisplayTargetRuntime.cs").read_text(encoding="utf-8")
require("_health.Changed += OnSourceChanged" in target_runtime and "_health.Changed -= OnSourceChanged" in target_runtime,
        "Health target must subscribe and unsubscribe the Health Changed event")
require("_armor.Changed -= OnSourceChanged" in target_runtime and "_shield.Changed -= OnSourceChanged" in target_runtime and "_plant.Moved -= OnPlantMoved" in target_runtime,
        "Health target must detach armor, shield, and plant movement events")
require("target.Detach();" in health_runtime and "target.Hide();" in health_runtime,
        "Target teardown must detach event sources before hiding visuals")
require(health_runtime.index("target.Detach();") < health_runtime.index("target.Hide();"),
        "Health display owner must detach targets before hiding their visuals")
require("BoardHealthDisplayTarget_QueuesRefreshAndUnsubscribesOnDispose" in tests,
        "Health display target refresh queue lifecycle test is missing")
require("target.RefreshRequested += refreshHandler" in health_runtime and "pair.Key.RefreshRequested -= pair.Value" in health_runtime,
        "Health display owner must subscribe and unsubscribe target refresh callbacks")
require("TryDequeueDirty" in health_runtime,
        "Health display owner must expose a dirty target dequeue for the board update loop")
require("BoardHealthDisplayTarget_QueuesRefreshAndUnsubscribesOnDispose" in tests,
        "Concrete health target event teardown integration test is missing")
require("BoardDefeatTransition_DisposesBoundHealthDisplayRuntime" in tests,
        "Board defeat must exercise the bound HealthDisplay disposal runtime")
require(board.index("BindDefeatServiceAdapter(defeatServiceAdapter)") < board.index("BindHealthDisplayRuntime(healthDisplayRuntime)"),
        "Concrete HealthDisplay runtime must override the adapter hook")
require("NewPVZ.BoardHealthDisplay.Dispose()" in evidence,
        "BoardHealthDisplay declaring type and Dispose RVA must be documented")
require("NewPVZ.GameLevel.LevelData.OnBoardLose(Board)" in evidence,
        "LevelData loss callback declaration must be documented")
require("Board.boardInput" in evidence and "UIManager" in evidence and "LoseMenu" in evidence,
        "Recovered Board input and menu ownership must be documented")
require("BoardInput.ChangeInputType(PVZBoardInputType.None, null)" in effects,
        "Default defeat transition must reset the Board input to None")
require("Planting_zombie = 2" in board_input and "FusionShortcut = 6" in board_input,
        "Recovered Board input enum values must be represented")
require("ChangeInputType" in board_input and "CurrentInputType" in board_input,
        "Board input runtime state transition is missing")
require("DefaultDefeatEffects_ResetBoardInputToNone" in tests,
        "Board input reset integration test is missing")
require("CreateUnityDefaults" in effects and "Time.timeScale = 0f" in effects,
        "Default defeat effects must pause Unity scaled time")
require("NotifyLevelDataOfLoss = delegate" in effects and "board.LevelData.OnBoardLose(board)" in effects,
        "Default defeat effects must dispatch the LevelData loss callback")
require("virtual void OnBoardLose(PVZBoardRuntimeHost board)" in level_data,
        "LevelData runtime must preserve virtual callback dispatch")
require("PVZBoardAudioRuntime" in board and "audioRuntime.PauseMusic()" in board and "audioRuntime.PlayRollInSound()" in board,
        "Board must optionally bind the concrete audio runtime")
require("PlayOneShot(rollInClip, 0.5f)" in audio and "musicSource.Pause()" in audio,
        "Audio runtime must implement pause and native RollIn volume")
require("menuRuntime.PopAll()" in board and "menuRuntime.TryPushLoseMenu()" in board and "menuRuntime.BindCurrentLoseMenu(this)" in board,
        "Board must bind concrete menu stack operations in native order")
require("Stack<PVZBaseMenuRuntime>" in menu and "Instantiate(loseMenuPrefab, canvas, false)" in menu,
        "Menu runtime must own instantiated menu objects under its Canvas")
require("public void PopAll()" in menu and "public bool TryPushLoseMenu()" in menu,
        "Menu runtime must implement PopAll and LoseMenu Push")
require("public bool BindBoard(PVZBoardRuntimeHost board)" in lose_menu,
        "LoseMenu runtime must expose Board binding")
require("BoardMenuRuntime_PushesBindsAndPopsLoseMenu" in tests and "BoardMenuRuntime_RejectsMissingPrefabWithoutCreatingFakeMenu" in tests,
        "Menu runtime integration and missing-prefab regression tests are required")
require("BoardAudioRuntime_RejectsMissingAudioReferences" in tests,
        "Audio runtime missing-reference regression test is missing")
require("DefaultDefeatEffects_DispatchLevelDataLossCallback" in tests,
        "LevelData loss callback integration regression test is missing")
require("DefaultDefeatEffects_PauseUnityScaledTime" in tests,
        "Unity time-scale integration regression test is missing")
require("AlreadyDefeatedBoard_DoesNotRepeatDefeatSideEffects" in tests,
        "Already-defeated Board must not replay transition effects")
require("InGame_ExecutesDefeatSideEffectsInRecoveredNativeOrder" in tests,
        "Ordered side-effect regression test is missing")
print("Board defeat transition ordering contracts passed.")
