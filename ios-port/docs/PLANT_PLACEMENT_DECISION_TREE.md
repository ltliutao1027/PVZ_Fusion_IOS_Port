# Plant Placement Decision Tree — Evidence and Remaining Work

This note separates confirmed native behavior from unresolved branches. It is a research boundary, not an implementation of the original placement algorithm.

## Confirmed call relationships

- `Grid.CanPlace(PlantType)` delegates to `TryResolvePlantPlacement` with no moving plant and returns its boolean result.
- `Grid.FindFusionTarget` scans the cell's `plants` list in list order, skips the moving entity, requires `OccupiesCell`, rejects `isBeingGrabbed`, and returns the first recipe match.
- `Grid.OccupiesCell` rejects entities that are dying or `isOffGround`.
- `Grid.GetNormalPlant` selects the first occupying Land/Water-layer entity after excluding the ignored and moving entities.
- `Grid.GetSupportPlant` checks LilyPad first, then Pot.
- `Grid.GetPlantOnLayer` matches the layer returned by `PlantPlacementRules.GetPlaceLayer`, with ignored/moving/non-occupying entities excluded.
- `Grid.CanPlaceOrRepair` may return an existing occupant via its `repaired` out parameter when repair is enabled and `CanRepair` succeeds.
- `Grid.CanRepair` accepts only same-type Wall-nut (3), Tall-nut (1020), or Pumpkin (30), rejects grabbed occupants, and requires current health < floor(2 * MaxHealth / 3).
- CobCannon (47) has a two-column span; the inspected other plant types have a one-column span.

## Confirmed layer mapping

| Plant type ID | Name | PlaceLayer |
|---:|---|---|
| 16 | LilyPad | LilyPad |
| 19 | TangleKelp | Water |
| 24 | SeaShroom | Water |
| 30 | Pumpkin | Pumpkin |
| 33 | FlowerPot | Pot |
| 43 | Cattail | Fly |
| Other observed values | — | Land |

## Not yet proven — do not implement as game rules yet

- The complete branch order and return semantics of `TryResolvePlantPlacement`.
- How `CanPlaceInCell` combines normal-plant, support-plant, fusion, and repair candidates.
- Whether GraveBuster (and the grave terrain flag) has special placement eligibility, and the exact predicate.
- Whether FlowerPot is required on Roof, how it interacts with existing occupants, and whether it is treated as support in every case.
- The exact Water/LilyPad/TangleKelp/SeaShroom/Cattail compatibility matrix.
- The exact Pumpkin overlay constraints and whether it can wrap each eligible plant category.
- CobCannon's two-cell validation: required neighbor state, terrain equality, occupancy constraints, and failure rollback.
- How terrain flags (grave, crater, ice, vase) affect placement and whether they are checked before or after fusion lookup.
- Whether preview/UI state is mutated during resolution or only after a successful placement.
- Out-of-bounds/missing-grid behavior and all null/exception paths.

## Next native-analysis sequence

1. Recover the full ARM64 body and basic-block boundaries for `Grid.TryResolvePlantPlacement`.
2. Follow each conditional branch into `CanPlaceInCell`, `CanPlaceCobCannon`, `CanPlaceOrRepair`, `FindFusionTarget`, `GetNormalPlant`, and `GetSupportPlant`.
3. Recover the relevant enum comparisons and field reads for `hasGrave`, `hasCrater`, `hasIce`, and `hasVase`.
4. Build a branch table with input conditions, called helper, out-parameter writes, and return value.
5. Only then implement a port-side placement resolver and tests for each recovered branch.

## Current implementation boundary

The existing `PVZGridModel`, `PVZPlantPlacementCatalog`, `PVZGridFusionTargetResolver`, and `PVZPlantFusionService` are partial port-side components. They do not yet form an integrated placement pipeline. The static scaffold validator is not a C# compiler, and no Unity compile or gameplay test has been completed.
