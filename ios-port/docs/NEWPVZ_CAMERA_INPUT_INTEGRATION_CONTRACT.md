# NewPVZ camera and input integration contract

This contract separates confirmed Android evidence from implementation details that are not yet recovered. It applies to the NewPVZ scene, not the legacy Main-scene mouse camera.

## Scene binding

- The level1 scene binds `NewPVZ.CameraControl` to `Camera/Main Camera`.
- The same GameObject has Camera, AudioListener, URP additional camera data, Animator, and CameraControl.
- Its parent is `Camera`; the serialized local position is (5, -2.5, -10).
- The Animator controller candidate is `sharedassets1.assets` path ID 6, named `Camera`. The scene PPtr uses external fileID 2; the external-file mapping still needs exact resolution before this is treated as a definitive project asset reference.

## Confirmed Animator graph

The recovered controller graph has one Base Layer and four states:

| State | Clip | Loop |
|---|---|---|
| idle | idle | yes |
| selecting | selecting | yes |
| idleToSelecting | idleToSelecting | no |
| selectingToIdle | selectingToIdle | no |

- `idle -> idleToSelecting`: parameter `selecting`, condition mode `If`, no exit-time gate.
- `selecting -> selectingToIdle`: parameter `idle`, condition mode `If`, no exit-time gate.
- The two transition states proceed to their corresponding stable state at exit time 1.
- All serialized transition durations are 0.0 seconds. Do not invent smoothing delays.

## Confirmed caller chain

`LevelManager.LevelStart(Board)` owns an async state machine that captures `CameraControl` in `<cam>5__2`. Its MoveNext calls `CameraControl.Selecting()` first and `CameraControl.Idle()` later. This is the recovered lifecycle order for the level-start sequence.

`CameraControl` declarations include:
- `Instance`: static CameraControl
- `anim`: Animator
- `parent`: Transform
- `cancellationTokenSource`: CancellationTokenSource
- `shakeDuring`, `shakeForce`: float
- `shakeOrigin`: Vector3

Methods recovered: Awake, ResetAnim(Board), Selecting(), Idle(), Update(), Shake(float during=0.1, float force=0.1).

## Porting boundary

- Keep NewPVZ camera animation separate from legacy `Mouse` / `CamaraFollowMouse` behavior.
- The Animator transition condition names are confirmed, but the exact managed statements that write those parameters and any cancellation/reset behavior are not yet recovered. Do not implement guessed parameter resets or timing.
- Camera shake evidence confirms a duration countdown, force-scaled offset, and restoration to the stored origin after expiry. Exact update ordering and cancellation interactions still need method-body verification.
- Android ARM64 RVAs are evidence locators only; never copy them as iOS addresses.
- The NewPVZ `InputManager` chain is pointer-to-highlight. Plant placement is a separate `BoardInput` active-input dispatch through `Input_Planting.MouseLeftDown` and `PlacementPreview.GetPlacementGrid`. Do not treat hover/highlight as placement confirmation.

## Next evidence needed

1. Recover exact `CameraControl.Selecting/Idle/ResetAnim` method bodies, parameter writes, and cancellation-token lifecycle.
2. Resolve level1 Animator external fileID 2 through the serialized externals table and inspect clip binding paths.
3. Recover the NewPVZ board-plane source used by `GridManager.TryGetGridFromScreenPoint`; do not substitute legacy `Board.GetPlane()`.
4. Map serialized `GridManager` / `InputManager` fields and their scene PPtrs before wiring Unity components.
