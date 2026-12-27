# Plant Runtime Instantiation Contract (Recovered)

## Scope and confidence

This document records the NewPVZ runtime contract recovered from the IL2CPP metadata and the existing Unity asset-analysis artifact. It deliberately separates confirmed metadata from behavior that still requires native-body/disassembly verification. Exported `_previews/*.json` objects are preview/export records, not proof of a loadable Unity GameObject prefab.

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

## Confirmed creation responsibilities

The recovered call graph and CreateResolvedPlant disassembly establish that fusion replacement is not an integer-only grid mutation. The resolved-plant path uses the result's prefab and PlantData, initializes the entity's board/type/cell/world placement and sorting, creates runtime data components, applies sleeping state, emits particle/sound effects, retires replaced/moving entities, registers the new plant with Board, and sends PlantPlaced notification. Branch-specific ordering and failure cleanup still need parity verification.

## Critical component-construction detail

The component model is data-driven and polymorphic: `PlantDataAsset.entityComponents` is a `SerializeReference` list of `EntityComponent`, and `GameEntity.components` stores runtime `EntityComponent` instances. The native metadata exposes a dedicated `AddRuntimeComponent(plant, config)` helper. Therefore a port must not replace this with a generic `GetComponent` scan or merely copy health numbers. It must preserve component type identity, serialized configuration, entity ownership, registration/notice subscriptions, and conditional component semantics.

## Asset evidence and limitation

The existing asset dependency report identifies an exact named preview/export object for every one of the 23 fusion results. Examples include `TwinSunflower`, `PeaSunFlower`, `GatlingPea`, `SuperChomper`, and `Tallnut`. The candidates are under `Assets/Resources/gameentity/plant/_previews/`. These are useful name/correlation evidence, but they are not equivalent to the actual `plantPrefabs` GameObject references or `PlantDataAsset` ScriptableObjects. The prefab/data GUID and PPtr cross-reference still must be resolved before a real asset-backed factory can be wired.

## Implementation gate / next work

1. Resolve actual GameObject prefab and PlantDataAsset PPtrs for the base plants and fusion results; do not substitute preview JSON.
2. Recover the bodies of `PlantDataAsset.CreateRunTimeData` and `AddRuntimeComponent` (RVA above), including clone/instantiate semantics and conditional component handling.
3. Recover `GameEntity` component attach/detach and notice registration semantics; map each serialized component's concrete type and fields.
4. Implement an asset-backed plant factory with rollback if component initialization or Board registration fails.
5. Verify the native ordering for old-plant death, new-plant registration, particle/sound, and PlantPlaced notification using focused tests.

## Verification boundary

The current GitHub Actions scaffold workflow validates repository scripts/contracts. It does not launch Unity Editor, compile the Unity project, or run EditMode tests. A green scaffold run must not be reported as a Unity runtime pass.
