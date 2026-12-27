#!/usr/bin/env python3
"""Static checks for NewPVZ GridManager world-space parity."""
from pathlib import Path

source = Path("ios-port/Assets/Scripts/Core/PVZGridSpatialLayout.cs").read_text(encoding="utf-8")
tests = Path("ios-port/Assets/Tests/Editor/PVZGridSpatialLayoutTests.cs").read_text(encoding="utf-8")
assert "MinimumCellWidth = 0.0001f" in source
assert "Mathf.Abs(value)" in source
assert "Mathf.FloorToInt(columnDistance / ColumnWidth)" in source
assert "Mathf.FloorToInt(rowDistance / RowWidth)" in source
assert "ColumnDirection.x == 0f ? 1f" in source
assert "RowDirection.y == 0f ? -1f" in source
assert "(column + 0.5f) * ColumnWidth" in source
assert "(row + 0.5f) * RowWidth" in source
for name in ("NegativeWidths_AreNormalizedToAbsoluteNativeWidths",
             "ZeroWidths_UseRecoveredMinimumCellWidth",
             "ExactCellBoundary_UsesFloorToNextCell",
             "NonFiniteWidths_AreRejected"):
    assert name in tests, name
print("NewPVZ GridManager spatial layout static contract: PASS")
