# Plant Runtime Instantiation Contract (Recovered)

## Scope and confidence

This document records the NewPVZ runtime contract recovered from IL2CPP metadata, focused Android ARM64 disassembly, and the existing Unity asset-analysis artifact. It deliberately separates confirmed metadata from behavior that still requires native-body/disassembly verification. Exported preview JSON objects and GLB candidates are not, by themselves, proof of the original runtime GameObject references or their serialized PPtrs.

## Confirmed native types

- `EntityManager` (TypeDefIndex 14314) owns:
  - `plantPrefabs: Dictionary<PlantType, GameObject>` at field offset `0x10`
  - `plantPreviews: Dictionary<PlantType, Sprite>` at `0x18`
  - `plantDatas: Dictionary<PlantType, PlantDataAsset>` at `0x20`
  - `fusionRecipes: Dictionary<(incoming, existing), result>` at `0x48`
- `PlantDataAsset` (TypeDefIndex 14245) is a ScriptableObject with:
  - `thePlantType`
  - `displayName`, `almanacDescription`, `cd`, `cost`
  - `entityComponents: List<EntityComponent>` marked `[SerializeReference]`
  - `conditionalComponents: List<ConditionalPlantComponent>`
  - `CreateRunTimeData(PlantEntity)` RVA `0x3EFEB5C`
  - private `AddRuntimeComponent(PlantEntity, EntityComponent)` RVA `0x3EFEE50`
- `GameEntity` (TypeDefIndex 14319) contains `board`, `theColumn`, `theRow`, and `components: List<EntityComponent>` marked `[SerializeReference]`. It also maintains component caches and notice-response mappings.
- `PlantEntity` (TypeDefIndex 14322) extends GameEntity and adds `thePlantType`, `isAsleep`, `isWakingUp`, `isBeingGrabbed`, `isOffGround`, plus Removed/Moved events.
- `PlantEntity.SetSleeping(bool)` RVA `0x3F1F52C`; `NotifyMoved(Vector3)` RVA `0x3F1F510`; removal notification is in `NotifyRemoved()` RVA `0x3F1F828`.
- `Board` (NewPVZ TypeDefIndex 14255) owns plant/zombie/bullet/particle collections and exposes `RegisterPlant(PlantEntity)` RVA `0x3F03618`.
- `EntityManager.CreatePlant` RVA `0x3F14D70`; `CreateResolvedPlant` RVA `0x3F1B130`.

## Legacy ResourcesManager prefab loader discovered

The IL2CPP dump contains a separate global-namespace `ResourcesManager` (TypeDefIndex 2435), distinct from NewPVZ `EntityManager` (TypeDefIndex 14314). Its fields include:
- `plantPrefabs: Dictionary<PlantType, GameObject>` at `0x10`
- `_plantPrefabs: Dictionary<PlantType, List<GameObject>>` at `0x18`
- `plantPreviews: Dictionary<PlantType, GameObject>` at `0x20`
- `_plantPreviews: Dictionary<PlantType, List<GameObject>>` at `0x28`
- `allPlants: List<PlantType>` at `0x88`

Its metadata exposes a dedicated loading chain:
- constructor `ResourcesManager..ctor()` RVA `0x2440978`
- `LoadPlant()` RVA `0x244164C`
- overloaded `LoadPlant(PlantType, string path, string prefabSuffix = "prefab", string previewSuffix = "preview")` RVA `0x244A598`
- `LoadNormalSkin()` RVA `0x2442148`

This is the first direct method-level lead for the legacy plant prefab dictionaries. It is not yet proof that NewPVZ `EntityManager.plantPrefabs` is populated from this manager: the two classes have distinct dictionaries and type systems/namespaces. The next focused disassembly must recover the constructor and both `LoadPlant` bodies to establish exact Resources.Load paths, suffix composition, dictionary writes, and whether/how the NewPVZ manager receives these objects.

## Resource initialization evidence

- `EntityManager.InitPlantData()` (`0x3F1ACF0`) calls the IL2CPP generic instantiation of `Resources.LoadAll<T>(string)` and iterates the returned asset array. For each non-null entry it reads the `PlantDataAsset.thePlantType` value and inserts the asset into `EntityManager.plantDatas` (field offset `0x20`) keyed by that enum value.
- The same method's failure path emits the diagnostic text directing the user to `Resources/Data/Plants`; the string table contains `Data/Plants`. This strongly identifies the PlantData resource folder, although the exact native global-to-string relocation has not yet been decoded independently.
- `EntityManager` constructor (`0x3F1A538`) constructs its dictionaries and invokes `InitPlantData` and `InitZombieData`. The disassembly shows those methods populate the data dictionaries. It does not show a corresponding prefab dictionary population in these two methods.
- The focused IL2CPP string-literal artifact (run #8, artifact ID `17987781059`) confirms these resource namespaces:
  - `Data/Plants`
  - `CustomPlantData.json`
  - `GameEntity/Plant/_Prefabs/`
  - `GameEntity/Plant/_Previews/`
  - `Plants/...`, including base-plant and `Plants/_Mixer/...` fusion-plant hierarchies.
- The existing AssetRipper correlation report supplies exact-name GLB candidates in the prefab directory for a limited subset:
  - Base plants: `Peashooter`, `Wallnut`, `PotatoMine`, `Chomper`
  - Fusion plants: `PeaMine`, `CherryChomper`, `SuperChomper`, `Tallnut`
  - Example candidate path: `Assets/Resources/gameentity/plant/_prefabs/Peashooter.glb`.
- These GLB paths are asset-export candidates, not proof of the original `GameObject` dictionary entries. The current correlation report is heuristic/name-based and has not resolved the native serialized GUID/PPtr relationship. It also does not provide exact prefab candidates for the other fusion types.
- The string literal `GameEntity/Plant/_Prefabs/` is therefore a strong resource namespace lead, but its consuming method and dictionary assignment path remain unconfirmed. The `GameEntity/Plant/_Previews/` namespace must not be substituted for runtime prefabs.
- `plantPrefabs` (field offset `0x10`) is consumed by `CreateResolvedPlant`, but its population/assignment method is still not located. The focused disassembly contains the EntityManager constructor and PlantData/ZombieData initializers; those initializers alone do not explain prefab registration.

## Confirmed creation responsibilities

The recovered call graph and CreateResolvedPlant disassembly establish that fusion replacement is not an integer-only grid mutation. The resolved-plant path looks up the result prefab and PlantData, instantiates the prefab, initializes board/type/cell/world placement and sorting, creates runtime data components, applies sleeping state, emits particle/sound effects, retires replaced/moving entities, registers the new plant with Board, and sends PlantPlaced notification. Branch-specific ordering and failure cleanup still need parity verification.

## Critical component-construction detail

The component model is data-driven and polymorphic: `PlantDataAsset.entityComponents` is a `SerializeReference` list of `EntityComponent`, and `GameEntity.components` stores runtime `EntityComponent` instances. The native metadata exposes a dedicated `AddRuntimeComponent(plant, config)` helper. Therefore a port must not replace this with a generic `GetComponent` scan or merely copy health numbers. It must preserve component type identity, serialized configuration, entity ownership, registration/notice subscriptions, and conditional component semantics.

## Native component lifecycle recovered from ARM64 artifact

Focused artifact `pvz-gameplay-plant-runtime-native-disassembly` (run ID `52136909489`, artifact ID `17985909946`) contains the target method bodies. This is disassembly of the original Android ARM64 binary, not an iOS build.

- `PlantDataAsset.CreateRunTimeData(PlantEntity)` (`0x3EFEB5C`) first constructs an `AnimComponent` (its constructor is `0x3F0AD60`) and attaches it to the plant through `GameEntity.AddEntityComponent` (`0x3F1EBB0`). It then iterates the serialized `entityComponents` collection and routes each configured component through `AddRuntimeComponent`.
- The same method separately iterates `conditionalComponents`. It reads each entry's condition and component, invokes the condition through a virtual call (the `IsMet(PlantEntity)` contract), and only routes the component through `AddRuntimeComponent` when the condition returns true. Thus conditional components are evaluated at runtime for the target plant, not blindly copied.
- `AddRuntimeComponent(PlantEntity, EntityComponent)` (`0x3EFEE50`) obtains the configured component's runtime `Type` (`GetType`, `0x3EAE10C`), creates a fresh instance through `Activator.CreateInstance(Type)` (`0x3E95408`), serializes the configured object with `JsonUtility.ToJson(object)` (`0x49C8F0C`), then applies that JSON to the fresh instance with `JsonUtility.FromJsonOverwrite(string, object)` (`0x49C9270`). Only after this JSON round-trip does it call `GameEntity.AddEntityComponent`. This is a Unity-serialization-based clone, not `MemberwiseClone` and not a shared reference to the ScriptableObject's SerializeReference entry.
- `GameEntity.AddEntityComponent(EntityComponent)` (`0x3F1EBB0`) appends the component to `GameEntity.components` (field offset `0x30`), updates the entity's component-type cache (`componentCache`, offset `0x58`), associates the owner through `EntityComponent.Entity` (offset `0x10`), then dispatches virtual slot 7, `InitComponent()`. Initialization is part of attachment, not a later generic sweep.
- `EntityComponent.RegisterNotice(NoticeType)` (`0x3F0AB70`) forwards registration to its owning `GameEntity`. `GameEntity.RegisterNotice` (`0x3F1EE40`) and `UnRegisterNotice` (`0x3F1F02C`) maintain per-notice component registrations. `GameEntity.Notice` (`0x3F1ECB8`) dispatches the selected notice to registered components using their virtual notice handler.
- The base `EntityComponent.InitComponent` and `HandleNotice` implementations are no-ops; concrete component subclasses supply behavior. A port must therefore preserve concrete serialized component types and invoke their own initialization/notice implementations.

### Runtime implementation implications

1. For each configured component, call its concrete runtime type's parameterless constructor, serialize the config with Unity `JsonUtility.ToJson`, and restore the JSON onto the fresh instance with `JsonUtility.FromJsonOverwrite`; do not share one configuration instance between multiple plants.
2. Attach through a single owner-aware path: append to the plant component list, update its concrete-type cache, set `Entity`, then call virtual `InitComponent` exactly once.
3. Evaluate each `ConditionalPlantComponent.condition.IsMet(plant)` against the newly created plant before attaching its paired component.
4. Implement notice registration/unregistration and dispatch with stable per-notice subscriber collections; avoid invoking components that have been detached or whose entity is dead.
5. Keep native order: the default `AnimComponent` is constructed and attached first, then unconditional configured components, then condition-approved components. The component clone's exact JSON mechanism is now confirmed; exception cleanup and Unity JsonUtility edge cases still need parity tests.

## Asset evidence and limitation

The existing asset dependency report identifies exact named preview/export objects for all 23 fusion results. These preview objects are useful for naming and correlation but are not equivalent to the actual `plantPrefabs` GameObject references or `PlantDataAsset` ScriptableObjects. The limited GLB candidate list above gives a few more concrete asset paths, but the prefab/data GUID and PPtr cross-reference remains unresolved for the complete plant set.

## Implementation gate / next work

1. Locate the external loader/registration method that fills `EntityManager.plantPrefabs` and `plantPreviews`; inspect callers and the `GameEntity/Plant/_Prefabs/` and `_Previews/` path consumers.
2. Resolve actual GameObject prefab and PlantDataAsset PPtrs for the base plants and all fusion results; do not treat GLB name matches as final serialized references.
3. Map concrete serialized component types and fields, and test Unity JsonUtility clone parity for nested serializable fields and Unity object references.
4. Implement an asset-backed plant factory with rollback if component initialization or Board registration fails.
5. Verify the ordering for old-plant death, new-plant registration, particle/sound, and PlantPlaced notification using focused tests.

## Verification boundary

The current GitHub Actions scaffold workflow validates repository scripts/contracts. It does not launch Unity Editor, compile the Unity project, or run EditMode tests. A green scaffold run must not be reported as a Unity runtime pass.


## ResourcesManager plant-prefab loader recovered from run #9

Focused artifact `pvz-gameplay-plant-runtime-native-disassembly` (run ID `52139629369`, artifact ID `17988400972`) adds the missing ResourcesManager method bodies. These are original Android ARM64 instructions, not iOS output.

- `ResourcesManager.LoadPlant()` is at RVA `0x244164C`. It invokes `LoadNormalSkin()` (`0x2442148`) and `LoadSkin()` (`0x244ABEC`), then traverses its plant-prefab collection and coordinates per-plant loading. The method has distinct success/exception cleanup paths; do not treat the whole load as an unconditional dictionary fill.
- The per-plant overload `LoadPlant(PlantType thePlantType, string path, string prefabSuffix = "prefab", string previewSuffix = "preview")` is at RVA `0x244A598`. Its four managed arguments are preserved in ARM64 registers at entry: plant type in `w1`, path in `x2`, prefab suffix in `x3`, preview suffix in `x4`.
- The overload combines the supplied path with the suffix arguments, calls Unity resource-loading code for the resulting GameObject resource keys, and inserts successful objects into the runtime prefab/preview dictionaries and per-type lists. The disassembly accesses manager fields at offsets `0x10`, `0x18`, `0x20`, `0x28`, and `0x30`, matching `plantPrefabs`, `_plantPrefabs`, `plantPreviews`, `_plantPreviews`, and `plantSkinDic` respectively.
- The default suffixes are explicitly present in the managed signature: `prefab` and `preview`. The exact final resource key formatting and each per-plant `path` value still need to be recovered from the caller's string construction and string-literal/global references; do not assume that the folder prefix alone is the complete key.
- The string table confirms the directory prefixes `GameEntity/Plant/_Prefabs/` and `GameEntity/Plant/_Previews/`. Together with the loader body, this establishes that these are the actual runtime prefab and preview resource namespaces consumed by ResourcesManager, rather than merely arbitrary strings.
- This closes the earlier question of whether ResourcesManager owns prefab registration: it does. It does not yet identify the complete 23 fusion-plant path list or resolve each path to its Unity serialized GUID/PPtr.

### Updated asset-loading implementation gate

1. Recover the per-plant `path` argument values passed into the overload, including fusion plants and skin variants.
2. Confirm exact Resources.Load key formatting, including slash handling and suffix concatenation.
3. Resolve each resulting key against exported Unity resource objects and their GUID/PPtr references; keep preview and prefab references separate.
4. Implement the ResourcesManager-compatible loader contract and test missing-resource, duplicate-key, alternate-skin, and partial-load cleanup behavior.



## Fusion PlantType to source model-path cross-check

Run #9's `stringliteral.json` was cross-checked against the repository's `PVZFusionRecipes.json` result IDs and the `PlantType` enum in the same IL2CPP dump. This produces a useful candidate map for the fusion result set. The strings below are source model/resource hierarchy paths under `Plants/_Mixer`; they are **not yet** proven to be the exact `Resources.Load<GameObject>` keys supplied to `ResourcesManager.LoadPlant`.

| PlantType value | PlantType name | Exact basename path candidate |
|---:|---|---|
| 1000 | PeaSunFlower | `Plants/_Mixer/PeaSunFlower/PeaSunFlower` |
| 1001 | Cherryshooter | `Plants/_Mixer/CherryShooter/Cherryshooter` |
| 1002 | SunBomb | `Plants/_Mixer/SunBomb/SunBomb` |
| 1003 | CherryNut | `Plants/_Mixer/CherryNut/CherryNut` |
| 1004 | PeaNut | Not found by exact basename |
| 1005 | SuperCherryShooter | `Plants/_Mixer/SuperCherryShooter/SuperCherryShooter` |
| 1006 | SunNut | `Plants/_Mixer/SunNut/SunNut` |
| 1007 | PeaMine | `Plants/_Mixer/PeaMine/PeaMine` |
| 1008 | DoubleCherry | `Plants/_Mixer/DoubleCherry/DoubleCherry` |
| 1009 | SunMine | `Plants/_Mixer/SunMine/SunMine` |
| 1010 | PotatoNut | `Plants/_Mixer/PotatoNut/PotatoNut` |
| 1011 | PeaChomper | `Plants/_Mixer/PeaChomper/PeaChomper` |
| 1012 | NutChomper | `Plants/_Mixer/NutChomper/NutChomper` |
| 1013 | SuperChomper | `Plants/_Mixer/SuperChomper/SuperChomper` |
| 1014 | SunChomper | `Plants/_Mixer/SunChomper/SunChomper` |
| 1015 | PotatoChomper | `Plants/_Mixer/PotatoChomper/PotatoChomper` |
| 1016 | CherryChomper | `Plants/_Mixer/CherryChomper/CherryChomper` |
| 1017 | CherryGatling | `Plants/_Mixer/CherryGatlingPea/CherryGatling` |
| 1018 | PeaPuff | Not found by exact basename |
| 1019 | DoublePuff | `Plants/_Mixer/DoublePuff/DoublePuff` |
| 1020 | IronPea | `Plants/_Mixer/IronPea/IronPea` |

Nineteen of the 21 distinct enum results have an exact basename match in the extracted `Plants/_Mixer` string paths. `PeaNut` and `PeaPuff` remain unmatched and must not be assigned guessed paths. Recipe result 1017 is referenced by multiple recipe rows but remains one PlantType.

The next correlation step must join these model-path candidates to the ResourcesManager caller arguments, then to exported Unity GameObject/Prefab object references and PlantDataAsset references. Keep this map explicitly marked as a candidate cross-check until those joins are resolved.


## Run #9 string-table correction: PeaPuff hierarchy

A full exact-value search of the run #9 `stringliteral.json` resolves one earlier unmatched result name:

- `PeaPuff` (PlantType 1018) is present as `Plants/_TowerPlant/PeaPuff/PeaPuff` at string-literal address `0x50110E0`, not under `Plants/_Mixer`.
- Therefore the earlier statement that PeaPuff had no exact basename anywhere in the string table is superseded. Its hierarchy is a tower-plant path and must be handled separately from the mixer directory.
- `PeaNut` (PlantType 1004) still has no exact-name match anywhere in the string-literal values. No path is assigned to it.

This also clarifies that the fusion-result enum set is not guaranteed to map exclusively to the `Plants/_Mixer` namespace. Resource paths must be searched across the complete string table and confirmed against the actual ResourcesManager call arguments before they are treated as load keys.


## Further caller analysis: special plant groups and load orchestration

Run #9 ARM64 disassembly gives additional exact facts about the caller structure:

- `ResourcesManager.LoadPlant()` (RVA `0x244164C`) calls `LoadNormalSkin()` and then `LoadSkin()` before it enumerates the existing `_plantPrefabs` dictionary. That enumeration uses each entry's PlantType key to look up the matching prefab/preview entries and populate related runtime collections. It is not itself a per-fusion-PlantType path table.
- `ResourcesManager.LoadPlantWalker()` (RVA `0x244AB34`) invokes the four-argument overload for PlantType numeric values `4000` and `4001`. The path/prefab suffix/preview suffix are supplied through managed string globals; this method alone does not expose their decoded text.
- `ResourcesManager.LoadCursePlant()` (RVA `0x244AA50`) invokes the overload for numeric values `3500`, `3501`, and `3502`, also using managed string globals.
- Consequently, the global-string references need to be resolved before claiming the exact paths for these special groups. The current disassembly excerpt confirms the type IDs and call shape, not the text values of those arguments.

## PeaNut follow-up: unresolved alias candidates, not a confirmed path

A broader exact scan of all `Plants/` string literals still finds no basename `PeaNut` for PlantType 1004. It does show nearby but distinct source hierarchy names including:

- `Plants/_Mixer/NutShooter/NutShooter`
- `Plants/_Mixer/PuffNut/PuffNut`
- `Plants/_Mixer/PeaSmallPuff/PeaSmallPuff`

These are only candidate strings for further cross-reference. None is assigned to PlantType 1004 until the recipe/result metadata or a call-site argument proves the mapping. The exact PeaNut resource path remains unresolved.


## Confirmed resource-key construction and dictionary registration order (run #9)

A closer instruction-by-instruction read of `ResourcesManager.LoadPlant(PlantType,string,string,string)` (RVA `0x244A598`) resolves the resource-key construction that was previously open:

1. ARM64 entry arguments are preserved as `w1=PlantType`, `x2=path`, `x3=prefabSuffix`, `x4=previewSuffix`.
2. At RVA `0x244A65C-0x244A66C`, the method calls `System.String.Concat(string,string)` with `path` and `prefabSuffix`.
3. The result is passed to `UnityEngine.Resources.Load<GameObject>(string)` (generic instantiation RVA `0x2B62520`). Thus the Prefab Resources key is exactly the concatenation `path + prefabSuffix`; this method does not insert a slash or extension itself.
4. It independently concatenates `path + previewSuffix` and calls the same generic Resources.Load<GameObject> for the preview.
5. When loaded objects are non-null, it registers them under the supplied PlantType in the per-type containers: `plantPrefabs` (single GameObject), `_plantPrefabs` (list), `plantPreviews` (single GameObject), `_plantPreviews` (list), and `plantSkinDic` (type/index data). Existing list entries are appended; the method's branches also handle the dictionary-key-present and key-absent cases.

This is now an exact key-construction rule, not just a naming hypothesis. It still does not reveal the caller's concrete `path` values for all fusion PlantTypes, nor prove that a candidate source-model string is the actual `path` passed at runtime.

### Clarification of the no-argument LoadPlant method

The no-argument `LoadPlant()` (RVA `0x244164C`) calls `LoadNormalSkin()` and `LoadSkin()`, then enumerates the existing `_plantPrefabs` dictionary using `Dictionary<Int32Enum, object>.GetEnumerator/MoveNext`. For each PlantType key it retrieves the corresponding single/list prefab and preview entries and reconciles the associated runtime collections. The actual `Resources.Load<GameObject>` calls and initial per-type registration occur in the four-argument overload above, not in this dictionary-enumeration loop. This corrects any earlier wording that could imply the no-argument method itself performs each individual resource load.
