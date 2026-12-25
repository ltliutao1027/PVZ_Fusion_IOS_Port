# Grid Native Placement Disassembly Findings

Source: artifact #292, `work/il2cpp-input/libil2cpp.so` and matching `work/il2cpp-dump/dump.cs`. Addresses below are Android ARM64 RVAs. This is a static reconstruction; runtime behavior has not been tested.

## Method addresses

| Method | RVA |
|---|---:|
| `Grid.TryResolvePlantPlacement` | `0x3EF9F64` |
| `Grid.FindFusionTarget` | `0x3EFA318` |
| `Grid.CanPlaceInCell` | `0x3EFA598` |
| `Grid.CanPlaceCobCannon` | `0x3EFAB2C` |
| `Grid.CanPlaceOrRepair` | `0x3EFB018` |
| `Grid.CanRepair` | `0x3EFB0E4` |
| `Grid.GetNormalPlant` | `0x3EFAD48` |
| `Grid.GetSupportPlant` | `0x3EFAE54` |
| `Grid.GetPlantOnLayer` | `0x3EFAEA4` |

## TryResolvePlantPlacement — recovered control flow

The method initializes the out-result to the incoming plant type and clears the replaced-plant out reference.

Before attempting placement, it validates:
- the Grid's column and row are non-negative;
- the Grid has a Board reference;
- the Board's grid array contains the requested column and row;
- the array entry at those coordinates is the same Grid instance.

If any check fails, it returns false.

For a valid Grid:
1. Calls `FindFusionTarget(incomingType, moving, out fusionResult)`.
2. If a fusion target exists, uses the recipe result type; otherwise keeps the incoming type.
3. Performs a further bounds check for the resulting plant's column span.
4. Calls `CanPlaceInCell(resolvedType, fusionTarget, out repaired, moving)`.
5. If the resolved type is CobCannon (47), additionally calls `CanPlaceCobCannon(fusionTarget, moving)`.
6. On success, the replaced out reference is the repaired occupant when one was returned; otherwise it is the fusion target. The method then returns true.

This establishes the important order: grid/board identity validation → fusion lookup → result-span validation → cell placement → CobCannon-specific validation → replaced-entity selection.

## CanPlaceInCell — confirmed operations

At entry, the method clears its repaired out parameter, then queries:
- `GetNormalPlant(ignored, moving)`;
- `GetSupportPlant(ignored, moving)`;
- `GetPlantOnLayer(Pumpkin, ignored, moving)`.

The native body then branches on the incoming PlantType and the Grid's terrain flags/type. It contains dedicated branches for several special plant constants and for layered placements. The body also invokes `CanPlaceOrRepair` on selected branches, and can return a repaired occupant separately from the fusion target.

The following raw PlantType values are explicitly compared in this body: 4, 11, 21, 30, 33, 35, 46, and 47. The corresponding named constants in `PlantPlacementRules` include GraveBuster=11, CoffeeBean=35, Spikeweed=21, Pumpkin=30, FlowerPot=33, Spikerock=46, and CobCannon=47. Value 4 is PotatoMine. These are valid underlying enum values even where a value is declared as a constant in `PlantPlacementRules` rather than as a named member of the compact NewPVZ PlantType enum.

The method reads Grid fields:
- `hasGrave` at offset `0x30`;
- `hasCrater` at offset `0x31`;
- `hasIce` at offset `0x32`;
- `hasVase` at offset `0x33`;
- `gridType` at offset `0x18`.

The ordinary branch rejects cells with any of the four terrain flags set. It also rejects GridType values outside 0–3 and explicitly rejects GridType=1 (Dirt). Special branches occur before or around these ordinary checks, so these restrictions must not be generalized to every incoming plant type.

## Important caution about special branches

The disassembly confirms branch conditions, helper calls, and some out-parameter flow, but a complete semantic branch table still needs to be built by following each path through `CanPlaceOrRepair`, `CanPlaceCobCannon`, `GetPlantOnLayer`, and `PlantPlacementRules.IsMushroom`. In particular, do not yet encode assumptions such as "GraveBuster always requires a grave", "CoffeeBean accepts every mushroom", or "FlowerPot is universally required on Roof" without validating the complete path and return-value polarity.

## Current port implementation boundary

No production placement resolver was added from this disassembly alone. The current `PVZPlantPlacementCatalog`, `PVZGridFusionTargetResolver`, `PVZGridModel`, and `PVZPlantFusionService` remain partial helpers, not an integrated mirror of the original decision tree.

Next:
1. Recover the complete helper bodies and build a branch-by-branch table with true/false outcomes.
2. Implement a separate port-side `PVZGridPlacementResolver` from that table.
3. Add focused tests for terrain flags, support layers, repairs, fusion replacement, and CobCannon's second cell.
4. Run the consolidated workflow preflight; Unity compilation remains a separate requirement.
