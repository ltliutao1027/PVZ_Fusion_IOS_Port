# NewPVZ BoardInput touch dispatch contract

This document defines the evidence boundary for replacing Android pointer lifecycle with iOS touch input. The current port has a partial Shovel/Fertilizer click dispatcher; it does not yet reproduce the complete native BoardInput lifecycle.

## Recovered mode values

| Value | Mode |
|---:|---|
| 0 | None |
| 1 | Planting |
| 2 | Planting_zombie |
| 3 | Shovel |
| 4 | Glove |
| 5 | Fertilizer |
| 6 | FusionShortcut |

## Confirmed dispatch path

- BoardInput.OnUpdate dispatches update to the active input object and polls mouse-button transitions before invoking active input callbacks.
- BoardInput.ChangeInputType(InputType, object) is the mode transition entry point.
- Card OnPointerDown validates selection/availability and changes active input mode; it is not the final world-placement action.
- Input_Planting.MouseLeftDown calls PlaceAtScreenPoint, which asks PlacementPreview.GetPlacementGrid to validate screen point and plant type before entity creation.
- Fusion shortcut, zombie planting, and glove interactions use separate active-input implementations.

## Touch adaptation requirements

1. Keep pointer movement, touch-down, and touch-up distinct. Drag-versus-tap arbitration is not yet fully recovered.
2. Keep hover/highlight (InputManager.UpdateMouseGrid -> GridManager.SetHighlightedGrid) separate from placement confirmation.
3. Keep card selection separate from board placement. A selected card changes active input mode; a later world touch is handled by that mode.
4. Keep separate handlers for Planting, Planting_zombie, Shovel, Glove, Fertilizer, and FusionShortcut.
5. Do not commit a plant from a hover result. Re-run placement-preview validation at touch-down and retain native state/availability checks.
6. Do not use legacy Mouse coordinate constants for NewPVZ. NewPVZ uses camera ray projection and a cached board plane whose exact source remains unresolved.

## Current port implementation boundary

PVZBoardInputRuntime now accepts all recovered enum values and retains the active context. PVZBoardToolInputDispatcher is wired into the reconstructed board scene and implements a shared screen-click path for Shovel and Fertilizer: UI-layer-5 blocking, camera-to-grid projection, same-board live plant lookup, mode reset, shovel death notification, and an injected fertilizer effect callback. The board keeps a live registry of plant runtime hosts by anchor cell. This remains a partial adapter: no native BoardInput.OnUpdate loop, card selection, drag/touch lifecycle, original tool cooldown/effect prefab, multi-cell occupancy, or six-mode parity is claimed. Planting, Planting_zombie, and FusionShortcut remain unimplemented. Glove now has a separate grab/preview/commit state machine with default board-owned source eligibility, in-bounds preview positioning, and logical/Transform move commit. These are conservative port adapters, not full native parity: native component/type eligibility, preview UI and occupancy rules, movement animation, EntityManager side effects, and cooldown remain outstanding. The existing grid placement resolver/service is a data-layer transaction, not a replacement for Unity scene PlacementPreview.

## Next implementation gate

Next, finish semantic mapping of the native TryResolvePlantMove component/type gates and PlacementPreview destination rules, then implement native-equivalent movement side effects and OnExit teardown. In parallel, recover the cached NewPVZ board-plane owner and remaining placement-preview state/availability gates; then implement Planting, Planting_zombie, and FusionShortcut as distinct handlers. Finally add a native-style active-input update/touch lifecycle and test it in Unity Editor before device validation.
