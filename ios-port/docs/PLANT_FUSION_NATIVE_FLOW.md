# Plant creation, fusion, and movement — native evidence

Source: focused IL2CPP native disassembly artifact from workflow run #5, commit
`3afd8fb055925522e467d4408c4063e94ad5e24d`.

This note records call-flow facts visible in the ARM64 disassembly and metadata.
It does not claim Unity Editor compilation or runtime validation.

## Confirmed call flow

- `Input_Planting.PlaceAtScreenPoint` and `Input_FusionShortcut.PlaceAtScreenPoint`
  both resolve a target through `PlacementPreview.GetPlacementGrid` and enter
  `EntityManager.CreatePlant`.
- `EntityManager.CreatePlant(Board, PlantType, int, int)` at RVA `0x3f14d70`
  resolves the target and enters `EntityManager.CreateResolvedPlant` at RVA
  `0x3f1b130`.
- The grid-side method `Grid.FindFusionTarget(PlantType, PlantEntity, out PlantType)`
  at RVA `0x3efa318` discovers candidate plants and calls
  `EntityManager.TryGetFusionResult` at RVA `0x3f1af40`.
- `TryGetFusionResult` constructs a `ValueTuple<PlantType, PlantType>` from
  incoming and existing types, then queries the manager's
  `fusionRecipes` dictionary (field offset `0x48`).

## Fusion recipe data model and directionality

The IL2CPP metadata defines a dedicated ScriptableObject:

- `PlantFusionRecipes` (TypeDefIndex 14248), asset menu
  `配置文件/植物融合配方`, with `List<PlantFusionRecipes.Recipe> recipes`
  at field offset `0x18`.
- `PlantFusionRecipes.Recipe` (TypeDefIndex 14247) contains:
  - `incoming`: the plant held by the player;
  - `existing`: the plant on the target grid that may be replaced;
  - `result`: the resulting plant type;
  - `unordered`: when enabled, the two input plants may be swapped.
- The `EntityManager` constructor creates the `fusionRecipes` dictionary,
  obtains the recipe asset/list, iterates its recipe entries, and inserts the
  incoming/existing key with the result value.
- The constructor's native loop checks the recipe's `unordered` flag and, when
  set, also inserts the reversed existing/incoming key with the same result.
  Therefore the runtime dictionary uses ordered tuple keys, but recipe assets
  can explicitly opt into symmetric matching. Recipes without that flag remain
  direction-sensitive.
- `TryGetFusionResult` itself performs the dictionary lookup; it does not
  independently infer symmetry.

This resolves the earlier uncertainty: symmetry is data-driven per recipe, not
an automatic property of every fusion pair.

## Resolved plant creation side effects

The #5 native body for `CreateResolvedPlant` also identifies the main lifecycle
operations and their call targets:

- Looks up the result type in `plantPrefabs` (field `0x10`) and
  `plantDatas` (field `0x20`), then instantiates the selected prefab.
- Assigns the board reference, resulting plant type, column, and row to the
  newly instantiated `PlantEntity`.
- Resolves its visual/transform, applies sorting order, and places it using
  `GetPlantPosition(column, row)`.
- Invokes `PlantDataAsset.CreateRunTimeData(PlantEntity)` at RVA
  `0x3efeb5c`, so configured entity components are materialized on the new
  plant.
- Applies the sleeping state through `PlantEntity.SetSleeping(bool)` at RVA
  `0x3f1f52c`.
- Creates a placement particle through `EntityManager.CreateParticle` at RVA
  `0x3efbec0` and plays a placement sound through
  `SoundManager.PlaySound` at RVA `0x3ef5d8c`.
- Calls `Die()` on non-null replaced and moving plant entities, then registers
  the new entity with `Board.RegisterPlant(PlantEntity)` at RVA
  `0x3f03618` and sends `NoticeType.PlantPlaced` through
  `GameEntity.Notice` at RVA `0x3f1ecb8`.

This establishes a much richer contract than simply replacing an integer in a
grid cell. The iOS port must preserve prefab/data lookup, component creation,
visual placement, sleeping state, entity cleanup, board registration, and
placement notification. Exact side-effect ordering and all branch conditions
still need a dedicated parity pass.

## Plant movement

- `EntityManager.MovePlant(PlantEntity, int, int)` at RVA `0x3f1bba8`
  first calls `TryResolvePlantMove` at RVA `0x3f1bad8`.
- `TryResolvePlantMove` calls `CanMovePlant` at RVA `0x3f1b7e8`, rejects
  invalid/same-cell moves, resolves the destination grid, and checks whether
  the move can be resolved against the destination contents.
- When the move resolves through the destination, `MovePlant` calls
  `CreateResolvedPlant`, passing the destination result, replaced entity,
  and moving entity. Otherwise it follows a separate ordinary repositioning path.
- `CreateResolvedPlant` is the shared entity-construction/replacement path
  used by normal planting and resolved moves. Its full side effects still need
  to be mapped before reimplementation.

## Relevant RVAs

| Method | RVA |
| --- | --- |
| `EntityManager.CreatePlant` | `0x3f14d70` |
| `Grid.FindFusionTarget` | `0x3efa318` |
| `EntityManager.TryGetFusionResult` | `0x3f1af40` |
| `EntityManager.CreateResolvedPlant` | `0x3f1b130` |
| `EntityManager.CanMovePlant` | `0x3f1b7e8` |
| `EntityManager.TryResolvePlantMove` | `0x3f1bad8` |
| `EntityManager.MovePlant` | `0x3f1bba8` |

## Still unresolved

1. The serialized `PlantFusionRecipes` asset has now been recovered: 23 recipes,
   including per-recipe unordered behavior. See `PLANT_FUSION_RECIPES.md`.
2. Fully map `CreateResolvedPlant` side effects: replaced-plant cleanup,
   moving-plant cleanup, entity initialization, grid occupancy, effects, and
   resource/cost changes.
3. Map the candidate ordering and every rejection condition in
   `Grid.FindFusionTarget`.
4. Validate reconstructed rules against Unity runtime behavior and actual game
   assets. Static disassembly and scaffold CI are not runtime tests.
