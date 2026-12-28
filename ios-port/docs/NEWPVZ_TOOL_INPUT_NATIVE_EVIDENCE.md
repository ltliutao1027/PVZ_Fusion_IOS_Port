# NewPVZ shovel and fertilizer input: native evidence

Source: Android ARM64 IL2CPP binary and metadata, focused disassembly artifact `17985331401`, plus direct method disassembly from the preserved `libil2cpp.so`. RVAs are Android-build evidence locators, not iOS addresses. Runtime parity is not yet tested.

## InputType values

| Mode | Value |
|---|---:|
| None | 0 |
| Planting | 1 |
| Planting_zombie | 2 |
| Shovel | 3 |
| Glove | 4 |
| Fertilizer | 5 |
| FusionShortcut | 6 |

## Shared Input_Tool layout

`NewPVZ.Game.BoardInput.Input_Tool` (TypeDefIndex 14395) fields:
- Tool: `0x10`
- OwnerBoard: `0x18`
- mouseParent: `0x20`
- heldIcon: `0x28`
- worldCamera: `0x30`
- uiCamera: `0x38`
- eventSystem: `0x40`
- pointer: `0x48`
- uiHits: `0x50`
- highlighted PlantEntity: `0x58`
- iconWasActive: `0x60`

Confirmed shared event/target path:
1. `Check(object)` validates the supplied `InGameTool` and its pick/ownership eligibility before the input is entered.
2. `OnEnter(object)` binds the tool and owner board, resolves the world/UI cameras and EventSystem, creates pointer/raycast state, and prepares the held icon.
3. `OnUpdate()` monitors tool validity/busy state and exits the active input to `None` when the tool can no longer remain active.
4. `MouseLeftDown` dispatches to virtual `ClickAt`; `MouseRightDown` changes the BoardInput mode to `None`.
5. `ClickAt` rejects a pointer over blocking UI, resolves a plant target, applies the concrete input's `CanTarget` gate, then calls `UseOn`.
6. `FindTarget(screenPosition)` calls `IsOverUI`, then `GridManager.TryGetGridFromScreenPoint(worldCamera, screenPosition, out grid)`, `Board.TryGetGrid(column,row,out Grid)`, and reads the grid's plant target.
7. `IsOverUI` uses EventSystem pointer raycasts and blocks the UI layer (layer index 5); the exact project's Unity layer-name mapping still needs to be preserved in the reconstructed scene.

This is a plant-target tool path, not the placement-preview path. It uses the same camera-to-grid projection, but then resolves an occupied grid to its PlantEntity.

## Shovel

- Type: `Input_Shovel` (TypeDefIndex 14394).
- `InputType`: 3.
- It does not override `CanTarget`; the shared `Input_Tool` target gate applies to a resolved plant.
- `UseOn(BoardInput, PlantEntity)`: RVA `0x3F3E100`.
  1. Changes BoardInput to `None`.
  2. Calls `PlantEntity.Die()` (RVA `0x3F1F0F0`).
  3. Plays `SoundType.ShovelPlant` (enum value 17) at volume `0.5` through `AudioManager.PlaySound` (RVA `0x3EF5D8C`).
- `HeldIconName`: getter RVA `0x3F3E0C0`; preserve the native icon identifier when rebuilding the tool UI.

## Fertilizer

- Type: `Input_Fertilizer` (TypeDefIndex 14391).
- `InputType`: 5.
- `CanTarget(PlantEntity)`: RVA `0x3F3D018`; delegates to `Fertilizer.CanFertilize(plant)` (RVA `0x3F35A84`).
- The native `CanFertilize` path requires a live plant on the same owner board, a HealthComponent, and positive current/max health values. It rejects missing/destroyed plant references and missing health state.
- `UseOn(BoardInput, PlantEntity)`: RVA `0x3F3D080`; changes BoardInput to `None`, then calls `Fertilizer.Use(plant)` (RVA `0x3F35C20`).
- `Fertilizer.Use` rechecks tool/target eligibility, creates and begins the configured `FertilizerEffect`, and plays `SoundType.Fertilizer` (enum value 37) at volume `0.5`. Effect completion is handled through `Fertilizer.FinishUse` (RVA `0x3F35EA4`).
- `HeldIconName`: getter RVA `0x3F3CFD8`.

## Port integration boundary

The port now has the recovered NewPVZ level1 grid settings and a BoardRuntimeHost screen-to-grid method. The remaining tool implementation must preserve:
- EventSystem UI blocking before world target resolution.
- World camera ray -> grid coordinate -> Board.TryGetGrid -> occupied plant target.
- Distinct `CanTarget` and `UseOn` behavior for Shovel and Fertilizer.
- Mode reset to `None` on use/cancel and tool-invalid/busy exit.
- Tool effects/cooldown ownership must remain in the tool/effect adapter, not be replaced with an unconditional plant deletion or a local-only visual.

Next step: implement a shared port-side tool-target dispatcher with injected target lookup and tool actions, then add separate Shovel and Fertilizer policies and deterministic tests for UI-blocked taps, empty cells, cross-board plants, dead/full-health targets, successful use, and cancellation. Glove remains a distinct grab/move state machine and must not be collapsed into this base path.


## Port-side dispatcher implementation (2026-12-28)

Implemented in `PVZBoardToolInputDispatcher` and wired into the reconstructed NewPVZ board scene:
- The board input state now accepts all recovered enum values and retains the active context; only Shovel and Fertilizer have click behavior in this dispatcher.
- Click processing checks blocking UI first (EventSystem raycast, layer 5), projects through the recovered board camera/grid, then resolves the occupied plant via an injected `TargetResolver`.
- A plant is rejected if null, dead, removed, or owned by another board.
- Shovel exits to `None`, invokes the port lifecycle death notification, then requests its sound/effect callback. This is a port-side approximation of native `PlantEntity.Die()`, not proof of exact death/effect parity.
- Fertilizer additionally requires a live health snapshot with positive current and maximum health. It will not consume the mode unless a fertilizer effect handler has been supplied; once supplied, it exits to `None` and delegates to that handler. The original FertilizerEffect prefab/cooldown is not yet reconstructed.
- The scene shell generator binds the dispatcher to the recovered board, Main Camera, and EventSystem.

Editor tests cover shovel death/mode reset, fertilizer handler requirement and success, UI-blocked input, cross-board target rejection, missing health state, and cancellation. Static CI contract checks verify the native gates and scene wiring. These are source-level tests; a Unity Editor execution and device input test are still outstanding.

- The board now owns a live `PVZPlantEntityRuntimeHost` registry. Assigning a plant's `Board` registers it; changing boards or removing/destroying the plant unregisters it. The dispatcher uses an injected resolver when supplied, otherwise it queries this registry by the projected cell. This provides a real default target path in the reconstructed scene, but currently indexes each plant's anchor cell only; native multi-cell occupancy and overlap ordering still need parity work.


## Glove native flow and port state machine (2026-12-28)

### Native evidence recovered from ARM64 method bodies

- `Input_Glove` fields:
  - `grabbedPlant`: `0x68`
  - `preview`: `0x70`
  - `applyingMove`: `0x78`
- `Input_Glove.CanTarget` RVA `0x3F3D64C`:
  - rejects a plant whose grabbed flag at `PlantEntity+0x82` is already set;
  - calls `EntityManager.TryResolvePlantMove` (RVA `0x3F1B7E8`);
  - requires the entity manager/board movement resolution path to succeed.
- `Input_Glove.UseOn` RVA `0x3F3D740`:
  - creates a `PlacementPreview` from the grabbed plant and board context;
  - stores preview at `0x70`, grabbed plant at `0x68`;
  - sets the plant grabbed flag at `0x82`;
  - begins the preview and plays `SoundType.SeedLift` (enum value 3) at volume `0.5`.
- `Input_Glove.UpdatePointer` RVA `0x3F3DAC8`:
  - while a preview exists, asks `PlacementPreview.GetPlacementGrid` (RVA `0x3F3FC54`) for the candidate grid;
  - checks the preview's placement validity;
  - routes invalid/UI-blocked pointer positions through the highlighted-target reset path.
- `Input_Glove.ClickAt` RVA `0x3F3DD08`:
  - asks the preview for a candidate grid;
  - marks `applyingMove` while resolving and applying the move;
  - calls `EntityManager.MoveEntity` (RVA `0x3F1BBA8`) with the grabbed plant and destination grid;
  - clears the applying flag and performs move completion/cooldown cleanup.
- `Input_Glove.OnExit` RVA `0x3F3DFB0`; the complete teardown details are still being traced.

### Port implementation boundary

`PVZGloveInputRuntime` is now a distinct state machine, not a subclass/branch of the Shovel/Fertilizer click path:
- `Idle` -> `HoldingPlant` -> `PlacementReady` -> commit or cancel.
- Grab eligibility, preview creation/validation, and EntityManager move are explicit adapters (`CanResolvePlantMove`, `CreatePlacementPreview`, `UpdatePlacementPreview`, `CommitPlantMove`). This preserves the native responsibility boundaries without inventing the missing EntityManager or PlacementPreview implementation.
- It rejects UI-layer-5 pointer events before target/preview work, uses the recovered camera-to-grid projection, and uses the board-owned live plant registry for the initial grab.
- The plant host now exposes a guarded `SetBeingGrabbed` transition.
- The reconstructed scene generator creates and binds the glove runtime to the board, Main Camera, and EventSystem.
- Deterministic Editor tests cover grab, preview movement, successful move callback, cancellation, already-grabbed rejection, UI blocking, and required adapter presence.

Important limitation: the port state machine is implemented and source-contract checked, but the native `TryResolvePlantMove`, `PlacementPreview`, `EntityManager.MoveEntity`, SeedLift sound/cooldown, and exact `OnExit` teardown are not yet backed by reconstructed runtime services. No Unity Editor/device execution is claimed.
