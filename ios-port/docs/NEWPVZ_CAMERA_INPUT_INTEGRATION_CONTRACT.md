# NewPVZ camera and input integration contract

This contract separates confirmed Android evidence from implementation details that are not yet recovered. It applies to the NewPVZ scene, not the legacy Main-scene mouse camera.

## Scene binding

- The level1 scene binds `NewPVZ.CameraControl` to `Camera/Main Camera`.
- The same GameObject has Camera, AudioListener, URP additional camera data, Animator, and CameraControl.
- Its parent is `Camera`; the serialized local position is (5, -2.5, -10).
- The Animator controller is resolved to `sharedassets1.assets` path ID 6, named `Camera`. The level1 scene PPtr uses external fileID 2, resolved through the one-based external-reference table.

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
- The exact Animator bool writes and async timing are recovered from Android ARM64 state-machine instructions: Selecting() writes selecting=true, idle=false, then awaits UniTask.Delay(1000 ms); Idle() writes selecting=false, idle=true, then awaits the same 1000 ms delay. Both use CameraControl.cancellationTokenSource.Token, with ignoreTimeScale=false and cancelImmediately=false. ResetAnim(Board) clears both bools, cancels/disposes the previous source, then replaces it with a source linked to Board.GetCancellationTokenOnDestroy(). Preserve the LevelStart await order: Selecting() before Idle(). Evidence and callsites are recorded in CAMERA_ANIMATOR_PARAMETER_WRITER_EVIDENCE.json.
- ResetAnim cancellation lifecycle is now decoded: cancel and dispose the previous CancellationTokenSource, obtain Board.GetCancellationTokenOnDestroy(), create a linked CancellationTokenSource, and store it in CameraControl.cancellationTokenSource. The exact cancellation observation and exception paths inside async MoveNext still need direct verification.
- Camera shake evidence confirms a duration countdown, force-scaled offset, and restoration to the stored origin after expiry. Exact update ordering and cancellation interactions still need method-body verification.
- Android ARM64 RVAs are evidence locators only; never copy them as iOS addresses.
- The NewPVZ `InputManager` chain is pointer-to-highlight. Plant placement is a separate `BoardInput` active-input dispatch through `Input_Planting.MouseLeftDown` and `PlacementPreview.GetPlacementGrid`. Do not treat hover/highlight as placement confirmation.

## Next evidence needed

1. Decode the three streamed transition-clip curves to exact Transform properties; keep the raw curve values without guessing axes.
2. Resolve the level1 Animator external fileID 2 through the serialized externals table and validate the clip import/sample behavior in Unity Editor.
3. Recover the NewPVZ board-plane source used by `GridManager.TryGetGridFromScreenPoint`; do not substitute legacy `Board.GetPlane()`.
4. Map serialized `GridManager` / `InputManager` fields and their scene PPtrs before wiring Unity components.


## Extracted Camera clip binding evidence

The full Unity asset-analysis workflow completed successfully in run #327 (`52281831098`, commit `1faede390d4023d6e3a473ae03d4289cae619838`). Its artifact contains the Camera-specific inventory, now preserved at `ios-port/docs/CAMERA_ANIMATION_BINDING_INVENTORY.json`.

- All four controller clips were found: `idle` (path ID 2), `selecting` (4), `idleToSelecting` (3), and `selectingToIdle` (5).
- Each clip has exactly one GenericBinding: path hash `0`, attribute `1`, type ID `4` (Transform), custom type `0`; none is a PPtr or integer curve.
- No CRC32 hierarchy-path candidate was found for these bindings. The root/empty path is indicated by hash zero, but the exact animated Transform property is not established.
- The two stable clips have no streamed keys in the extracted curve report. Each transition clip has three streamed curve indices and nine keys over its one-second duration. The decoded value-array deltas are recorded in the evidence JSON.
- The three streamed values now have a high-confidence localPosition candidate: the root Transform binding has three channels; idle is (5, -2.5, -10), selecting is (9, -2.5, -10), and the serialized Camera/Main Camera local position matches idle exactly. The transition clips change only X (5 to 9 and back). This remains a candidate, not a confirmed mapping, until Unity Editor sampling verifies it. See CAMERA_ANIMATION_BINDING_INVENTORY.json.

## Remaining Camera-specific evidence

1. Verify the high-confidence root Transform.localPosition x/y/z candidate by importing and sampling the clips in Unity Editor.
2. Recover the managed `CameraControl.Selecting/Idle/ResetAnim` parameter-write callsites and cancellation-token lifecycle.
3. Reconstruct/import the controller and clips in Unity, then verify sampled transforms and transitions in the Editor before wiring the iOS runtime.


## Extracted Camera Animator parameter-writer evidence

The Android ARM64 native disassembly and matching dump.cs declaration resolve the writer to UnityEngine.Animator.SetBool(string, bool) at RVA 0x494794C.

- CameraControl.<Selecting>d__6.MoveNext() sets selecting=true and idle=false.
- CameraControl.<Idle>d__7.MoveNext() sets selecting=false and idle=true.
- CameraControl.ResetAnim(Board) clears both bools.
- LevelManager.<LevelStart>d__23.MoveNext() awaits Selecting() before Idle().

The exact native callsites, static string-cache slots, evidence provenance, and limitations are in CAMERA_ANIMATOR_PARAMETER_WRITER_EVIDENCE.json. The cancellation-token lifecycle and streamed-curve property mapping remain unresolved. All RVAs are Android-only evidence locators.


## ResetAnim cancellation-source lifecycle

Native call targets in the Android ARM64 body resolve to `CancellationTokenSource.Cancel()` (RVA 0x3ED0E10), `Dispose()` (0x3ED1204), `MonoBehaviour.GetCancellationTokenOnDestroy(Board)` (0x44FED30), and `CancellationTokenSource.CreateLinkedTokenSource(CancellationToken[])` (0x3ED1F54). The old source is cancelled and disposed before a new source linked to the Board destruction token is stored at CameraControl field offset 0x30. The full call sequence is preserved in CAMERA_ANIMATOR_PARAMETER_WRITER_EVIDENCE.json. Async MoveNext cancellation handling remains to be decoded.


## Async Camera transition timing

Both generated async state machines are now decoded. `CameraControl.<Selecting>d__6.MoveNext()` (RVA 0x3F09C94) writes selecting=true / idle=false and calls `UniTask.Delay` at 0x3F09D80. `CameraControl.<Idle>d__7.MoveNext()` (RVA 0x3F097D8) writes selecting=false / idle=true and calls `UniTask.Delay` at 0x3F098C4. Both delays use 1000 milliseconds, ignoreTimeScale=false, raw PlayerLoopTiming value 8, the current CancellationTokenSource.Token (getter RVA 0x3ED0BF8), and cancelImmediately=false. The one-second waits agree with the one-second serialized transition clips. The raw PlayerLoopTiming value is intentionally not assigned an enum name. See CAMERA_ANIMATOR_PARAMETER_WRITER_EVIDENCE.json for the full callsite inventory.


## Camera root Transform curve candidate

The serialized evidence now supports a high-confidence `Transform.localPosition` candidate: the four clips bind one root Transform (path hash 0, type ID 4, attribute 1), expose a three-component value array, and the stable clips match the serialized Camera/Main Camera local position exactly: idle (5, -2.5, -10), selecting (9, -2.5, -10). The two transition clips move only X between those values. Curve indices 0/1/2 are therefore candidate localPosition.x/y/z channels. This is not promoted to confirmed until Unity Editor import and sampled Transform values validate it.
