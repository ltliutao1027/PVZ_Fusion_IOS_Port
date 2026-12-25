# Runtime plant adapter

PVZRuntimePlantAdapter is the first integration seam between three independent port-side systems:

1. PVZGridSpatialLayout maps a world position to a row/column under its explicitly provisional axis-aligned convention.
2. PVZBoardPlantRegistry registers one stable plant handle in the Board list and each covered Grid cell.
3. PVZGridPlacementResolver analyzes a cell snapshot using the recovered fusion, terrain, layer, repair, and special-plant branches.

## Implemented flow

- Create/register: world position -> cell -> stable handle + placement snapshot -> Board/Grid membership.
- Move: world position -> cell -> unregister old span -> register new span.
- Unregister: remove the same handle from Board and all cells in its span.
- Refresh: copy alive/dead/off-ground/grabbed state, raw native bytes 0x80..0x82, and optional health into the placement snapshot.
- Analyze: read the ordered Grid handle list, map handles to their placement snapshots, supply scene-owned GridType/terrain flags, and call the recovered placement resolver.

## Deliberate boundaries

- The adapter does not instantiate/destroy Unity GameObjects or original PlantEntity components.
- The caller must refresh entity state at appropriate lifecycle points; this adapter does not subscribe to Unity events.
- GridType and terrain flags must be supplied from reconstructed scene data.
- The spatial layout still uses provisional floor-from-corner semantics until the native coordinate methods are fully compared.
- Analyze is a preview only. It does not commit a fusion, replace a repair target, consume inventory/sun, run CobCannon neighbor validation, animate, or emit original events. These operations require a separately verified transaction and lifecycle ordering.
- The six EditMode test cases are source additions. Unity compilation and Test Runner execution have not yet been performed.
