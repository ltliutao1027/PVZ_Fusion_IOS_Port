#!/usr/bin/env python3
"""Static contract checks for the legacy board coordinate mapper."""
from pathlib import Path

source = Path("ios-port/Assets/Scripts/Core/PVZLegacyBoardCoordinateMapper.cs").read_text(encoding="utf-8")
tests = Path("ios-port/Assets/Tests/Editor/PVZLegacyBoardCoordinateMapperTests.cs").read_text(encoding="utf-8")
assert "class PVZLegacyBoardCoordinateMapper" in source
for token in ("-5.6f", "5.6f", "1.35f", "-4.8f", "1.5f", "3.7f", "1.45f", "1.67f", "1.6f", "1.4f", "2.3f"):
    assert token in source, token
assert "SpecialBoardMode" in source and "RowCount == 6" in source
assert "NewPVZ.GridManager" in source
assert "Math.Min(column, ColumnCount - 1)" in source
assert "Math.Min(row, RowCount - 1)" in source
for name in ("ColumnMapping_UsesRecoveredOriginWidthAndUpperClamp",
             "SixRowBoard_UsesNativeOnePointFourFiveSpacing",
             "OtherRowCounts_UseNativeOnePointSixSevenSpacing",
             "SpecialBoardMode_UsesSeparateXBranches",
             "CellCenter_UsesRecoveredLegacyOffsets",
             "NonFiniteWorldCoordinates_AreRejectedExplicitly"):
    assert name in tests, name
print("Legacy board coordinate mapper static contract: PASS")
