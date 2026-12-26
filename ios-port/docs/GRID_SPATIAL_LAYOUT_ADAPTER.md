# Grid spatial layout adapter

`PVZGridSpatialLayout` is a port-side spatial projection based on the recovered `NewPVZ.GridManager` fields: `gridStart`, `columnDirection`, `rowDirection`, `gridSize`, `columnWidth`, and `rowWidth`.

## What is grounded

- `gridStart` is the first cell's starting corner.
- The sign of `columnDirection.x` controls column direction; zero defaults to +X.
- The sign of `rowDirection.y` controls row direction; zero defaults to -Y.
- Grid dimensions and cell widths are configurable; no fixed board dimensions are assumed.

## Explicit adapter convention (not yet native-verified)

The adapter currently uses axis-aligned, floor-from-corner indexing. It returns a cell center at half a cell width/height from the starting corner and a `Bounds` with the configured dimensions. This is a practical port-side convention, **not** a claim that the original `GetColumnFromX`, `GetRowFromY`, `GetPositionFromGrid`, or `GetBoundsFromGrid` methods use identical edge/rounding semantics.

Before wiring input and rendering to this adapter, the next evidence pass must inspect those five native method bodies and compare:
- positive and negative axis directions;
- exact cell-boundary behavior;
- whether world-to-grid conversion floors, rounds, or clamps;
- whether position returns a cell center or another anchor;
- Z/depth handling and camera/screen conversion.

The EditMode tests cover only the adapter's declared convention. They do not establish native parity or prove Unity compilation.
