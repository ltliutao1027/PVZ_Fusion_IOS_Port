# NewPVZ BoardInput touch dispatch contract

This document defines the evidence boundary for replacing Android pointer lifecycle with iOS touch input. It does not claim that the current port implements the input modes.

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

PVZBoardInputRuntime currently models the enum and the None transition used by the recovered board-defeat flow. It does not yet implement the six concrete input modes, active-input callback dispatch, touch lifecycle, card selection, or placement preview. The existing grid placement resolver/service is a data-layer transaction, not a replacement for Unity scene BoardInput and PlacementPreview.

## Next implementation gate

Before connecting touch events to scene objects, recover the cached NewPVZ board-plane owner and remaining placement-preview state/availability gates. Then implement a platform-neutral pointer event interface and six explicit input-mode handlers, preserving separate native entry paths. Validate mode transitions and pointer-to-placement behavior with deterministic tests before scene wiring.
