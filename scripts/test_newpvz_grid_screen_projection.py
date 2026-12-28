#!/usr/bin/env python3
"""Static contract for NewPVZ screen-ray to world-grid projection."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "ios-port/Assets/Scripts/Core/PVZGridScreenProjection.cs").read_text(encoding="utf-8")
SPATIAL = (ROOT / "ios-port/Assets/Scripts/Core/PVZGridSpatialLayout.cs").read_text(encoding="utf-8")
DOC = (ROOT / "ios-port/docs/GRID_SPATIAL_LAYOUT_ADAPTER.md").read_text(encoding="utf-8")

for token in (
    "camera.pixelRect.Contains(screenPoint)",
    "camera.ScreenPointToRay(screenPoint)",
    "boardPlane.Raycast(ray, out enter)",
    "enter <= 0f",
    "layout.TryGetGridFromPosition(worldPoint, out grid)",
):
    assert token in SOURCE, f"screen projection contract missing: {token}"

assert "Plane boardPlane" in SOURCE, "plane must be injected, not fabricated"
assert "gridStart" not in SOURCE and "0.0f" not in SOURCE, "do not hard-code a board plane"
assert "Mathf.FloorToInt" in SPATIAL, "world-to-cell projection must retain floor semantics"

normalized_doc = DOC.replace("`", "")
assert (
    "Remaining plane-source uncertainty" in normalized_doc
    and "cached UnityEngine.Plane" in normalized_doc
), "document unresolved cached plane ownership"

print("PASS: NewPVZ screen ray -> injected plane -> world grid projection contract")
