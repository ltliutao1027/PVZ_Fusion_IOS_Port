#!/usr/bin/env python3
"""Static contract for NewPVZ screen-ray to world-grid projection."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "ios-port/Assets/Scripts/Core/PVZGridScreenProjection.cs").read_text(encoding="utf-8")
SPATIAL = (ROOT / "ios-port/Assets/Scripts/Core/PVZGridSpatialLayout.cs").read_text(encoding="utf-8")
DOC = (ROOT / "ios-port/docs/GRID_SPATIAL_LAYOUT_ADAPTER.md").read_text(encoding="utf-8")
BOARD = (ROOT / "ios-port/Assets/Scripts/Core/PVZBoardRuntimeHost.cs").read_text(encoding="utf-8")
SCENE = (ROOT / "ios-port/Assets/Editor/IOSPortSceneShellGenerator.cs").read_text(encoding="utf-8")

for token in (
    "camera.pixelRect.Contains(screenPoint)",
    "new Plane(Vector3.forward, layout.GridStart)",
    "camera.ScreenPointToRay(screenPoint)",
    "boardPlane.Raycast(ray, out enter)",
    "enter <= 0f",
    "layout.TryGetGridFromPosition(worldPoint, out grid)",
):
    assert token in SOURCE, f"screen projection contract missing: {token}"

assert "Plane boardPlane" in SOURCE, "plane must be constructed from native gridStart/+Z contract"
assert "cached UnityEngine.Plane" not in SOURCE, "do not inject an unverified cached plane"
assert "Mathf.FloorToInt" in SPATIAL, "world-to-cell projection must retain floor semantics"

for token in (
    "public PVZGridSpatialLayout GridLayout",
    "ConfigureGridLayout(",
    "BuildGridLayout();",
    "PVZGridScreenProjection.TryGetGridFromScreenPoint",
):
    assert token in BOARD, f"board runtime grid integration missing: {token}"

for token in (
    "new Vector2Int(10, 5), 1f, 1.2f",
    "Vector3.zero, Vector3.right, Vector3.down",
    "camera.orthographicSize = 4.5f",
    "camera.nearClipPlane = 0.3f",
    "camera.farClipPlane = 1000f",
):
    assert token in SCENE, f"reconstructed level1 grid configuration missing: {token}"

normalized_doc = DOC.replace("`", "")
assert "Projection plane source resolved" in normalized_doc, "document must record resolved plane construction"
assert "Vector3.forwardVector" in normalized_doc and "GridManager.gridStart" in normalized_doc

print("PASS: NewPVZ screen ray -> gridStart/+Z plane -> world grid projection contract")
