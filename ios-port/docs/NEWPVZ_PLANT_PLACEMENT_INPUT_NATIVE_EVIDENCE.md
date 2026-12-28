# NewPVZ plant placement input: native evidence

Source: Android ARM64 IL2CPP dump and focused disassembly artifact `17985331401` (468 extracted methods). RVAs below are evidence locators for the Android build, not iOS addresses. Runtime behavior has not been tested.

## Confirmed managed layout

`NewPVZ.Game.BoardInput.Input_Planting` (TypeDefIndex 14387) contains:

| Field | Offset |
|---|---:|
| `theCardOnMouse` | `0x10` |
| `thePreviewFollowMouse` | `0x18` |
| `thePreviewOnWorld` | `0x20` |
| `preview` | `0x28` |

`NewPVZ.Game.BoardInput.PlacementPreview` (TypeDefIndex 14396) contains:

| Field | Offset |
|---|---:|
| `board` | `0x10` |
| `card` | `0x18` |
| `movingPlant` | `0x20` |
| `shortcut` | `0x28` |
| `mouseParent` | `0x30` |
| `uiCamera` | `0x38` |
| `worldCamera` | `0x40` |
| `fusionHints` | `0x48` |
| `worldRenderer` | `0x50` |
| `sourceSprite` | `0x58` |
| `sourceScale` | `0x60` |
| `spriteSize` | `0x6C` |
| `eventSystem` | `0x78` |
| `pointer` | `0x80` |
| `raycastResults` | `0x88` |
| `worldPlantType` | `0x90` |
| `FollowMouse` backing field | `0x98` |
| `OnWorld` backing field | `0xA0` |

These fields establish that placement preview owns both UI/world cameras, EventSystem raycast state, the moving-plant/shortcut context, and the preview's world plant type. They do not, by themselves, specify the complete acceptance rules.

## Confirmed press-to-create sequence

- `BoardInput.OnUpdate()`: RVA `0x3F39E4C`; active input update and mouse-button transition dispatch.
- `Input_Planting.MouseLeftDown(BoardInput)`: RVA `0x3F3B0B8`; delegates to `PlaceAtScreenPoint`.
- `Input_Planting.PlaceAtScreenPoint(BoardInput, Vector2)`: RVA `0x3F3B0E4`.
- The native body checks a global/input guard, requires the `preview` field at offset `0x28`, then calls `PlacementPreview.GetPlacementGrid(screenPosition, out PlantType)` at RVA `0x3F3FC54`.
- A null placement grid exits without entity creation.
- On the success path, it obtains the active board and plant context and calls `EntityManager.CreatePlant(Board, PlantType, column, row)` at RVA `0x3F14D70`.
- After creation it performs additional result/state handling and changes the BoardInput mode to `None` on the normal completion path.

The native body therefore confirms that a world touch must pass through the active planting input and a fresh placement-preview query. A cached hover/highlight coordinate is not the placement decision.

## Preview dependencies and unresolved semantics

The `PlacementPreview` layout confirms the dependencies that an equivalent adapter must preserve: UI hit testing, world-camera projection, preview state, moving-plant context, and fusion shortcut context. The exact boolean gates and all UI raycast acceptance/rejection cases in `GetPlacementGrid(Vector2, out PlantType)` still need a branch-by-branch semantic decode. Do not reduce it to only `GridManager.TryGetGridFromScreenPoint`.

The current port still does not implement the six native input handlers or this preview lifecycle. `PVZGridPlacementResolver` / `PVZGridPlacementService` remain data-layer helpers, not a replacement for this scene interaction.

## Next gate

1. Decode `PlacementPreview.GetPlacementGrid` and `IsPointerOverUI` branch polarity, including EventSystem/raycast behavior and the preview's `worldCamera`.
2. Trace the cached plane object used by `GridManager.TryGetGridFromScreenPoint` to its initializer/scene owner. NewPVZ.GridManager has no managed Plane field; the native static/runtime pointer remains unidentified.
3. Implement a platform-neutral touch dispatcher only after those contracts are recovered. Keep card selection, pointer movement, touch-down, touch-up, and placement confirmation distinct.
4. Add deterministic tests for UI-blocked touches, invalid projection, valid placement, moving-plant placement, fusion shortcut, and cancellation/mode reset.
5. Unity Editor compilation and scene/device validation remain separate from static CI.

## Recovered preview acceptance gates (focused ARM64 branch decode)

The focused native body for `PlacementPreview.GetPlacementGrid(Vector2, out PlantType)` (RVA `0x3F3FC54`) and its helper `IsPointerOverUI(Vector2)` (RVA `0x3F3FF54`) now establishes the following additional facts:

1. The preview path uses the configured `board` and `card` references and invokes the card's native `CanPick()` gate (RVA `0x3F3CCD8`). A coordinate hit alone is insufficient.
2. The path checks `IsPointerOverUI(screenPosition)`; a positive UI-hit result branches to the no-grid return. UI-blocked touches therefore must not place a plant.
3. For world projection, it passes the preview's `worldCamera` field (offset `0x40`) and the supplied screen point to `GridManager.TryGetGridFromScreenPoint` (RVA `0x3EF8958`). It does not reuse `InputManager.theMouseGrid`.
4. The returned grid then enters one of the contextual placement paths. The moving-plant path calls `EntityManager.TryResolvePlantMove` (RVA `0x3F1BAD8`); the ordinary plant path calls `Grid.TryResolvePlantPlacement` (RVA `0x3EF9F64`). The shortcut path uses the shortcut's plant type and its own placement checks. These paths must remain distinct in the port.
5. The regular card path also calls `Card.CanPlantOn(Grid)` (RVA `0x3F3CECC`), confirming that card/plant compatibility is a separate gate after a candidate grid is found.

### UI raycast behavior

`IsPointerOverUI` reads the configured `EventSystem`, `PointerEventData`, and `List<RaycastResult>` fields (offsets `0x78`, `0x80`, and `0x88`). It writes the requested screen position into the pointer event data, clears the reusable result list, calls `EventSystem.RaycastAll`, then examines the resulting hit objects. The native branch returns a blocking UI result when a raycast hit belongs to layer index 5 (the Unity UI layer used by this build); no matching UI-layer hit is not treated as blocked. A missing EventSystem takes the non-blocking false return path. The pointer and result-list fields are expected to be initialized by the preview lifecycle; do not silently manufacture substitutes in the adapter.

This is static Android ARM64 evidence. The layer index is a serialized/runtime project convention to verify against the recovered Unity project settings before encoding as an iOS constant. The native implementation also uses a reusable PointerEventData and raycast-results list rather than allocating a new list for every touch.

### Remaining boundary

These findings recover the principal acceptance gates, but they do not identify the cached plane object's owner/initializer. They also do not prove the exact runtime initialization order for the preview's EventSystem, pointer data, and raycast list in the reconstructed iOS scene. Keep plane ownership and scene lifecycle wiring unresolved until serialized component references and initialization methods are mapped.


## Grid placement scalar rules recovered from ARM64 (2026-12-28)

The native `Grid` and `PlantPlacementRules` declarations identify the following implementation points:
- `Grid.TryResolvePlantPlacement(PlantType, out PlantType, out PlantEntity, PlantEntity moving)`: RVA `0x3EF9F64`
- `Grid.FindFusionTarget`: RVA `0x3EFA318`
- `Grid.CanPlaceInCell`: RVA `0x3EFA598`
- `Grid.CanPlaceCobCannon`: RVA `0x3EFAB2C`
- `Grid.CanPlaceOrRepair`: RVA `0x3EFB018`
- `Grid.CanRepair`: RVA `0x3EFB0E4`
- `Grid.GetNormalPlant`: RVA `0x3EFAD48`
- `Grid.GetSupportPlant`: RVA `0x3EFAE54`
- `Grid.GetPlantOnLayer`: RVA `0x3EFAEA4`
- `Grid.OccupiesCell`: RVA `0x3EFACC0`
- `PlantPlacementRules.GetColumnSpan`: RVA `0x3EFA588`
- `PlantPlacementRules.GetPlaceLayer`: RVA `0x3EFB2E4`
- `PlantPlacementRules.IsMushroom`: RVA `0x3EFAFC8`

The three scalar rule functions have now been ported to `PVZPlantPlacementRules` and covered by Editor NUnit tests:
- Column span is 2 only for native `CobCannon` type 47; all other values return 1.
- Place layer mapping: LilyPad 16 -> LilyPad layer 5; TangleKelp 19, SeaShroom 24, and Cattail 43 -> Water layer 1; Pumpkin 30 -> layer 2; FlowerPot 33 -> layer 3; CoffeeBean 35 -> Fly layer 4; all other values default to Land layer 0.
- Mushroom classification: types 8 through 15, plus 24, 31, and 42.

### Important implementation boundary

These scalar rules are now exact source-level helpers, but they do not by themselves implement `Grid.TryResolvePlantPlacement`. The native grid path first resolves fusion targets, then performs board/grid ownership and bounds checks, layer-aware occupancy checks, support-plant checks, terrain/flag checks, special Cob Cannon handling, and repair/replacement decisions. The native grid fields are `plants` (list), `gridType`, `board`, `hasGrave`, `hasCrater`, `hasIce`, and `hasVase`. The current port has not yet reconstructed these per-cell collections and all replacement side effects; no default move behavior was changed to pretend these rules were complete.

### Next reverse-engineering gate

Decode `Grid.GetPlantOnLayer`, `GetNormalPlant`, `GetSupportPlant`, and `OccupiesCell` fully, then trace the per-layer callers in `CanPlaceInCell`. Next decode terrain/flag branches and the Cob Cannon special case. Only after that should the port introduce a board cell occupancy model and a resolved move transaction.


## Native occupancy and layer-filter predicates decoded

Further ARM64 inspection recovered the per-plant predicates used by the grid helpers:

- `Grid.OccupiesCell(PlantEntity)` returns true only when the entity exists, `GameEntity.dying` (offset `0x68`) is false, and `PlantEntity.isOffGround` (offset `0x83`) is false.
- `Grid.GetNormalPlant(ignored, moving)` excludes both supplied entity references, requires `OccupiesCell`, and accepts only plants whose `GetPlaceLayer` result is less than 2 (Land or Water).
- `Grid.GetPlantOnLayer(layer, ignored, moving)` excludes both supplied entity references, requires `OccupiesCell`, and requires exact `GetPlaceLayer == layer`.
- `Grid.GetSupportPlant(ignored, moving)` checks LilyPad layer 5 first and then Pot layer 3.
- The normal/support helpers enumerate the grid's `plants` collection; they do not select from an independent single-plant slot.

These recovered predicates are now represented by pure helpers in `PVZPlantPlacementRules` and have Editor NUnit coverage. They are not yet wired to a real per-cell plant list: the current board host still has an anchor-cell registry, so multi-layer and multi-cell occupancy cannot yet be faithfully evaluated.

The next gate is to finish `CanPlaceInCell` branch semantics (including terrain flags and support combinations), then implement a per-grid plant collection and only afterward wire these predicates into destination resolution.


## IsMushroom exact-set correction (2026-12-28)

The earlier abbreviated note describing this helper as types 8–15 plus 24, 31, and 42 was too broad. The final decoded native bitmask is the exact set:

`8, 9, 10, 12, 13, 14, 15, 24, 31, 42`.

PlantType 11 (GraveBuster) is explicitly excluded. Both `PVZPlantPlacementCatalog.IsMushroom` and the standalone `PVZPlantPlacementRules.IsMushroom` now use an explicit switch for this exact set. Editor tests cover the allowed IDs and the GraveBuster exclusion; the placement resolver also has a regression test proving CoffeeBean rejects type 11 even when the raw state bytes otherwise match.

This is a correction to the abbreviated range description above, not a change to the native findings.


## Terrain/GridType regression matrix added (2026-12-28)

The existing resolver's recovered terrain branches now have parameterized Editor regression coverage:

- Common plant branch rejects each individual terrain flag independently: `hasGrave`, `hasCrater`, `hasIce`, and `hasVase`.
- Common plant branch rejects GridType 1 and out-of-range GridType 4.
- Special GridType-2 plant branch (IDs 16, 19, 24, 43) rejects GridType 0 and 3.
- The same special branch rejects each of the four terrain flags independently even when GridType is 2.

These tests pin the currently recovered branch predicates and prevent future refactors from accidentally allowing a placement merely because another terrain flag is clear. They do not establish full Unity runtime parity; the model remains a deterministic snapshot resolver pending live per-cell occupancy wiring and native move transaction integration.
