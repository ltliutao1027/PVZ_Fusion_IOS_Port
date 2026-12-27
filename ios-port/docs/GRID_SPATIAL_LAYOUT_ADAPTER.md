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

### Recovered TryGetGridFromScreenPoint flow

Focused Android ARM64 native disassembly was completed in workflow run #2 (artifact `pvz-camera-pointer-native-disassembly`). GridManager.TryGetGridFromScreenPoint is at RVA `0x3ef8958`.

The recovered control flow is:

1. Initialize the out grid to its default value.
2. Reject a null camera.
3. Read the camera pixelRect and reject screen points outside that rectangle.
4. Call Camera.ScreenPointToRay to construct a world-space ray.
5. Intersect the ray with the board plane. Reject a near-parallel ray and intersections at or behind the ray origin (the computed ray parameter must be positive).
6. Convert the intersection point's world X/Y through GridManager.GetColumnFromX and GetRowFromY (RVA 0x3ef85c4 and 0x3ef8668).
7. Reject negative coordinates and coordinates greater than or equal to the configured column/row counts; otherwise pack the column and row into the out Vector2Int and return true.

This confirms that the NewPVZ screen-input path is camera- and board-plane-based, not a fixed screen-to-grid formula. The native code also normalizes the ray direction when its magnitude exceeds Unity's small-vector threshold before the plane intersection calculation.

The ray/plane arithmetic is now recovered in more detail: it uses the ray origin and direction, a plane normal and distance, rejects a near-zero denominator, computes t = -(dot(normal, origin) + distance) / dot(normal, direction), and accepts only t > 0. The plane coefficients are loaded from a cached managed Plane object; the method also normalizes the ray direction when its magnitude exceeds Unity's small-vector threshold. Important type boundary: the previously examined `Board.GetPlane()` at RVA `0x21863f0` belongs to the legacy global `Board` type (TypeDefIndex 846), not `NewPVZ.Board` (TypeDefIndex 14255) or `NewPVZ.GridManager` (TypeDefIndex 14218). The legacy Board fields `plane`, `planeRoof`, and `background` therefore do **not** establish the source of the plane coefficients used by NewPVZ.GridManager. The NewPVZ.GridManager declaration has no managed Plane field; its native screen-point method loads plane data through a separate runtime/static path that still needs to be traced. Do not attribute the legacy Board.GetPlane lifecycle to NewPVZ or hard-code a plane height/normal. The exact tolerance constants and all pixelRect edge inclusivity details should also remain implementation details to verify rather than guessed values. Do not substitute a hard-coded plane or invent a board depth until those fields are traced.

### InputManager lifecycle and call chain (focused artifact run #3)

The expanded focused extraction completed successfully in workflow run #3 (artifact `pvz-camera-pointer-native-disassembly`, created 2026-12-27). It includes the complete native bodies for InputManager's lifecycle and pointer-grid methods, plus the NewPVZ GridManager projection method.

The managed declaration for `NewPVZ.InputManager` (TypeDefIndex 14225) confirms:
- `Instance`: static singleton.
- `theMouseGrid`: `Nullable<Vector2Int>`, instance offset `0x20`.
- `mainCamera`: `Camera`, offset `0x30`.
- `gridManager`: `GridManager`, offset `0x38`.

Native lifecycle and call chain:
1. `InputManager.Awake()` (RVA `0x3efb41c`) assigns the singleton instance.
2. `InputManager.Start()` (RVA `0x3efb474`) resolves `Camera.main` into `mainCamera` and obtains `GridManager.Instance` into `gridManager`.
3. `InputManager.Update()` (RVA `0x3efb4f0`) calls `UpdateMouseGrid()` (RVA `0x3efb508`), then `UpdateGridView()` (RVA `0x3efb6dc`).
4. `UpdateMouseGrid()` resets the nullable grid, reads the pointer position, and calls `GridManager.TryGetGridFromScreenPoint(mainCamera, pointerPosition, out grid)`. On success it stores the returned nullable grid in `theMouseGrid`.
5. `UpdateGridView()` forwards the nullable grid to `GridManager.SetHighlightedGrid()` (RVA `0x3ef7e7c`). `OnDisable()` clears the stored nullable grid and refreshes the view.

This is now a fully confirmed **pointer-to-highlight** chain. It still does not prove that a pointer press commits a plant placement; placement input must be traced separately.

### Remaining plane-source uncertainty

The expanded 4096-byte window did not by itself establish the serialized scene Transform or component that creates the plane coefficients. In the NewPVZ projection method, the coefficients are loaded through a cached runtime/static object path; the NewPVZ GridManager managed declaration has no Plane field. The old global `Board.GetPlane()` remains a different type and must not be treated as its initializer. Keep the plane source unresolved until the static object references and scene component assignment are mapped.

### Integration boundary

An iOS adapter should accept the actual Unity Camera and screen-space touch position, preserve the camera pixelRect rejection, use the same camera ray and board-plane intersection, then delegate to the existing world-to-grid mapper. Keep pointer hover/highlight separate from plant-placement confirmation until the click/placement call chain is independently recovered.

## Scope and validation

Do not use the legacy Mouse constants (-5.6, 1.35, etc.) for NewPVZ.GridManager. NewPVZ uses configurable gridStart, directions, gridSize, and widths. The EditMode tests cover world-space formula parity; CI's Python checks are static only. Unity compilation, EditMode execution, and device-side touch coordinate validation still require a Unity Editor/iOS validation pass.

### Board plane source trace (2026-12-27)

The focused artifact also contains the Board TypeDefIndex 846 declaration and the full GetPlane native method body. The managed declaration confirms these serialized/runtime fields:

- `Board.plane`: `List<Transform>`, field offset `0x1F8`.
- `Board.planeRoof`: `List<Transform>`, field offset `0x200`.
- `Board.background`: `GameObject`, field offset `0x228`.
- `Board.GetPlane()`: RVA `0x21863F0`.

In the native GetPlane body, the method clears/rebuilds the `plane` and `planeRoof` collections and accesses the `background` object while discovering scene components. This makes the Board plane/roof Transform collections and background hierarchy the next concrete scene-data targets to inspect. It does **not yet prove** that either Transform collection directly supplies the cached `UnityEngine.Plane` coefficients used by GridManager; keep that relationship unconfirmed until the relevant transform-to-plane construction and assignment are traced.
