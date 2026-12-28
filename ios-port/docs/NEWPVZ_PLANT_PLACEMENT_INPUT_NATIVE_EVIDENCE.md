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
