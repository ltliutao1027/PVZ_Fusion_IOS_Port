# Plant creation, fusion, and movement — native evidence

Source: focused IL2CPP native disassembly artifact from workflow run #5, commit
`3afd8fb055925522e467d4408c4063e94ad5e24d`.

This note records call-flow facts visible in the ARM64 disassembly. It does not
claim Unity Editor compilation or runtime validation.

## Confirmed call flow

- `Input_Planting.PlaceAtScreenPoint` and `Input_FusionShortcut.PlaceAtScreenPoint`
  both resolve a target through `PlacementPreview.GetPlacementGrid` and enter
  `EntityManager.CreatePlant`.
- `EntityManager.CreatePlant(Board, PlantType, int, int)` at RVA `0x3f14d70`
  validates/resolves the target grid and then calls
  `EntityManager.CreateResolvedPlant` at RVA `0x3f1b130`.
- The fusion lookup itself is not implemented in the short
  `CreatePlant` wrapper. The grid-side method
  `Grid.FindFusionTarget(PlantType, PlantEntity, out PlantType)` at RVA
  `0x3efa318` performs candidate discovery and calls
  `EntityManager.TryGetFusionResult` at RVA `0x3f1af40`.
- `TryGetFusionResult` constructs a `ValueTuple<PlantType, PlantType>` from
  the incoming and existing plant types and queries the manager's
  `fusionRecipes` dictionary (field offset `0x48`). A successful dictionary
  lookup writes the resolved result type through the out parameter.
- `Grid.FindFusionTarget` walks the grid's plant candidates, filters candidates
  before querying the recipe, and returns the selected target while writing the
  resolved plant type. The native code also checks target/candidate state and
  runs placement-related checks before accepting the result.

## Plant movement

- `EntityManager.MovePlant(PlantEntity, int, int)` at RVA `0x3f1bba8`
  first calls `TryResolvePlantMove` at RVA `0x3f1bad8`.
- `TryResolvePlantMove` calls `CanMovePlant` at RVA `0x3f1b7e8`, rejects
  invalid/same-cell moves, resolves the destination grid, and checks whether
  the move can be resolved against the destination contents.
- When the move resolves through the destination, `MovePlant` calls
  `CreateResolvedPlant`, passing the destination result, replaced entity,
  and moving entity. Otherwise the function follows a separate ordinary
  repositioning path.
- `CreateResolvedPlant` is therefore the shared entity-construction/replacement
  path used by normal planting and resolved moves. Its full side effects still
  need to be mapped before reimplementation.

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

1. Extract the complete fusion recipe table and confirm whether recipe keys are
   direction-sensitive or normalized. The current native evidence shows an
   ordered tuple lookup; it does not prove symmetric recipes.
2. Fully map `CreateResolvedPlant` side effects: replaced-plant cleanup,
   moving-plant cleanup, entity initialization, grid occupancy, effects, and
   resource/cost changes.
3. Map the candidate ordering and every rejection condition in
   `Grid.FindFusionTarget`.
4. Validate the reconstructed rules against Unity runtime behavior and actual
   game assets. Static disassembly and scaffold CI are not runtime tests.
