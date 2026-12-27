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
