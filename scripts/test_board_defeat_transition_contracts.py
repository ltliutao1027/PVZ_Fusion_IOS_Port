from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "ios-port" / "Assets" / "Scripts" / "Core"
TESTS = ROOT / "ios-port" / "Assets" / "Tests" / "Editor"

board = (CORE / "PVZBoardRuntimeHost.cs").read_text(encoding="utf-8")
effects = (CORE / "PVZBoardDefeatTransitionEffects.cs").read_text(encoding="utf-8")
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
require("CreateUnityDefaults" in effects and "Time.timeScale = 0f" in effects,
        "Default defeat effects must pause Unity scaled time")
require("DefaultDefeatEffects_PauseUnityScaledTime" in tests,
        "Unity time-scale integration regression test is missing")
require("AlreadyDefeatedBoard_DoesNotRepeatDefeatSideEffects" in tests,
        "Already-defeated Board must not replay transition effects")
require("InGame_ExecutesDefeatSideEffectsInRecoveredNativeOrder" in tests,
        "Ordered side-effect regression test is missing")
print("Board defeat transition ordering contracts passed.")
