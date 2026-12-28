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

This is deliberately not described as a completed PlantHealthView renderer. The dump exposes only the signature UpdateText(int type, float current, float maximum) and serialized Image/TMP fields. It does not reveal the method body, the meaning of type / mode, number formatting, fill animation behavior, follow/anchor positioning rules, or the actual prefab references. The refreshed native disassembly archive contains the Target.Hide call site that invokes PlantHealthView.Hide, plus branches/call sites targeting PlantHealthView.Follow and UpdateText. It still does not include those three method bodies, so their exact visual semantics remain unresolved. Consequently the dirty queue is now a port-side notification boundary, while visual refresh, view pooling/reuse, anchor following, and real prefab/font binding remain open tasks. Implementing those details from field names alone would invent game behavior.

## Next evidence required

1. Recover the concrete target-specific event unsubscription / Hide / Detach implementations and the real PlantHealthView / TMP resource references.
2. Inspect complete resource object / prefab dependency data for the health UI and any UIManager menu prefab dictionary source.
3. Locate a real LoseMenu prefab or equivalent source asset and reconstruct its RectTransform, Image, text, button, Animator, and serialized component references before assigning it in Unity.
4. Run Unity EditMode tests and a real Editor compile. The disposal owner now follows the recovered method body, while target rendering and the real LoseMenu prefab remain resource-dependent.
