from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "ios-port" / "Assets" / "Scripts" / "Core"
TESTS = ROOT / "ios-port" / "Assets" / "Tests" / "Editor"

host = (CORE / "PVZGameEntityRuntimeHost.cs").read_text(encoding="utf-8")
board = (CORE / "PVZBoardRuntimeHost.cs").read_text(encoding="utf-8")
movement = (CORE / "PVZMovementComponentRuntime.cs").read_text(encoding="utf-8")
boundary_tests = (TESTS / "PVZMovementBoundaryPolicyTests.cs").read_text(encoding="utf-8")

def require(condition, message):
    if not condition:
        raise AssertionError(message)

projection = host[host.index("public bool TryProcessRawGridPosition"):host.index("public bool TryUpdateGridPosition")]
require("TryGetRawGridFromPosition" in projection, "Movement policy must consume raw signed grid coordinates")
require(projection.index("TheColumn = grid.x") < projection.index("TheRow = grid.y"), "Column must publish before row")
require("RowUpdateSuppressedPredicate == null || !RowUpdateSuppressedPredicate(this)" in projection,
        "Row must update by default and be suppressed only by the recovered type guard adapter")
require("if (grid.x < 0)" in projection and "Board.TryLoseFromZombie(zombie)" in projection,
        "Negative-column zombie policy must call Board.TryLoseFromZombie")
require("NotifyRemoved();" in projection, "Rejected left-boundary policy must remove the entity")
require("if (grid.x > rightBoundary)" in projection, "Right boundary must use strict greater-than")
require("HasNullBoardRightBoundaryFallback" in projection, "Null-Board fallback must be explicit")

require(movement.count("TryProcessRawGridPosition(_rigidbody.position)") >= 2,
        "Direct Move and fixed-step synchronization must both process raw grid positions")
require("zombie.Team != PVZEntityTeam.AI" in board and "!zombie.IsThreat" in board,
        "Board loss policy must retain threat and AI-team guards")
require("Status == PVZBoardStatus.Defeat" in board and "Status = PVZBoardStatus.Defeat" in board,
        "Board must preserve already-defeated handling and InGame-to-Defeat transition")

for case in (
    "RawProjection_UpdatesColumnAndPredicateControlledRow",
    "RawProjection_UpdatesRowWhenPredicateAllows",
    "RawProjection_UpdatesRowByDefaultWhenNoTypeGuardIsInjected",
    "NegativeColumn_RemovesNonZombieEntity",
    "NegativeColumnThreatZombie_WhenNotThreatening_IsRemoved",
    "NegativeColumnThreatZombie_WhenBoardExiting_IsRemovedWithoutDefeat",
    "NegativeColumnThreatZombie_WhenBoardAlreadyDefeated_IsPreserved",
    "NegativeColumnThreatAiZombie_TransitionsBoardToDefeat",
    "RightBoundary_IsInclusiveAndRemovesOnlyAboveBoundary",
    "NullBoard_RequiresExplicitFallbackBoundary",
):
    require(case in boundary_tests, "Missing boundary regression case: " + case)

print("Movement/Board boundary policy source contracts passed.")
