# BoardHealthDisplay and serialized health UI resource evidence

Source artifact: GitHub Actions artifact `pvz-unity-assets-analysis` from run `52107708449`, commit `bdae2616c932f51f9abf7d59fb9e977c0adf6bd2`. The artifact includes the matching IL2CPP `dump.cs`, MonoBehaviour PPtr component report, UI component hierarchy report, and field-schema report. This is serialized asset / metadata evidence, not Unity Editor runtime proof.

## Native BoardHealthDisplay declaration

`dump.cs` identifies `NewPVZ.BoardHealthDisplay` as internal sealed TypeDefIndex 14258. It is a plain managed service object, not a MonoBehaviour. Its fields are:

| Field | Offset | Meaning from declared type |
|---|---:|---|
| `board` | 0x10 | owning Board |
| `targets` | 0x18 | GameEntity -> Target registry |
| `dirty` | 0x20 | dirty Target queue/list |
| `plantPool` | 0x28 | pooled PlantHealthView objects |
| `zombiePool` | 0x30 | pooled TextMeshPro objects |
| `plantPrefab` | 0x38 | PlantHealthView prefab reference |
| `zombieFont` | 0x40 | TMP_FontAsset reference |
| `uiParent` | 0x48 | UI Transform parent |
| `canvasMatrix` | 0x50 | cached Matrix4x4 |
| `disposed` | 0x90 | disposal state |

The nested `BoardHealthDisplay.Target` (TypeDefIndex 14257) stores the owner, PlantEntity / armor / shield references, registration and displayed health values, GameEntity, HealthComponent, Anchor, PlantHealthView, TextMeshPro, and queued state. Its declared operations include `Hide()` and `Detach()`.

The public method inventory includes constructor RVA `0x3EFFE88`, `Register` `0x3F04A90`, `Unregister` `0x3F03A34`, and `Dispose` `0x3F01DDC`. The ARM64 body for `Dispose` is present in the native disassembly archive and has been inspected instruction-by-instruction. After one-time metadata initialization, it checks `disposed` at offset `0x90`; if false it sets it true, enumerates `targets.Values`, invokes each Target.Detach() (RVA `0x3F04F6C`) followed by Target.Hide() (RVA `0x3F050D4`), disposes the values enumerator, clears the targets dictionary (RVA `0x358FC88`), clears the dirty List backing array and increments its version, clears plantPool and zombiePool (Stack.Clear RVA `0x2F08808`), then checks uiParent at offset `0x48`, gets its GameObject, calls SetActive(false) (RVA `0x49835F8`), and destroys that GameObject (RVA `0x4987608`). The exact order is therefore grounded in native instructions, not inferred from field names. The port mirrors this Detach-then-Hide order; its target Hide/Detach behavior remains a required injected implementation because the target's own method bodies and concrete view resources are separate unresolved units.

## Important distinction: BoardHealthSlider is not BoardHealthDisplay

The serialized MonoBehaviour inventory contains two `BoardHealthSlider` instances in `resources.assets`:

- path ID `225250`, owner GameObject `LaserUmbrellaPrefab` (GameObject path ID `45856`);
- path ID `229008`, owner GameObject `LanternUmbrellaleafPrefab` (GameObject path ID `45854`).

The matching IL2CPP class is the older/global `BoardHealthSlider : MonoBehaviour` (TypeDefIndex 860), with fields `id`, `zombieType`, `slider`, `targetValue`, and `backImage`; methods include `Awake`, `OnUpdate`, `BackUpdate`, and `UpdateSlider`. These two serialized instances belong to plant prefab GameObjects and must not be mistaken for the NewPVZ Board-owned `BoardHealthDisplay` service. Their field-schema report uses base-header fallback, so instance field values are not fully recovered.

## Concrete view and menu type declarations

The matching IL2CPP dump identifies `NewPVZ.PlantHealthView` as TypeDefIndex 14380, a MonoBehaviour with serialized references to `fillObject` (0x20), `healthFill` Image (0x28), `fillText` TextMeshProUGUI (0x30), and `healthText` TextMeshProUGUI (0x38), plus mode / shown-health state. Its declared methods are `Follow(Transform, PlantType)` RVA `0x3F390C8`, `UpdateText(int,float,float)` RVA `0x3F391A0`, and `Hide()` RVA `0x3F394E4`. The serialized asset inventory does not yet resolve an actual PlantHealthView prefab instance or the BoardHealthDisplay's assigned `plantPrefab` and `zombieFont`; therefore no view prefab or font is wired by assumption.

There are two unrelated classes named `LoseMenu` in the dump. The relevant NewPVZ class used by the NewPVZ UIManager is TypeDefIndex 14361, derives from the NewPVZ `BaseMenu`, has `TheButton restart` at 0x28 and `TheButton mainMenu` at 0x30, and declares `BindBoard(Board)` at RVA `0x3F33E78`. An older global-namespace `LoseMenu` (TypeDefIndex 2683) belongs to a different UI implementation and has a title / BoardStatistics field layout; it must not be substituted for NewPVZ.LoseMenu. The actual UIManager is TypeDefIndex 14233 and maps `MenuType.LoseMenu == 6` to a GameObject prefab through its private `menuPrefabs` dictionary, with a stack of BaseMenu instances. The analyzed export summary reports 27,745 exported files / 1.597 GB of content but zero scene files, zero prefab files, and zero AssetBundle files in this analysis input. The packaged analysis artifact contains reports and selected texture extractions, not the complete 27,745-file export. Its UI path sample includes generic resources such as `TheButton.glb` and `BigMenuBank.glb`, but neither proves the NewPVZ LoseMenu prefab or its button wiring. The original source APK's `data.unity3d` was 550,526,300 bytes; it is not included in this artifact. Therefore the existing port-side menu runtime correctly requires an explicit prefab assignment.

## UI and LoseMenu asset findings

The same artifact's UI hierarchy report covers 83 UI-related components across scene and shared resources. It resolves 47 Image sprite references. The two BoardHealthSlider MonoBehaviours above are in `resources.assets`; the two unresolved-owner entries are a shared asset component and a TMP font-like resource, not missing scene owners.

The report and its content/object-link inventories do not identify a serialized `LoseMenu` or `BaseMenu` prefab. The two Canvas roots in `level0` and the Canvas root in `level1` are scene objects, but their existence does not establish the native UIManager prefab dictionary or the LoseMenu visual hierarchy. The current `PVZBoardMenuRuntime` therefore correctly requires an explicitly assigned, verified prefab and refuses to fabricate one.

## Port-side target notification and dirty-queue boundary

The current Unity adapter now binds one PVZBoardHealthDisplayTargetRuntime to a PVZHealthComponentRuntime, its first and second armor components, and an optional PVZPlantEntityRuntimeHost. It subscribes to the port-side Health.Changed, Armor.Changed, Shield.Changed, and Plant.Moved events. Each notification raises RefreshRequested; the owning PVZBoardHealthDisplayRuntime subscribes and coalesces repeated notifications for the same target in its dirty list. TryDequeueDirty removes one pending target. The owner now also exposes a bounded ProcessDirtyQueue method and calls it from LateUpdate when a configured MonoBehaviour implements IPVZBoardHealthDisplayRefreshConsumer. A consumer returning false leaves the target pending and stops that frame's drain; with no verified consumer assigned, the queue is intentionally retained rather than silently discarded. This is a port-side frame-dispatch seam, not a recovered native renderer. Editor test source covers typed registration, movement notifications, damage-driven health/armor notifications, duplicate-notification coalescing, dequeue, consumer dispatch, retry retention, and post-dispose silence. These are source-level regression tests; they have not been executed by Unity NUnit in the current environment.

## Recovered PlantHealthView native method bodies

The ARM64 disassembly artifact `pvz-gameplay-plant-runtime-native-disassembly` from run `52200774583` contains complete instruction ranges for `PlantHealthView.Follow` (RVA `0x3F390C8`), `UpdateText` (`0x3F391A0`), and `Hide` (`0x3F394E4`), as well as `BoardHealthDisplay.Flush` (`0x3F01568`), `Register` (`0x3F04A90`), `Unregister` (`0x3F03A34`), and `BoardHealthDisplay.Target.UpdateHealthText` (`0x3F05ADC`). These are Android ARM64 instructions, not iOS binaries.

Confirmed from the `PlantHealthView.UpdateText` body:

- The `type` argument is compared against 2 and 1 to switch the fill-object and health-text visibility paths respectively. The mode is cached at offset `0x40`.
- In the type-2 path, the method obtains the Image at offset `0x28`, computes current / maximum, constrains the fill ratio to the 0..1 interval, and calls the Image fill-amount setter.
- It converts current and maximum to integer values using ARM64 float-to-integer conversion with round-toward-positive-infinity semantics, compares them against cached values at offsets `0x44` and `0x48`, and only updates the corresponding text when the cached values differ.
- The body also contains TMP text setter calls. The exact final text formatting and all localization/string-template inputs still require resolving the referenced string/global data.

Confirmed from `Follow`: it reads the supplied anchor Transform position, applies a type-dependent offset using float constants, then writes a position to the view Transform. The exact semantic mapping of the type check and the referenced constants has not yet been resolved, so the port must not hardcode a guessed plant-type rule or offset.

Confirmed from `Hide`: it resets the mode field at offset `0x40`, checks the relevant object references / active state, and deactivates the associated view object. This supports the previously recovered Target.Detach-then-Hide lifecycle.

### Additional instruction-level findings from Flush and UpdateText

A closer pass through the instruction ranges refines the earlier summary:

- `BoardHealthDisplay.Flush` first compares the current canvas matrix against its cached matrix and updates the cache when it changes. It then traverses its dirty-target collection, processes target entries through the target refresh routine, and clears the dirty list/version at the end of the pass. It also contains board/canvas and target validity checks before updating views. This confirms the native dirty collection is consumed as part of Flush, rather than being an indefinitely retained queue.
- `PlantHealthView.UpdateText` changes visibility only when the requested mode changes: mode 2 controls `fillObject`, and mode 1 controls `healthText`; the other view is hidden for the opposite mode. The mode is cached at offset `0x40`.
- For mode 2, it computes `current / maximum`, applies lower/upper bounds, and invokes Image.fillAmount. Division edge cases and comparison branches are present in native code; a port should preserve safe zero/invalid handling rather than assume an ordinary positive denominator.
- It converts current and maximum to integer display/cache values with ARM64 `FCVTPS` (round toward +infinity), stores them in `shownHealth` / `shownMaxHealth` at offsets `0x44` / `0x48`, and avoids redundant TMP updates when the relevant values are unchanged.
- For the text path, when current and maximum compare equal, the native body calls a one-value TMP SetText overload; otherwise it calls a two-value overload. This indicates distinct formatting templates/overloads, but the actual string template and localization data still need resolution.
- `PlantHealthView.Follow` resolves the supplied PlantType through a native helper and compares the result with enum value 2. That comparison selects a serialized float constant versus 1.0 as a multiplier before applying the position offset. The referenced constants and enum semantic mapping still need symbol/resource resolution; do not substitute guessed world-space offsets.

The target-side `UpdateHealthText` body is also present and reads target component state before dispatching into the display update path. The complete native call graph and field-to-component interpretation still need a focused pass. The real serialized PlantHealthView prefab, font, TMP object references, and UI parent assignment remain unresolved; therefore this evidence does not yet constitute a wired renderer.

The native methods are now available for analysis, correcting the earlier statement in this document that their bodies were absent. The owner also now rejects dirty notifications for targets no longer present in its registry, preventing a consumer that unregisters during Refresh and then declines the refresh from re-queuing a detached target. Visual refresh, view pooling/reuse, anchor following integration, and real prefab/font binding remain open tasks.

## Next evidence required

1. Resolve the remaining PlantHealthView type-to-offset constants, TMP formatting inputs, and the real PlantHealthView / TMP resource references.
2. Inspect complete resource object / prefab dependency data for the health UI and any UIManager menu prefab dictionary source.
3. Locate a real LoseMenu prefab or equivalent source asset and reconstruct its RectTransform, Image, text, button, Animator, and serialized component references before assigning it in Unity.
4. Run Unity EditMode tests and a real Editor compile. The native view method bodies are available, but their prefab/resource wiring and the real LoseMenu prefab remain unresolved.


## Target.UpdateHealthText: component-to-display field mapping

A second pass correlated the complete ARM64 body at RVA `0x3F05ADC` with the nested Target and component declarations in the same `dump.cs`. The six displayed values map as follows:

| Target display cache | Source object | Source field offset | Meaning |
|---|---|---:|---|
| `shownHealth` (Target +0x34) | `Health` (Target +0x58) | +0x18 | `HealthComponent.currentHealth` |
| `shownMaxHealth` (Target +0x3C) | `Health` (Target +0x58) | +0x1C | `HealthComponent.MaxHealth` backing field |
| `shownArmor` (Target +0x38) | `armor` (Target +0x20) | +0x38 | `ArmorComponent.Health` backing field |
| `shownMaxArmor` (Target +0x40) | `armor` (Target +0x20) | +0x18 | `ArmorComponent.maxHealth` |
| `shownShield` (Target +0x44) | `shield` (Target +0x28) | +0x38 | `ArmorComponent.Health` backing field |
| `shownMaxShield` (Target +0x48) | `shield` (Target +0x28) | +0x18 | `ArmorComponent.maxHealth` |

The method reads the HealthComponent current/max pair, then conditionally reads each armor/shield pair; a null armor or shield contributes a zero pair. Each float is converted using `FCVTPS` (round toward positive infinity), with a separate infinity comparison selecting the integer-min sentinel. It compares all six converted values with the six cached Target fields and skips the TMP update path when every value is unchanged. When a value changes, it updates the cache and dispatches to TextMeshPro formatting overload(s). The final localized string templates and exact user-facing ordering/separators are not yet resolved, so this mapping is not a completed text renderer.

This mapping is grounded by Target field offsets in TypeDefIndex 14257, HealthComponent fields in TypeDefIndex 14289, ArmorComponent fields in TypeDefIndex 14272, and the corresponding loads/stores/comparisons in the method body. It removes the earlier ambiguity about which component contributes each displayed number. The native code keeps six distinct displayed/cache values; it does not establish that armor/shield should be summed into health.

### Porting implications

- Keep health, first armor, and second armor as three independent current/max pairs; do not collapse them into one total.
- A missing armor or shield component is represented as a zero current/max pair in this method.
- Preserve positive-infinity rounding and the native no-change short circuit; truncation or rounding-to-nearest would differ.
- The port target already binds Health, FirstArmor, and SecondArmor, but its refresh consumer remains an injected seam. The next implementation unit should consume these six values and route them to a verified PlantHealthView/TMP adapter only after prefab/font references and formatting strings are resolved.


## Refresh path: plant and zombie presentation are separate

The complete `BoardHealthDisplay.Refresh(Target)` body (RVA `0x3F052E4`) clarifies the presentation split:

- It first checks `Target.Visible`; an invisible target does not proceed through view creation/update.
- For `Target.IsPlant == true`, it ensures a `PlantHealthView` exists (renting one from the plant pool or instantiating the configured `plantPrefab`), stores it on Target +0x68, reparents it under the UI parent, and calls `PlantHealthView.Follow(anchor, plantType)`. It then calls `PlantHealthView.UpdateText(type, currentHealth, maxHealth)` using the HealthComponent values.
- For the non-plant branch, it ensures a `TextMeshPro` object exists (renting/creating through `RentZombieText`), stores it on Target +0x70, and dispatches to `Target.UpdateHealthText()`. That method updates the six-value health/armor/shield text state and performs its own no-change check.
- `HudMoved(offset)` updates the target's anchor/view relationship by re-invoking `PlantHealthView.Follow` when the plant view and anchor are valid. The native display is therefore not just a static world-position label; it explicitly reacts to HUD/canvas movement.

This proves there are two different visual paths: plants use the serialized `PlantHealthView` component with Image/TMP child references; non-plants use a separately pooled world-space `TextMeshPro` object configured by `RentZombieText`. A single generic health-bar adapter would not reproduce both branches.

## Text-literal cross-check

The accompanying `stringliteral.json` contains 21,787 decoded IL2CPP string literals. Searching it for health/armor/shield labels and numeric format placeholders did not identify a literal that can be safely attributed to the six-value `Target.UpdateHealthText` call sites. The assembly calls several TMP formatting overloads through resolved method pointers, and the exact strings appear to be supplied through static references / generic TMP formatting paths rather than a plainly identifiable health-label literal in the dump. Therefore the user-facing separator, ordering, and localized template remain unconfirmed. Do not borrow unrelated literals such as the UI label `生命 {0}/{1}` or `敌方护甲：{0:F0}` as a substitute.

The static literal search is negative evidence only: it does not prove that no runtime-generated or asset-backed text exists. Resolving the exact TMP formatting templates requires mapping the static metadata references used by the four TMP call sites and/or locating the actual serialized font/text prefab assets.


## Prefab and pool contract: exact serialized fields and native rent behavior

The IL2CPP declaration for `PlantHealthView` (TypeDefIndex 14380) identifies its serialized component contract exactly:

| Field | Offset | Serialized type |
|---|---:|---|
| `fillObject` | +0x20 | GameObject |
| `healthFill` | +0x28 | Unity UI Image |
| `fillText` | +0x30 | TextMeshProUGUI |
| `healthText` | +0x38 | TextMeshProUGUI |

The `BoardHealthDisplay` declaration (TypeDefIndex 14258) separately owns:
- `plantPool` at +0x28: Stack<PlantHealthView>
- `zombiePool` at +0x30: Stack<TextMeshPro>
- `plantPrefab` at +0x38: PlantHealthView
- `zombieFont` at +0x40: TMP_FontAsset
- `uiParent` at +0x48: Transform
- `canvasMatrix` at +0x50: Matrix4x4

This is the concrete serialized/runtime contract required for a future resource reconstruction. It does not identify the asset GUID or prove that the current exported resource set contains the prefab/font object.

### RentPlantView (RVA 0x3F0541C)

The native body first checks the plant pool stack. If an item is available, it pops and returns a pooled PlantHealthView. If the pool is empty, it resolves the configured `plantPrefab`, instantiates it, and initializes the new view's transform/parent relationship and visual state before returning it. The method also contains explicit null/validity failure branches; a missing prefab is not silently replaced with a generic view.

The instantiation path initializes the view's RectTransform-like layout values and child visual objects through Unity native calls. Some of those calls are indirect engine methods and cannot be named from this stripped ARM64 listing alone. We therefore record the lifecycle and dependency, but do not infer unverified anchors, pivot, scale, or sorting settings from those calls.

### RentZombieText (RVA 0x3F05838)

The zombie path is not a PlantHealthView clone. It first pops a pooled TextMeshPro instance when available. When no pooled object exists, it creates a TextMeshPro object through the native creation path, configures its transform/renderer state, and assigns the configured `zombieFont` through the TMP font property. The method then configures text/renderer presentation properties and its parent/anchor relationship using the target's stored references. Several numeric setter arguments are visible in the ARM64 body, but their managed property names are not recoverable from the stripped call targets alone; they are deliberately not relabeled as font size, sorting order, or offsets without resolving those call targets.

### Implementation boundary now explicit

A correct resource-backed implementation needs two independently injectable resource contracts:
1. A PlantHealthView prefab containing the four serialized child references above, plus the board's UI parent and a plant-view pool.
2. A zombie TextMeshPro creation/pool factory with the actual TMP_FontAsset, target anchor binding, and the native text/renderer settings.

The current port owner uses `Stack<object>` placeholders and its refresh consumer remains an injected seam. That is lifecycle scaffolding only; it is not yet equivalent to either native rent method. Do not implement a generic fallback prefab or invent a TMP font to make the queue appear functional.


## Follow-up ARM64 method-pointer resolution: zombie TMP presentation defaults

A second pass correlated the indirect calls inside `RentZombieText` (RVA `0x3F05838`) with managed method declarations in `dump.cs`. This resolves several previously unnamed TMP calls:

| ARM64 call target | Managed method | Observed argument |
|---|---|---|
| `0x4822584` | `TMP_Text.set_font(TMP_FontAsset)` | configured `zombieFont` reference |
| `0x48230F0` | `TMP_Text.set_fontSize(float)` | `2.5` |
| `0x48234E4` | `TMP_Text.set_alignment(TextAlignmentOptions)` | integer enum value `0x202` |
| `0x4824270` | `TMP_Text.get_rectTransform()` | returned RectTransform used by subsequent native setup |

This confirms a real native font-size value of 2.5 and a raw alignment enum value of 0x202. The enum value is intentionally retained numerically here rather than assigning a symbolic alignment name without validating the exact TMP enum version and enum declaration. The returned RectTransform is further configured through engine calls; those calls still require method-pointer mapping before their arguments can be safely named as anchors, offsets, pivot, or dimensions.

The object creation path also applies transform/renderer configuration before the target anchor is bound. It is therefore not sufficient to create a bare TMP_Text and assign only its string. A faithful port needs the configured font asset, font size, alignment, transform settings, and the native target anchor behavior.

### Scope and unresolved resource identity

The method-pointer resolution improves the configuration contract, but does not resolve the actual `TMP_FontAsset` object or its material atlas. The font field is supplied by the BoardHealthDisplay instance, not embedded as a directly readable string. The actual serialized prefab/font identity still requires MonoBehaviour PPtr and asset-object reference resolution against the original Unity data files.

The six-value snapshot added in the port is a data adapter only. It must not be presented as a completed zombie TMP renderer until the native format overloads, exact string templates, and font/material references are recovered.


## Follow-up ARM64 resolution: RectTransform size and plant placement layer

A further method-pointer pass resolves the next set of native calls in `RentZombieText` (RVA `0x3F05838`) and `PlantHealthView.Follow` (RVA `0x3F390C8`).

### Zombie TextMeshPro RectTransform and SortingGroup

Immediately after `TMP_Text.get_rectTransform()` (call target `0x4824270`), the native body calls Unity's `RectTransform.set_sizeDelta(Vector2)` at `0x498C198`. The two float arguments are loaded as `5.0` and `1.0`, so the observed sizeDelta is **(5, 1)**.

The same creation path obtains a SortingGroup and configures it through these resolved managed calls:

| Call target | Managed method | Observed argument |
|---|---|---|
| `0x49AC204` | `SortingGroup.set_sortingLayerName(string)` | string reference loaded from native static data; literal not yet resolved |
| `0x49AC304` | `SortingGroup.set_sortingOrder(int)` | `100` |
| `0x49AC384` | `SortingGroup.set_sortAtRoot(bool)` | `true` |

The target calls are confirmed by the matching UnityEngine.Rendering.SortingGroup declarations in `dump.cs`. Do not invent the sorting-layer string. This evidence adds a concrete RectTransform dimension and SortingGroup policy to the zombie TMP creation contract, but does not identify the font asset/material atlas or all remaining transform settings.

### PlantHealthView.Follow: semantic branch

The helper at `0x3EFB2E4` resolves to `PlantType.GetPlaceLayer(PlantType)`. The returned value is compared with `2`. The `NewPVZ.PlaceLayer` declaration in `dump.cs` defines value 2 as **Pumpkin** (with Land=0, Water=1, Pot=3, Fly=4, LilyPad=5).

Therefore the native multiplier branch is precisely:
- `GetPlaceLayer(type) == PlaceLayer.Pumpkin`: use the serialized/static float loaded from native data address `0xCF3F98`;
- all other place layers: use `1.0`.

The method reads the supplied anchor Transform.position, applies the selected multiplier to the offset components (one component is zero; the remaining component uses a second static float loaded from `0xCF3BBC`), and writes the resulting position to the view Transform. The two float values themselves are not present as decoded literals in this disassembly listing, so their numeric values and coordinate-axis interpretation must remain unresolved until the matching native data segment or serialized source is recovered. The branch meaning is now established; the actual offset is not.

### Porting boundary

Do not approximate Pumpkin placement with a guessed plant-name list: use the recovered `GetPlaceLayer` semantic when implementing the adapter. Do not hardcode either static offset value until it is extracted from the correct binary data segment. For zombie TMP, preserve sizeDelta (5,1), sorting order 100, and sortAtRoot=true, while keeping the sorting-layer name unresolved.


## Instruction-level refinement: health view and zombie TMP anchoring

A register/dataflow pass over the complete method bodies refines the coordinate and parenting contract.

### PlantHealthView.Follow coordinate axis

In `PlantHealthView.Follow` (RVA `0x3F390C8`), the anchor position is read through `Transform.get_position` and later written through `Transform.set_position`. The SIMD register flow shows:
- anchor X is copied unchanged;
- anchor Z is copied unchanged;
- only anchor Y receives an additive offset;
- the additive offset is the static float loaded from native data address `0xCF3BBC`, multiplied by the previously selected factor;
- the factor is the static float at `0xCF3F98` only when `PlantType.GetPlaceLayer(type) == PlaceLayer.Pumpkin`, otherwise exactly 1.0.

Thus the native placement rule is a **world-position Y offset only**, with a Pumpkin-specific multiplier. Neither static float's numeric value is present in the disassembly text because both are loaded from the ELF data segment; they remain unresolved pending the matching binary data bytes. This rules out changing X/Z or applying a generic vector scale.

### Zombie TMP anchor parenting and Y offset

The tail of `RentZombieText` (RVA `0x3F05838`) resolves further:
- `TMP_Text.get_transform()` is called on the created TMP object.
- The target's Anchor Transform is read from Target +0x60.
- The TMP Transform is parented to that Anchor using `Transform.SetParent(parent, worldPositionStays: true)` (RVA `0x498D668`).
- The anchor's world position is read, and the TMP Transform receives a world position with X and Z unchanged and Y increased by the static float loaded from `0xCF3E58`.
- The final world-position write is `Transform.set_position(Vector3)` (RVA `0x498CCF0`).

This is a separate zombie-label anchor offset from the PlantHealthView offset at `0xCF3BBC`; do not reuse one for the other. The numeric value at `0xCF3E58` remains unavailable without the ELF data segment.

### Updated unresolved constants

| Native data address | Use | State |
|---|---|---|
| `0xCF3F98` | Pumpkin-only multiplier in PlantHealthView.Follow | address confirmed; float value unresolved |
| `0xCF3BBC` | PlantHealthView world Y offset before multiplier | address and Y axis confirmed; float value unresolved |
| `0xCF3E58` | Zombie TMP world Y offset from target Anchor | address and Y axis confirmed; float value unresolved |
| static reference loaded at `0x4E7D828` | SortingGroup sorting-layer name | object reference path observed; actual string unresolved |

The current disassembly archive contains method instructions and IL2CPP metadata, but not the ELF data segment bytes needed to decode these static floats or the referenced managed string object. No numeric substitutes are introduced.
