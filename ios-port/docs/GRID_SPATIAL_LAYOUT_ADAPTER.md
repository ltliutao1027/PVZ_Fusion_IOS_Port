# Grid spatial layout adapter

PVZGridSpatialLayout is the world-space projection for NewPVZ.GridManager (TypeDefIndex 14218), not the legacy Mouse board mapper.

## Native behavior recovered from Android ARM64

- gridStart is the first cell's starting corner.
- Column direction uses the sign of columnDirection.x; zero defaults to +X.
- Row direction uses the sign of rowDirection.y; zero defaults to -Y.
- Both native coordinate helpers use abs(cellWidth), with a minimum width of 0.0001.
- World-to-cell conversion computes signed distance from gridStart, divides by the effective cell width, and floors the result (ARM64 FCVTMS). Exact boundaries therefore map to the next cell.
- GetPositionFromGrid returns the cell center: gridStart + direction * (index + 0.5) * effective width.
- GetBoundsFromGrid is centered on that position and uses the effective cell dimensions.

The current C# adapter now matches these world-space rules, including negative/zero serialized widths and the minimum-width fallback.

## Screen-point input path

InputManager.UpdateMouseGrid reads the pointer position, calls GridManager.TryGetGridFromScreenPoint, stores the nullable grid coordinate, and UpdateGridView forwards it to SetHighlightedGrid. This is a hover/highlight path, not proof of a plant-placement click.

### Recovered TryGetGridFromScreenPoint flow

Focused Android ARM64 native disassembly was completed in workflow run #2 (artifact `pvz-camera-pointer-native-disassembly`). GridManager.TryGetGridFromScreenPoint is at RVA `0x3ef8958`.

The recovered control flow is:

1. Initialize the out grid to its default value.
2. Reject a null camera.
3. Read the camera pixelRect and reject screen points outside that rectangle.
4. Call Camera.ScreenPointToRay to construct a world-space ray.
5. Intersect the ray with the board plane. Reject a near-parallel ray and intersections at or behind the ray origin (the computed ray parameter must be positive).
6. Convert the intersection point's world X/Y through GridManager.GetColumnFromX and GetRowFromY (RVA 0x3ef85c4 and 0x3ef8668).
7. Reject negative coordinates and coordinates greater than or equal to the configured column/row counts; otherwise pack the column and row into the out Vector2Int and return true.

This confirms that the NewPVZ screen-input path is camera- and board-plane-based, not a fixed screen-to-grid formula. The native code also normalizes the ray direction when its magnitude exceeds Unity's small-vector threshold before the plane intersection calculation.

The ray/plane arithmetic is now recovered in more detail: it uses the ray origin and direction, a plane normal and distance, rejects a near-zero denominator, computes t = -(dot(normal, origin) + distance) / dot(normal, direction), and accepts only t > 0. The plane coefficients are loaded from a cached managed Plane object; the method also normalizes the ray direction when its magnitude exceeds Unity's small-vector threshold. Important type boundary: the previously examined `Board.GetPlane()` at RVA `0x21863f0` belongs to the legacy global `Board` type (TypeDefIndex 846), not `NewPVZ.Board` (TypeDefIndex 14255) or `NewPVZ.GridManager` (TypeDefIndex 14218). The legacy Board fields `plane`, `planeRoof`, and `background` therefore do **not** establish the source of the plane coefficients used by NewPVZ.GridManager. The NewPVZ.GridManager declaration has no managed Plane field; its native screen-point method loads plane data through a separate runtime/static path that still needs to be traced. Do not attribute the legacy Board.GetPlane lifecycle to NewPVZ or hard-code a plane height/normal. The exact tolerance constants and all pixelRect edge inclusivity details should also remain implementation details to verify rather than guessed values. Do not substitute a hard-coded plane or invent a board depth until those fields are traced.

### InputManager lifecycle and call chain (focused artifact run #3)

The expanded focused extraction completed successfully in workflow run #3 (artifact `pvz-camera-pointer-native-disassembly`, created 2026-12-27). It includes the complete native bodies for InputManager's lifecycle and pointer-grid methods, plus the NewPVZ GridManager projection method.

The managed declaration for `NewPVZ.InputManager` (TypeDefIndex 14225) confirms:
- `Instance`: static singleton.
- `theMouseGrid`: `Nullable<Vector2Int>`, instance offset `0x20`.
- `mainCamera`: `Camera`, offset `0x30`.
- `gridManager`: `GridManager`, offset `0x38`.

Native lifecycle and call chain:
1. `InputManager.Awake()` (RVA `0x3efb41c`) assigns the singleton instance.
2. `InputManager.Start()` (RVA `0x3efb474`) resolves `Camera.main` into `mainCamera` and obtains `GridManager.Instance` into `gridManager`.
3. `InputManager.Update()` (RVA `0x3efb4f0`) calls `UpdateMouseGrid()` (RVA `0x3efb508`), then `UpdateGridView()` (RVA `0x3efb6dc`).
4. `UpdateMouseGrid()` resets the nullable grid, reads the pointer position, and calls `GridManager.TryGetGridFromScreenPoint(mainCamera, pointerPosition, out grid)`. On success it stores the returned nullable grid in `theMouseGrid`.
5. `UpdateGridView()` forwards the nullable grid to `GridManager.SetHighlightedGrid()` (RVA `0x3ef7e7c`). `OnDisable()` clears the stored nullable grid and refreshes the view.

This is now a fully confirmed **pointer-to-highlight** chain. It still does not prove that a pointer press commits a plant placement; placement input must be traced separately.

### Planting and fusion input path (focused artifact run #4)

The expanded focused extraction completed successfully in workflow run #4 (artifact ID `17985331401`, commit `08a3629`). It contains 468 native methods, including the NewPVZ.BoardInput state dispatcher, card pointer handler, planting input, fusion shortcut input, placement preview, zombie placement, and glove input.

Confirmed managed/native entry points:
- `NewPVZ.Game.BoardInput.OnUpdate()`: RVA `0x3f39e4c`. It dispatches update to the active input object through the active input slot; the native body also polls mouse-button transitions and dispatches the corresponding virtual input callbacks.
- `BoardInput.ChangeInputType(InputType, object)`: RVA `0x3f355e8`. This is the input-mode transition entry point used by card selection and input subclasses.
- `Input_Planting.MouseLeftDown(BoardInput)`: RVA `0x3f3b0b8`. It immediately delegates to `Input_Planting.PlaceAtScreenPoint` at RVA `0x3f3b0e4`.
- `Input_Planting.PlaceAtScreenPoint` calls `PlacementPreview.GetPlacementGrid(screenPosition, out PlantType)` at RVA `0x3f3fc54`. It rejects missing preview/grid results and runs additional state/availability checks before dispatching the selected plant placement path. The final placement operation calls `EntityManager.CreatePlant(Board, PlantType, column, row)` at RVA `0x3f14d70`. Its downstream fusion/occupancy behavior is not yet fully decoded.
- `Input_FusionShortcut.MouseLeftDown`: RVA `0x3f3d430`, delegates to its own `PlaceAtScreenPoint` at RVA `0x3f3d45c`. That path obtains a placement grid, checks the shortcut/target state, and invokes `EntityManager.CreatePlant` at RVA `0x3f14d70` before clearing/changing the input mode.
- `PlacementPreview.GetPlacementGrid(Vector2, out PlantType)` at RVA `0x3f3fc54` is shared by normal plant placement and the fusion shortcut path. It checks pointer/UI and preview state before returning a grid; do not replace this with the hover-only `InputManager.theMouseGrid`.
- `Input_Planting_zombie.MouseLeftDown` at RVA `0x3f3a300` follows a separate preview/grid validation path and calls `EntityManager.CreateZombie(Board, ZombieType, column, row)` at RVA `0x3f1c404`.
- `Input_Glove.ClickAt` at RVA `0x3f3dd08` is a separate plant-pickup/move interaction and uses its own target/board path.

Important distinction: the card's `OnPointerDown` handler (RVA `0x3f35478`) is the card selection route; it validates card availability/cooldown and transitions BoardInput to the selected input type. The world placement click is then handled by the active `Input_Planting` object's `MouseLeftDown`, not by treating card pointer-down as the final placement event.

This recovers the key screen-touch-to-placement entry path, but not yet the complete semantic contract for the final grid helper, plant occupancy/fusion resolution, or the exact scene object that supplies the board plane. The next focused extraction will include `EntityManager.TryGetFusionResult` (RVA `0x3f1af40`), `CreateResolvedPlant` (RVA `0x3f1b130`), `CreatePlant`, `TryResolvePlantMove`, `MovePlant`, and the NewPVZ `Grid`/`Board` methods. This is needed to distinguish direct placement, replacement, fusion-result lookup, and moving-plant behavior.

The method code is Android ARM64 analysis evidence and must be mapped to the iOS Unity runtime rather than copied as platform machine code.

### Remaining plane-source uncertainty

The expanded 4096-byte window did not by itself establish the serialized scene Transform or component that creates the plane coefficients. In the NewPVZ projection method, the coefficients are loaded through a cached runtime/static object path; the NewPVZ GridManager managed declaration has no Plane field. The old global `Board.GetPlane()` remains a different type and must not be treated as its initializer. Keep the plane source unresolved until the static object references and scene component assignment are mapped.

### Integration boundary

An iOS adapter should accept the actual Unity Camera and screen-space touch position, preserve the camera pixelRect rejection, use the same camera ray and board-plane intersection, then delegate to the existing world-to-grid mapper. Keep pointer hover/highlight separate from plant-placement confirmation until the click/placement call chain is independently recovered.

## Scope and validation

Do not use the legacy Mouse constants (-5.6, 1.35, etc.) for NewPVZ.GridManager. NewPVZ uses configurable gridStart, directions, gridSize, and widths. The EditMode tests cover world-space formula parity; CI's Python checks are static only. Unity compilation, EditMode execution, and device-side touch coordinate validation still require a Unity Editor/iOS validation pass.

### Board plane source trace (2026-12-27)

The focused artifact also contains the Board TypeDefIndex 846 declaration and the full GetPlane native method body. The managed declaration confirms these serialized/runtime fields:

- `Board.plane`: `List<Transform>`, field offset `0x1F8`.
- `Board.planeRoof`: `List<Transform>`, field offset `0x200`.
- `Board.background`: `GameObject`, field offset `0x228`.
- `Board.GetPlane()`: RVA `0x21863F0`.

In the native GetPlane body, the method clears/rebuilds the `plane` and `planeRoof` collections and accesses the `background` object while discovering scene components. This makes the Board plane/roof Transform collections and background hierarchy the next concrete scene-data targets to inspect. It does **not yet prove** that either Transform collection directly supplies the cached `UnityEngine.Plane` coefficients used by GridManager; keep that relationship unconfirmed until the relevant transform-to-plane construction and assignment are traced.

### Native static-reference trace refinement (ARM64 artifact 17985331401)

A second pass over the full `TryGetGridFromScreenPoint` body confirms that the cached plane coefficients are not loaded from a `GridManager` instance field:

- The method begins with an IL2CPP class-initialization guard associated with a static storage slot at image-relative address `0x4E7B6C0`.
- The plane-related coefficient path separately checks a one-time initialization byte and then loads a static object reference through image-relative slot `0x4E7B918`.
- It dereferences that object and reads a vector-like triplet from an object region at offset `0xB8`; a related fallback/normalization branch references the same static slot.
- The resulting three coefficients feed the ray/plane denominator and numerator arithmetic; the fourth plane coefficient is carried in the stack-local plane representation built earlier in the method.

These are useful native data-flow anchors, but the dump does not yet map `0x4E7B918` to a managed declaring type/field name or to a specific serialized scene component. Do not label it as `Board.plane`, `Board.background`, a Transform, or any other concrete owner without resolving the IL2CPP static-field metadata and its initialization path. The managed `NewPVZ.GridManager` declaration still contains no Plane field, and the legacy global `Board.GetPlane()` remains unrelated evidence until a direct reference is established.

Next reverse-engineering step: map the static storage slot back to the IL2CPP type/field using the binary's global metadata and registration tables, then follow its initializer to the scene object or transform that supplies the coefficients. Only after that mapping should the iOS scene adapter own/cache the plane.

### Cross-method static owner discrimination (artifact 17985331401)

A follow-up comparison of the full native bodies narrows the cached plane path but does not yet name its managed owner:

- `GridManager.TryGetGridFromScreenPoint` (RVA `0x3EF8958`) resolves the class-reference slot at image-relative `0x4E7B918`, then reads the shared vector data through the object/class static-data path at offset `0xB8`. The same slot is used by the near-parallel fallback branch.
- `GridManager..ctor` (RVA `0x3EF9ABC`) uses that same slot and copies vector components from the data region at offsets `0x00/0x08`, `0x3C/0x44`, and `0x24/0x2C` into its serialized grid-start and direction fields. This is direct evidence that the shared data is a constructor-time source for the grid geometry, not merely a raycast temporary.
- `PlacementPreview.UpdateMouseSize` (RVA `0x3F3F934`) reads the same shared data path and consumes three adjacent floats at offsets `0x00/0x04/0x08` in its fallback branch. This ties preview sizing and screen projection to the same static provider.
- The NewPVZ `Board.Awake` body (RVA `0x3EFFBDC`) initializes its own `Board.Instance` through a different class-reference slot (`0x4EB6DA0` in this artifact). Therefore the `0x4E7B918` reference must not simply be relabeled as the NewPVZ Board singleton based only on proximity or shared use.
- The managed `NewPVZ.Board` declaration has a `SceneCamera` instance property at offset `0xB8`, while `BoardPlantingBoundary` is a separate disposable helper with only a `GameObject view` field. Neither declaration, by itself, explains the static vector block read by the grid constructor.

The strongest supported conclusion is now: a shared managed static provider supplies the grid geometry vectors and the preview/projection plane-related coefficients; its declaring type and initializer are still unresolved. The old global `Board.GetPlane()` and the NewPVZ `Board.Instance` assignment are both distinct evidence paths. Do not wire either as the provider until the class-reference slot is mapped to its TypeDef and the static data layout is confirmed.

Next extraction target: resolve the class-reference slot `0x4E7B918` against the IL2CPP code/metadata registration tables (including class pointer order and static field storage), then inspect its `.cctor` and every writer to its static data. The constructor reads prove the provider also owns the grid origin/axis vectors, so this mapping should recover more than just a plane normal.


### Static-slot scan confirmation (2026-12-28, isolated trace run #2)

The optimized isolated scan completed successfully from the preserved native binary/metadata pair (workflow run #2, commit `257613718cf551ba3117b6973454a765e5c35426`; artifact `pvz-il2cpp-static-slot-trace`, ID `18019035014`).

- The report parsed 105,460 managed method declarations and recorded 966 exact ADRP-page plus memory-displacement references to image-relative slot `0x4E7B918`.
- The relevant mapped call sites are:
  - `GridManager.TryGetGridFromScreenPoint`, method RVA `0x3EF8958`; references at `0x3EF8A88`, `0x3EF8A9C`, and `0x3EF8B3C`.
  - `GridManager..ctor`, method RVA `0x3EF9ABC`; references at `0x3EF9AD8` and `0x3EF9AEC`.
  - `PlacementPreview.UpdateMouseSize`, method RVA `0x3F3F934`; references at `0x3F3FACC` and `0x3F3FAE0`.
- The surrounding instructions show the same slot being loaded in all three relevant methods. This independently reproduces the previously observed shared-provider access path and confirms the method ownership mapping for these call sites.
- The 966 total references are not 966 independent semantic consumers: many are repeated class/static-data access sequences in generated methods. Use the mapped method names and focused instruction windows, not the raw count, to infer behavior.

This scan still does **not** identify the declaring TypeDef, static field name, or the code that writes/initializes the static data. The current report contains method names and short instruction windows only; it does not include the full Il2CppDumper metadata outputs needed for a static-field owner resolution. Do not promote the shared-provider conclusion to a concrete managed owner yet.

Next step: extend the isolated workflow artifact to preserve `dump.cs`, `script.json`, and `il2cpp.h` alongside the xref report. Use those outputs with the preserved `global-metadata.dat` and native registration structures to map the class-reference slot to a TypeDef/static-field layout, then identify its `.cctor` and static-field writers.


### Static slot owner resolution correction (2026-12-28, run #3 artifact)

The expanded artifact now includes the Il2CppDumper `script.json`, `dump.cs`, and `il2cpp.h`. Combining `script.json` with the ELF dynamic relocation table resolves the previously unnamed slot:

- Image-relative slot `0x4E7B918` has an `R_AARCH64_RELATIVE` relocation whose addend is `0x4FBCC88`.
- Il2CppDumper `script.json` identifies address `0x4FBCC88` as `UnityEngine.Vector3_TypeInfo` (`UnityEngine_Vector3_c*`).
- Therefore `0x4E7B918` is the global TypeInfo pointer for `UnityEngine.Vector3`, not a NewPVZ-owned geometry provider and not a pointer to a cached managed `Plane` object.
- In the native sequences, dereferencing the TypeInfo pointer and then reading offset `0xB8` accesses the IL2CPP class's `static_fields` pointer. It is not evidence of a `Plane` instance field at offset `0xB8`.

The managed declaration for `UnityEngine.Vector3` (TypeDefIndex 11341) confirms these static readonly fields and offsets in its static data:
- `zeroVector`: `0x00`
- `oneVector`: `0x0C`
- `upVector`: `0x18`
- `downVector`: `0x24`
- `leftVector`: `0x30`
- `rightVector`: `0x3C`
- `forwardVector`: `0x48`
- `backVector`: `0x54`
- `positiveInfinityVector`: `0x60`
- `negativeInfinityVector`: `0x6C`

This also explains the exact offsets previously seen in `GridManager..ctor`: static-data reads at `0x00`, `0x3C`, and `0x24` correspond to `Vector3.zero`, `Vector3.right`, and `Vector3.down`. The constructor's default grid basis is therefore supported as zero origin, +X column direction, and -Y row direction (serialized scene values may still override these fields).

**Supersedes the earlier interpretation** that slot `0x4E7B918` identified a custom shared geometry provider or a cached Plane object. The slot is now conclusively mapped to UnityEngine.Vector3 TypeInfo. The exact Vector3 static member(s) consumed by the projection and preview methods, and the construction/source of the Plane coefficients, still require full instruction-window decoding. Do not infer a specific plane normal or scene Transform from this TypeInfo mapping alone.

Next step: extract the complete native bodies for `GridManager.TryGetGridFromScreenPoint`, `GridManager..ctor`, and `PlacementPreview.UpdateMouseSize` with their literal static-data offsets; then trace the actual `Plane` constructor/assignment and its scene owner separately. The slot owner question is resolved; the plane-source question is not.


### Projection plane source resolved by full ARM64 instruction flow (2026-12-28)

A direct disassembly of the preserved `libil2cpp.so` at `GridManager.TryGetGridFromScreenPoint` (RVA `0x3EF8958`) resolves the earlier plane-source uncertainty:

- The method reads `UnityEngine.Vector3.forwardVector` from `Vector3` static data offset `0x48` (three floats at `0x48/0x4C/0x50`), normalizes it when its magnitude exceeds the Unity epsilon threshold, and uses it as the plane normal. This is the +Z axis.
- The fallback branch reads `Vector3.zeroVector` at static offset `0x00`; it is only reached when the normal magnitude is below the threshold.
- The method reads the current `GridManager.gridStart` instance vector (field offset `0x38`, components at `0x38/0x3C/0x40`) and combines it with the camera ray origin/direction.
- The floating-point sequence computes the ray/plane intersection parameter as `t = dot(normal, gridStart - rayOrigin) / dot(normal, rayDirection)`, then rejects non-positive `t`. Thus the plane is defined at runtime by the configured `gridStart` point and the +Z normal; there is no evidence here of a separately cached `Plane` instance or a scene Transform supplying hidden plane coefficients.

This supersedes the older notes that described a cached managed Plane object and an unresolved external plane owner. The remaining scene-data task is to recover the actual serialized `GridManager.gridStart` value and verify the NewPVZ scene's camera orientation/depth against it; do not hard-code a numeric Z coordinate without the scene serialization.

The same native constructor evidence confirms defaults of `gridStart = Vector3.zero`, `columnDirection = Vector3.right`, and `rowDirection = Vector3.down`. These are constructor defaults, not proof that the scene leaves the serialized fields unchanged.


### Full-body extraction and scene-data boundary (2026-12-28)

The reproducible full-method extraction completed in isolated trace workflow run #5 (artifact `18019295575`). It contains complete ARM64 bodies for:
- `GridManager.TryGetGridFromScreenPoint` (`0x3EF8958..0x3EF8C80`)
- `GridManager..ctor` (`0x3EF9ABC..0x3EF9BE8`)
- `PlacementPreview.UpdateMouseSize` (`0x3F3F934..0x3F3FC54`)

The disassembly confirms the projection method's plane basis is `Vector3.forward` and its point is `GridManager.gridStart`; the normal-length fallback reads `Vector3.zero`. The denominator's near-zero guard follows Unity's `Mathf.Approximately(denominator, 0)` pattern (relative factor `1E-06` and `8 * Mathf.Epsilon` floor). The preview method's `Vector3` static-data read is a zero-vector fallback for its size calculation, not evidence of a separate board geometry provider.

The scene reconstruction artifact identifies the NewPVZ `GridManager` MonoBehaviour on `level1/GameAPP` (scene object path ID 24; script reference resolves to `GridManager`). However, that component's serialized read was marked `read_check_disabled` with `Expected to read 196 bytes, but only read 32 bytes`. Therefore the actual serialized `gridStart`, grid dimensions, and cell widths are still unavailable from the current parsed scene report. The scene reconstruction also explicitly is not a Unity Editor runtime capture.

Implementation update: `PVZGridScreenProjection` now constructs `new Plane(Vector3.forward, layout.GridStart)` internally, retaining pixelRect rejection, camera ray projection, positive intersection distance, and world-to-grid conversion. Its static contract test now checks this recovered plane definition. Repository validation workflow run #559 passed, including the NewPVZ screen projection contract.

Next task: recover the `level1` GridManager MonoBehaviour raw serialized payload with a parser path that can read its 196-byte field layout, or recover its field values from the original Unity scene bundle. Do not substitute constructor defaults for serialized values. Once those values are recovered, wire the projection adapter into the board input path and add a deterministic test for a non-zero gridStart/Z plane.


### NewPVZ level1 GridManager serialized values recovered (2026-12-28)

The focused raw-payload workflow completed successfully (run #1, artifact `18017664834`). It exported the full 196-byte MonoBehaviour payload for `level1/GameAPP`, component path ID 24. The IL2CPP bridge confirms the script identity is `NewPVZ.GridManager` (TypeDefIndex 14218). Although UnityPy's typetree read had been marked `read_check_disabled`, `get_raw_data()` returned the complete 196 bytes; the payload was decoded in declaration order against the matched field schema.

Actual serialized board configuration:
- `gridStart = (0, 0, 0)`
- `columnDirection = (1, 0, 0)`
- `rowDirection = (0, -1, 0)`
- `gridSize = (10, 5)`
- `columnWidth = 1.0`
- `rowWidth = 1.2`
- `showGrid = true`
- `gridLineWidth = 0.0`

The serialized `groundView` and `mapPrefab` PPtrs are also preserved in the decoded record. All serialized values and raw offsets are recorded in `ios-port/docs/NEWPVZ_GRIDMANAGER_LEVEL1_SERIALIZED.json`.

The port now carries these settings into `PVZBoardRuntimeHost` as serialized configuration. The host builds `PVZGridSpatialLayout` during Awake and exposes `TryGetGridFromScreenPoint`; the evidence-based scene shell generator configures the same 10×5, 1×1.2 layout. Editor tests now cover the recovered first/last cell centers, edge rejection, camera ray projection onto Z=0, and the board-host integration. Static repository validation is being run for these changes.

This resolves the prior scene-data blocker: constructor defaults are no longer being substituted for the original scene's actual grid settings.


### NewPVZ level1 camera projection values recovered (2026-12-28)

The same serialized scene report confirms the camera used by the NewPVZ board:
- Root `Camera` transform is identity.
- Child `Main Camera` local position is `(5, -2.5, -10)`, local rotation is identity.
- Camera is orthographic with size `4.5`, near clip `0.3`, far clip `1000`, full normalized viewport.
- The evidence-based scene generator now sets these camera values instead of relying on Unity's default orthographic size.

With the recovered `gridStart=(0,0,0)` plane, the screen-center ray intersects at world `(5,-2.5,0)`, which maps to grid cell `(5,2)`. The BoardRuntimeHost Editor test now exercises that exact camera pose and expected cell.
