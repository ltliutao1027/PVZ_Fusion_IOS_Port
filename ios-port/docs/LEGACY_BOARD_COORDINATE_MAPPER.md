# Legacy board coordinate mapper

PVZLegacyBoardCoordinateMapper is the first executable port of the recovered legacy Mouse coordinate formulas.

## Scope boundary

This mapper belongs only to the legacy Assets/Scenes/Main.unity input path. It must not replace PVZGridSpatialLayout or be treated as the coordinate contract for NewPVZ.GridManager. The NewPVZ scene has separate grid and input managers and needs its own native method recovery.

## Recovered finite-coordinate rules

- Column: if world X is below -5.6, use column 0; otherwise truncate (x + 5.6) / 1.35 toward zero and cap at columnCount - 1.
- Column center X: column * 1.35 - 4.8.
- Standard board with six rows: rows use 1.45 vertical spacing.
- Standard board with other row counts: rows use 1.67 spacing.
- Standard board Y threshold: above 3.7 maps to row 0.
- Special board mode has a separate branch for X <= 1.5: t = -0.22*x + y - 0.5; if t > 1.6, row 0; otherwise truncate (1.6-t)/1.4. The native branch does not apply the row-count upper clamp.
- Special board mode with X > 1.5 uses (4.0-y)/1.45, capped at rowCount - 1.
- Cell center Y: 2.3 - row * 1.45 for special mode or six-row standard mode; otherwise 2.3 - row * 1.67.

## Input boundary

Pass world-space coordinates after the same screen-to-world conversion used by the legacy runtime. This class does not implement touch sampling, tap/drag arbitration, or NewPVZ grid mapping.

The C# EditMode tests express recovered formula examples. CI's Python contract check is static only; Unity compilation and EditMode execution still require Unity Editor.
