# Grid spatial layout adapter

PVZGridSpatialLayout is the world-space projection for NewPVZ.GridManager (TypeDefIndex 14218), not the legacy Mouse board mapper.

## Native behavior recovered from Android ARM64

- gridStart is the first cell's starting corner.
- Column direction uses the sign of columnDirection.x; zero defaults to +X.
- Row direction uses the sign of rowDirection.y; zero defaults to -Y.
- Both native coordinate helpers use abs(cellWidth), with a minimum width of 0.0001.
- World-to-cell conversion computes signed distance from gridStart, divides by the effective cell width, and floors the result (ARM64 FCVTMS). Exact boundaries therefore map to the next cell.
- GetPositionFromGrid returns the cell center: gridStart + direction * (index + 0.5) * effective width.
- GetBoundsFromGrid is centered on that position and uses the effective cell dimensions.

The current C# adapter now matches these world-space rules, including negative/zero serialized widths and the minimum-width fallback.

## Screen-point input path

InputManager.UpdateMouseGrid reads the pointer position, calls GridManager.TryGetGridFromScreenPoint, stores the nullable grid coordinate, and UpdateGridView forwards it to SetHighlightedGrid. This is a hover/highlight path, not proof of a plant-placement click.

TryGetGridFromScreenPoint first checks the camera pixelRect, creates a Camera.ScreenPointToRay ray, intersects that ray with the board plane, then resolves the world position through GetGridFromPosition. The exact plane construction and full screen-ray intersection edge behavior remain unresolved. The focused Android ARM64 disassembly target set has now been extended to include NewPVZ.GridManager methods, especially TryGetGridFromScreenPoint, so the next extraction can recover the camera pixelRect check, ray construction, plane intersection, and world-position conversion before wiring iOS touch coordinates directly into this path.

## Scope and validation

Do not use the legacy Mouse constants (-5.6, 1.35, etc.) for NewPVZ.GridManager. NewPVZ uses configurable gridStart, directions, gridSize, and widths. The EditMode tests cover world-space formula parity; CI's Python checks are static only. Unity compilation, EditMode execution, and the remaining screen-ray behavior require a Unity Editor validation pass.
