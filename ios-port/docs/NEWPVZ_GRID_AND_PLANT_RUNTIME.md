# NewPVZ Grid and Plant Runtime Reconstruction

Source: workflow artifact #292, especially `unity-scene-il2cpp-bridge-report.json` and `il2cpp-gameplay-structure-report.json`. This document records recovered declarations, not inferred implementation behavior.

## Important type separation

The dump contains multiple unrelated types named `GridManager` and `Board`. This document concerns the NewPVZ runtime types:

- `NewPVZ.GridManager`, TypeDefIndex 14218, attached to the NewPVZ scene's GameAPP object.
- `Grid`, TypeDefIndex 14221.
- `GridType`, TypeDefIndex 14224.
- `Board`, TypeDefIndex 14255.
- `GameEntity`, TypeDefIndex 14319.
- `PlantEntity`, TypeDefIndex 14322.

Do not confuse these with legacy/global `GridManager` TypeDefIndex 2408 or legacy `Board` TypeDefIndex 846.

## NewPVZ.GridManager fields

- `public static GridManager Instance`
- `private Nullable<Vector2Int> highlightedGrid`
- `public Material groundView`
- `public Vector3 gridStart` (first cell's starting corner, not its center)
- `public Vector3 columnDirection` (X sign controls column direction; zero means +X)
- `public Vector3 rowDirection` (Y sign controls row direction; zero means -Y)
- `public Vector2Int gridSize`
- `public float columnWidth`
- `public float rowWidth`
- `public GameObject mapPrefab`
- `public bool showGrid`
- `public Color gridLineColor`
- `public float gridLineWidth`
- `public Color highlightColor`
- `public float highlightWidth`
- `public float highlightFill`
- `public int gridSortingOrder`
- `private SpriteRenderer gridRenderer`
- `private Sprite gridSprite`
- `private Material gridMaterial`
- `private Material sourceMaterial`
- `private Material defaultMaterial`
- `private Texture2D terrainTexture`
- `private Grid[,] terrainSource`
- `private GameObject mapInstance`
- `private GameObject sourceMapPrefab`
- `private SortingGroup mapSorting`
- sorting constants: `zombieOrder = 0`, `projectileOrder = 1`, `particleOrder = 2`, `previewOrder = 3`, `plantOrdersPerCell = 5`, `rowOverlayOrders = 33`

## NewPVZ.GridManager methods (34)

- `private void Awake()`
- `private void OnEnable()`
- `private void LateUpdate()`
- `private void OnDisable()`
- `private void OnDestroy()`
- `private float get_ColumnSize()`
- `private float get_RowSize()`
- `private float get_ColumnDirection()`
- `private float get_RowDirection()`
- `public void SetHighlightedGrid(Nullable<Vector2Int> grid)`
- `public int GetColumnFromX(float x)`
- `public int GetRowFromY(float y)`
- `public float GetXFromColumn(int theColumn)`
- `public float GetYFromRow(int theRow)`
- `public Grid GetGridFromPosition(Vector3 worldPosition)`
- `public Vector3 GetPositionFromGrid(int theColumn, int theRow)`
- `public Bounds GetBoundsFromGrid(int theColumn, int theRow)`
- `public bool ContainsGrid(int column, int row)`
- `public bool TryGetGridFromScreenPoint(Camera camera, Vector3 screenPosition, out Vector2Int grid)`
- `internal int GetRowSortingOrder(int row)`
- `internal int GetPlantSortingOrder(int column, int row, int layerOrder)`
- `internal void SetTerrain(Grid[,] grids)`
- `internal void ClearTerrain(Grid[,] grids)`
- `public void RefreshGridView()`
- `private void RefreshMapView()`
- `private bool EnsureGridMaterial()`
- `private void CreateGridRenderer()`
- `private void UpdateGroundMaterial()`
- `private void UpdateTerrainMaterial()`
- `private void ReleaseGridView()`
- `private void ReleaseMapView()`
- `private void ReleaseViewObject(Object value)`
- `public .ctor()`
- `private static .cctor()`

The declarations establish spatial conversion, terrain, highlight, sorting, and view/material lifecycle responsibilities. They do not establish the exact coordinate formulas or terrain-placement rules.

## Grid placement responsibilities

Recovered `Grid` declaration (TypeDefIndex 14221):

- `public int column`
- `public int row`
- `public GridType gridType`
- `public List<PlantEntity> plants`
- `public Board board`
- `public bool hasGrave`, `hasCrater`, `hasIce`, `hasVase`
- `CanPlace(ZombieType)`
- `CanPlace(PlantType)`
- `TryResolvePlantPlacement(PlantType, out PlantType, out PlantEntity, PlantEntity)`
- `FindFusionTarget(PlantType, PlantEntity, out PlantType)`
- `CanPlaceInCell(PlantType, PlantEntity, out PlantEntity, PlantEntity)`
- `CanPlaceCobCannon(PlantEntity, PlantEntity)`
- `CanPlaceOrRepair(PlantType, PlantEntity, bool, out PlantEntity)`
- `CanRepair(PlantEntity, PlantType)`
- `GetNormalPlant(PlantEntity, PlantEntity)`
- `GetSupportPlant(PlantEntity, PlantEntity)`
- `GetPlantOnLayer(PlaceLayer, PlantEntity, PlantEntity)`
- `OccupiesCell(PlantEntity)`

Recovered `GridType` values: Grass=0, Dirt=1, Water=2, Roof=3. `PlaceLayer` values are Land=0, Water=1, Pumpkin=2, Pot=3, Fly=4, LilyPad=5. `PlantPlacementRules` exposes `GetColumnSpan`, `GetPlaceLayer`, and `IsMushroom`; the inspected ARM64 bodies establish `GetColumnSpan` returns 2 for PlantType value 47 (CobCannon), and 1 for other values. `GetPlaceLayer` maps LilyPad (16) to LilyPad, TangleKelp (19) and SeaShroom (24) to Water, Pumpkin (30) to Pumpkin, FlowerPot (33) to Pot, CoffeeBean (35) to Fly, Cattail (43) to Water, and all other values to Land.

This means placement/fusion eligibility and per-cell plant occupancy belong primarily to `Grid`, not to `GridManager`. The exact layer rules, repair rules, and special Cob Cannon behavior must be recovered before porting them.

## Board and entity registration

Recovered NewPVZ `Board` (TypeDefIndex 14255) fields include:

- `Grid[,] grids`
- `bool hasWallnutFirstAid`
- `List<GameEntity> plants`
- `List<GameEntity> zombies`
- `List<GameEntity> bullets`
- `BoardSpawner boardSpawner`
- `BulletPoolManager bulletPoolManager`
- `ParticlePoolManager particlePoolManager`
- `LevelData levelData`
- `int theSun`

Recovered Board methods include:

- `TryGetGrid(int column, int row, out Grid grid)`
- `RegisterPlant(PlantEntity plant)`
- `UnregisterPlant(PlantEntity plant)`
- `get_MouseGrid()`
- `get_MaxWave()`
- `TryLoseFromZombie(ZombieEntity zombie)`
- `RestartLevel()`
- `LeaveLevel(bool victory = false)`

Recovered `GameEntity` (TypeDefIndex 14319) fields include `Board board`, `int theColumn`, `int theRow`, and `List<EntityComponent> components`. `PlantEntity` (TypeDefIndex 14322) derives from it and has `PlantType thePlantType`, placement-state flags (`isAsleep`, `isWakingUp`, `isBeingGrabbed`, `isOffGround`), plus `Removed` (`Action<PlantEntity>`) and `Moved` (`Action<Vector3>`) events. `GameEntity` exposes entity component registration/query APIs.

The declarations support a responsibility split:
1. `GridManager`: world/screen coordinate conversion, grid display, terrain rendering and sorting.
2. `Board`: owns the grid array and entity collections; registers/unregisters plants.
3. `Grid`: owns cell terrain type and plant occupants; determines placement/repair/fusion eligibility.
4. `PlantEntity`: runtime plant entity and removal notification.

## Native-body findings from ARM64 disassembly

The following are stronger than declaration-only evidence. They were checked against `work/il2cpp-input/libil2cpp.so` in artifact #292 and the matching `dump.cs` RVAs:

- `Board.RegisterPlant` RVA `0x3F03618`; `Board.UnregisterPlant` RVA `0x3F0393C`.
- `Board.RegisterPlant` sets the plant's `board` reference to the receiving Board. If the plant already belongs to a different Board, it calls the previous Board's `UnregisterPlant` first.
- It adds the plant to `Board.plants`, then uses the plant's inherited `theColumn` and `theRow` fields to look up occupied cells through `TryGetGrid`.
- The registration loop covers one column for ordinary plants and two adjacent columns for CobCannon (PlantType value 47). For each found Grid, it sets `Grid.board` and adds the same PlantEntity reference to `Grid.plants`.
- `Board.UnregisterPlant` removes the plant from `Board.plants`, iterates the same one- or two-column span, and removes the plant reference from each found Grid's `plants` list.
- `Grid.CanPlace(ZombieType)` has a native body that returns true unconditionally. This says nothing about higher-level zombie movement/collision checks.
- `Grid.CanPlace(PlantType)` delegates to `TryResolvePlantPlacement` with no moving plant and returns that result.
- `Grid.CanPlaceOrRepair` can return an existing occupant through its `repaired` out parameter when repair is enabled and `CanRepair` succeeds.
- The disassembled `Grid.CanRepair` predicate permits repair only when the incoming type equals the occupant's current type and is one of Wall-nut (3), Tall-nut (1020), or Pumpkin (30); it rejects a plant marked `isBeingGrabbed`. This predicate's allowlist alone does not prove that each type is reachable from `CanPlaceInCell`'s selected occupant branch.
- For those repair candidates, it obtains the occupant's `HealthComponent` and accepts repair only when current health is below `floor(2 * MaxHealth / 3)`. The HealthComponent dump confirms current health and MaxHealth are floats.
- `PlantPlacementRules.GetColumnSpan` returns 2 only for PlantType value 47 (CobCannon), otherwise 1.

`PlantEntity.NotifyMoved` invokes the `Moved` delegate with a `Vector3` offset. Both `PlantEntity.OnDeath` and `PlantEntity.OnDestroy` call `Board.UnregisterPlant`, perform the associated grid-removal path, and flow through `NotifyRemoved`; the death path additionally emits `NoticeType.PlantDied`. A port-side `PVZRuntimePlantLifecycleBridge` now exposes registration, movement, state refresh, and idempotent removal hooks, but the missing original PlantEntity assembly means event subscriptions must be wired by the reconstructed entity/spawner.

These findings do not yet fully explain event subscriber ordering, health-display bookkeeping, the semantics of missing/out-of-range cells, or all failure/exception paths. Registration behavior is not a substitute for placement eligibility.

## Fusion target and cell-occupancy findings from ARM64

Additional disassembly was performed against artifact #292's `work/il2cpp-input/libil2cpp.so`, using the matching RVA declarations in `work/il2cpp-dump/dump.cs`.

- `Grid.FindFusionTarget` (RVA `0x3EFA318`) iterates the Grid's `plants` list in list order. It excludes the moving entity, calls `Grid.OccupiesCell`, rejects a candidate whose `isBeingGrabbed` flag is set, and calls `PlantFusionRecipes.TryGetFusionResult(incoming, candidate.thePlantType, out result)`. On the first successful recipe match it returns that candidate and the result type.
- `PlantFusionRecipes.TryGetFusionResult` (RVA `0x3F1AF40`) queries the serialized recipe collection using the incoming and existing plant types and returns the recipe result. This is the same four-field recipe model already extracted from the Unity asset.
- `Grid.OccupiesCell` (RVA `0x3EFACC0`) excludes a dying entity and an entity whose `isOffGround` flag is set. `FindFusionTarget` adds the separate `isBeingGrabbed` exclusion.
- The relevant NewPVZ entity flags are confirmed in `PlantEntity`: `isAsleep` at 0x80, `isWakingUp` at 0x81, `isBeingGrabbed` at 0x82, and `isOffGround` at 0x83. The base `GameEntity.dying` flag is at 0x68.
- `Grid.GetSupportPlant` queries the LilyPad layer first and falls back to the Pot layer. `Grid.GetPlantOnLayer` compares the result of `PlantPlacementRules.GetPlaceLayer` while excluding the ignored and moving entities and entities that do not occupy the cell.
- `Grid.GetNormalPlant` returns the first occupying entity whose place layer is Land or Water, excluding the ignored and moving entities.
- `PlantPlacementRules.GetPlaceLayer` maps LilyPad (16) to LilyPad; TangleKelp (19) and SeaShroom (24) to Water; Pumpkin (30) to Pumpkin; FlowerPot (33) to Pot; Cattail (43) to Fly; other values to Land.

The new port-side `PVZGridFusionTargetResolver` mirrors only the first-match recipe target scan and its entity-state exclusions. It deliberately does not claim to reproduce the full `TryResolvePlantPlacement` decision tree or the later UI/preview effects.

## Porting constraints and next implementation order

- Keep the existing `PVZGridModel` as a deliberately simplified data model; do not claim it reproduces `Grid` placement semantics.
- Do not put placement rules into `PVZGridManager`.
- Next finish the `Grid.TryResolvePlantPlacement` / `CanPlaceInCell` decision tree, including terrain flags and the special GraveBuster, FlowerPot, and CobCannon branches. `FindFusionTarget`, occupancy filtering, support/normal layer lookup, Board registration, and repair eligibility now have first-pass native-body reconstructions.
- Then implement separate port-side components for spatial grid mapping, cell placement rules, and board/entity registration.
- Exact world coordinate formulas, grid dimensions, terrain transitions, support-layer rules, and repair/fusion edge cases remain unverified.
