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
- `public Vector3 gridStart`
- `public Vector2Int gridSize`
- `public GameObject mapPrefab`
- `public bool showGrid`
- `public Color gridLineColor`
- `public float gridLineWidth`
- `public int gridSortingOrder`
- `private SpriteRenderer gridRenderer`
- `private Sprite gridSprite`
- `private Material gridMaterial`
- `private Grid[,] terrainSource`
- `private GameObject mapInstance`
- `private GameObject sourceMapPrefab`
- `private SortingGroup mapSorting`
- constants: `zombieOrder = 0`, `projectileOrder = 1`, `plantOrdersPerCell = 5`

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

- `public GridType gridType`
- `public List<PlantEntity> plants`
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

Recovered `GridType` values: Grass=0, Dirt=1, Water=2, Roof=3.

This means placement/fusion eligibility and per-cell plant occupancy belong primarily to `Grid`, not to `GridManager`. The exact layer rules, repair rules, and special Cob Cannon behavior must be recovered before porting them.

## Board and entity registration

Recovered NewPVZ `Board` (TypeDefIndex 14255) fields include:

- `Grid[,] grids`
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

Recovered `PlantEntity` (TypeDefIndex 14322) derives from `GameEntity`, has `PlantType thePlantType`, and an internal `Action<PlantEntity> Removed` event. `GameEntity` exposes entity component registration/query APIs.

The declarations support a responsibility split:
1. `GridManager`: world/screen coordinate conversion, grid display, terrain rendering and sorting.
2. `Board`: owns the grid array and entity collections; registers/unregisters plants.
3. `Grid`: owns cell terrain type and plant occupants; determines placement/repair/fusion eligibility.
4. `PlantEntity`: runtime plant entity and removal notification.

## Porting constraints and next implementation order

- Keep the existing `PVZGridModel` as a deliberately simplified data model; do not claim it reproduces `Grid` placement semantics.
- Do not put placement rules into `PVZGridManager`.
- Next recover the bodies/field semantics for `Grid.TryResolvePlantPlacement`, `FindFusionTarget`, `CanPlaceInCell`, and Board.RegisterPlant/UnregisterPlant.
- Then implement separate port-side components for spatial grid mapping, cell placement rules, and board/entity registration.
- Exact world coordinate formulas, grid dimensions, terrain transitions, support-layer rules, and repair/fusion edge cases remain unverified.
